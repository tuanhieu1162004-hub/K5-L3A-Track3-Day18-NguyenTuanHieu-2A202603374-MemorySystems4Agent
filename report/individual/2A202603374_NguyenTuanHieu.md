# Báo cáo cá nhân — Day18 Track3: Memory Systems for AI Agent

## Thông tin và cách tái hiện

- Họ và tên — Nguyễn Tuấn Hiếu
- MSSV — 2A202603374
- Repo — [GitHub](https://github.com/tuanhieu1162004-hub/K5-L3A-Track3-Day18-NguyenTuanHieu-2A202603374-MemorySystems4Agent)
- Commit code, test và log đã kiểm chứng — `943f25f`.
- Môi trường — Windows, PowerShell, Python 3.11.9. Cài core với `python -m pip install -r lab/config/requirements.txt`.

```powershell
New-Item -ItemType Directory -Force .pytest_cache | Out-Null
$labTestTemp = Join-Path $PWD ('.pytest_cache\all-' + [guid]::NewGuid())
python lab/tools/check_frozen.py
python lab/tools/test_lab.py --basetemp $labTestTemp -q
python lab/src/benchmark.py
python lab/src/benchmark.py
```

## Thiết kế CP1–CP3

Baseline giữ tin nhắn trong RAM theo cặp user và thread, nên có thể nhớ trong thread đang dùng và bắt đầu với lịch sử rỗng ở thread mới. Advanced giữ các tin gần nhất, tóm tắt phần cũ riêng theo thread và đọc hồ sơ Markdown riêng theo user. Khi tạo lại Advanced với cùng `state_dir`, agent vẫn đọc được dữ kiện từ `User.md`. [Baseline](../../lab/src/agent_baseline.py) · [Advanced](../../lab/src/agent_advanced.py)

`estimate_tokens` bỏ khoảng trắng ở hai đầu và dùng `(len(text) + 3) // 4` cho cả hai agent. Khi tổng ước lượng của summary và lịch sử vượt ngưỡng, manager chuyển phần cũ vào summary, giữ nguyên nội dung và thứ tự các tin gần nhất và chỉ tăng bộ đếm của thread vừa nén. Summary kế thừa dữ kiện cũ và giữ tối đa sáu trích đoạn ngắn. [Memory store](../../lab/src/memory_store.py)

Hồ sơ dùng các dòng Markdown theo trường. ID được mã hóa UTF-8 sang hex và đường dẫn sau khi resolve phải nằm dưới thư mục hồ sơ. Sửa văn bản thay đúng lần xuất hiện đầu. Khi trích được lời đính chính, Advanced thay giá trị của trường tương ứng. Các mẫu trích xuất bỏ qua câu hỏi, yêu cầu nhắc lại và một số dấu hiệu câu đùa hay thông tin thiếu chắc chắn.

## Hai bảng benchmark CP4

### Standard

| Agent | Agent tokens only | Prompt tokens processed | Cross-session recall | Response quality | Memory growth (bytes) | Compactions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 2720 | 12257 | 0.000 | 0.00 | 0 | 0 |
| Advanced | 2753 | 18206 | 0.964 | 4.93 | 279 | 0 |

### Long-Context Stress

| Agent | Agent tokens only | Prompt tokens processed | Cross-session recall | Response quality | Memory growth (bytes) | Compactions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 2604 | 21564 | 0.000 | 0.00 | 0 | 0 |
| Advanced | 2653 | 7981 | 1.000 | 5.00 | 297 | 7 |

Hai lần chạy offline cho kết quả giống nhau. Mỗi agent và suite bắt đầu với state tạm riêng. Runner hỏi recall ngay sau mỗi hội thoại, mỗi câu dùng một thread mới. Tổng token hội thoại cộng user và assistant một lần mỗi lượt. Tổng token prompt cộng ngữ cảnh xử lý ở từng lượt. Cả hai tổng lẫn số lần compact đều tính các lượt huấn luyện và recall. Mức tăng hồ sơ tính bằng tổng byte sau suite trừ trước suite. [Runner](../../lab/src/benchmark.py) · [Log benchmark](../../lab/results/benchmark.txt)

Recall chuẩn hóa NFC và `casefold()` rồi chấm 1 điểm khi khớp đủ chuỗi kỳ vọng, 0,5 khi khớp một phần và 0 khi không khớp hoặc danh sách rỗng. Điểm quality mỗi câu là `5 × số chuỗi khớp / số chuỗi kỳ vọng`, hoặc 0 khi câu trả lời trống hay danh sách rỗng. Hai chỉ số được lấy trung bình trên các câu recall.

## Phân tích và test CP5

Ở Standard, hồ sơ được đưa vào prompt ở nhiều lượt và không có compact. Advanced xử lý thêm 5.949 token prompt, khoảng 48,5% so với Baseline, lưu 279 byte hồ sơ và đạt recall 0,964. Ở Stress, Advanced compact 7 lần và xử lý ít hơn 13.583 token prompt, giảm khoảng 63,0%, với 297 byte hồ sơ. Token hội thoại của hai agent gần nhau vì chênh lệch chủ yếu đến từ lịch sử được xử lý lặp lại.

Hồ sơ bền vững giúp đọc lại qua instance mới và có thể giữ một dữ kiện sai nếu mẫu trích xuất hiểu nhầm câu. Summary ngắn có thể bỏ sót chi tiết. Điểm Stress 1,000 chỉ xác nhận các chuỗi kỳ vọng trong ba câu của suite. So khớp chuỗi có thể cho điểm dù câu trả lời chứa thông tin sai bên cạnh chuỗi đúng. Token trong bảng là ước lượng của mô phỏng.

Bốn test cá nhân xác nhận đọc, ghi, sửa và tách hồ sơ giữa hai user, giữ dữ kiện cũ cùng tin gần nhất qua nhiều lần compact, recall bằng Advanced mới và so sánh prompt trên hội thoại dài. Một ca riêng dùng hồ sơ Thanh Mai để kiểm tra lỗi từng xuất hiện khi yêu cầu nhắc lại thiếu dấu hỏi bị lưu thành hồ sơ. Sau khi chặn câu hỏi ngầm và yêu cầu recall ở bước trích, test xác nhận tên, đồ uống và thú cưng giữ đúng sau khi khởi tạo lại. [Test cá nhân](../../lab/tests/student/test_agents.py)

Lần kiểm tra cuối có 27 test core, 7 test cá nhân gồm 2 test bonus, 54 test toàn bộ và 39/39 file khóa khớp. Trên Windows, pytest từng gặp `WinError 5` tại thư mục tạm mặc định. Đặt `--basetemp` trong `.pytest_cache` giúp nhóm test dùng `tmp_path` chạy thành công. [Log core](../../lab/results/pytest-core.txt) · [Log test cá nhân](../../lab/results/pytest-student.txt)

## Bonus và tự đánh giá

- **B1 · Confidence threshold (+3).** Advanced chấm từng câu có dấu hiệu do dự như “có lẽ” ở mức 0,4 và câu khẳng định ở mức 1,0. Fact chỉ được ghi khi đạt `PROFILE_CONFIDENCE_THRESHOLD` (mặc định 0,7). Trong test đối chứng, với câu “Có lẽ mình sống ở Huế”, ngưỡng 0,3 cho phép lưu giá trị `Huế` vào trường nơi ở, còn ngưỡng 0,7 bỏ qua dữ kiện này. Cả hai lưu được lời xác nhận nơi ở sau đó và đọc đúng giá trị qua thread mới. Điểm là quy tắc dựa trên câu chữ nên có thể bỏ qua dữ kiện đúng được diễn đạt dè dặt.
- **B2 · Memory decay (+3).** `PROFILE_TTL_SECONDS` mặc định là `0` để tắt decay. Khi bật, Advanced đánh dấu thời điểm ghi phong cách trả lời, mối quan tâm, đồ uống và món ăn. Agent xóa trường đã hết hạn ở lượt xử lý tiếp theo. Tên, nơi ở, nghề và thú cưng được giữ. Các hồ sơ cũ chỉ bắt đầu tính tuổi cho một trường từ khi trường đó được ghi lại với TTL bật. Test dùng đồng hồ giả và một instance mới. Sau 9 giây cả hai cấu hình nhớ trà sen. Sau 10 giây cấu hình TTL 10 quên trà sen nhưng vẫn nhớ tên Mai, còn cấu hình TTL 0 vẫn nhớ cả hai. Sở thích vẫn còn đúng có thể bị quên nếu người dùng chưa nhắc lại. Decay áp dụng cho hồ sơ bền vững, nên lịch sử của thread đang mở vẫn có thể chứa dữ kiện cũ.
- **B3 · Live mode (+4).** Advanced dùng cấu hình provider của bài để gửi hồ sơ, summary và tin nhắn gần nhất đến model. Với Ollama cục bộ `qwen3:4b-instruct`, cả hai chế độ recall đúng “Mai Anh” ở thread mới. Offline trả “Tên: Mai Anh” với 12 token prompt ước lượng. Live trả “Mình tên Mai Anh.” với 69 token prompt ước lượng do có chỉ dẫn và định dạng ngữ cảnh. Phép đối chứng này kiểm tra một câu recall. Live có thể trả lời khác giữa các lần chạy, có độ trễ cao hơn và gửi nội dung hồ sơ đến endpoint đã cấu hình. Lần chạy này dùng endpoint cục bộ và dữ liệu giả. [Log live](../../lab/results/bonus-live.txt)

Lệnh chạy hai test đối chứng B1–B2 từ thư mục gốc trong PowerShell:

```powershell
$labTestTemp = Join-Path $PWD ('.pytest_cache\bonus-' + [guid]::NewGuid())
python lab/tools/test_lab.py lab/tests/student/test_bonus.py --basetemp $labTestTemp -v
```

Kết quả thực tế là 2 test bonus và 54 test toàn bộ chạy thành công. [Log test bonus](../../lab/results/bonus-memory.txt)

Để tái hiện phép đối chứng B3 với Ollama đang chạy và model đã có sẵn:

```powershell
$env:LLM_PROVIDER = 'ollama'
$env:LLM_MODEL = 'qwen3:4b-instruct'
$env:OLLAMA_BASE_URL = 'http://127.0.0.1:11434'
$env:LAB_FORCE_OFFLINE = '0'
$env:PROFILE_TTL_SECONDS = '0'
$env:PYTHONPATH = 'lab/src'
@'
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from agent_advanced import AdvancedAgent
from config import load_config

with TemporaryDirectory(dir=".pytest_cache") as state:
    config = replace(load_config(), state_dir=Path(state), confidence_threshold=0.7)
    offline = AdvancedAgent(config, force_offline=True)
    offline.reply("demo", "train", "M\u00ecnh t\u00ean l\u00e0 Mai Anh.")
    for agent in (offline, AdvancedAgent(config)):
        result = agent.reply("demo", "recall", "M\u00ecnh t\u00ean g\u00ec?")
        assert "mai anh" in result["response"].casefold()
        print(result)
'@ | python -
```

- **Tự đánh giá bonus** — 10/10 theo B1–B3, chờ người chấm xác nhận.
- **Tự đánh giá phần bắt buộc** — C1 5/5, C2 10/10, C3 15/15, C4 10/10, C5 15/15, C6 10/10, C7 10/10, C8 10/10, C9 5/5, C10 10/10. Tổng đề xuất 100/100 theo bằng chứng tự kiểm, chờ người chấm xác nhận.

## AI, tài liệu tham khảo và khó khăn

Tôi dùng ChatGPT/Codex để đọc đề, nhận code mẫu theo từng bước cho bộ nhớ, hai agent, benchmark và test, xử lý lỗi thư mục tạm, rà soát lỗi ghi nhầm yêu cầu recall, triển khai bonus và soạn báo cáo. Tôi đối chiếu yêu cầu bằng test, hai lần benchmark offline và lần gọi Ollama cục bộ với dữ liệu giả. [Quy định](../../docs/RULES.md) · [Hợp đồng](../../docs/contracts.md) · [Rubric](../../docs/RUBRIC.md)
