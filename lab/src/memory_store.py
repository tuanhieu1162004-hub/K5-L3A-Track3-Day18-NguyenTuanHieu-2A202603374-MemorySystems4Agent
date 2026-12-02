from __future__ import annotations
import re
from dataclasses import dataclass, field
from pathlib import Path
from vi_text import split_sentences
# Schema gợi ý (CHO SẴN): các field mà câu hỏi recall trong `lab/raw-data/` cần tới.
# Không bắt buộc lưu đúng dạng key-value này (lưu câu khẳng định nguyên văn rồi truy xuất
# theo từ khoá cũng được); tách fact thành field có cấu trúc là hướng bonus "Entity extraction".
PROFILE_FIELDS = {
    "name": "Tên",
    "location": "Nơi ở hiện tại",
    "profession": "Nghề nghiệp hiện tại",
    "response_style": "Style trả lời mong muốn",
    "interests": "Mối quan tâm kỹ thuật",
    "favorite_drink": "Đồ uống yêu thích",
    "favorite_food": "Món ăn yêu thích",
    "pet": "Thú cưng",
}


def estimate_tokens(text: str) -> int:
    """Ước lượng một token cho mỗi bốn ký tự, làm tròn lên."""
    text = text.strip()
    return (len(text) + 3) // 4


@dataclass
class UserProfileStore:
    """Lưu một file hồ sơ Markdown riêng cho mỗi người dùng."""

    root_dir: Path

    def path_for(self, user_id: str) -> Path:
        root = self.root_dir.resolve()
        folder_name = "user-" + user_id.encode("utf-8").hex()
        path = (root / folder_name / "User.md").resolve()

        if not path.is_relative_to(root):
            raise ValueError("Đường dẫn hồ sơ nằm ngoài thư mục lưu trữ")

        return path

    def read_text(self, user_id: str) -> str:
        try:
            return self.path_for(user_id).read_bytes().decode("utf-8")
        except FileNotFoundError:
            return ""

    def write_text(self, user_id: str, content: str) -> Path:
        path = self.path_for(user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))
        return path

    def edit_text(self, user_id: str, search_text: str, replacement: str) -> bool:
        current = self.read_text(user_id)
        if not search_text or search_text not in current:
            return False

        updated = current.replace(search_text, replacement, 1)
        self.write_text(user_id, updated)
        return True

    def file_size(self, user_id: str) -> int:
        try:
            return self.path_for(user_id).stat().st_size
        except FileNotFoundError:
            return 0


def extract_profile_updates(message: str) -> dict[str, str]:
    """Trích dữ kiện hồ sơ từ câu khẳng định."""
    patterns = {
        "name": r"\b(?:(?:mình|tôi|em) tên(?: là)?|tên (?:mình|tôi|em) là)\s+(.+)",
        "location": (
            r"\b(?:mình|tôi|em) (?:hiện |đang |vẫn )?(?:sống ở|sinh sống ở|ở)\s+(.+)"
            r"|\bhiện(?: tại)? ở\s+(.+)"
            r"|\b(?:đã )?chuyển (?:(?:sang|qua) sống ở|(?:đến|tới)(?: sống ở)?)\s+(.+)"
        ),
        "profession": (
            r"\b(?:mình|tôi|em) (?:hiện |đang )?làm(?: nghề)?\s+(.+)"
            r"|\bnghề(?: nghiệp)?(?: hiện tại| của (?:mình|tôi|em))?(?: thì)?(?: vẫn)? là\s+(.+)"
            r"|\bgiờ chuyển sang\s+(.+)"
        ),
        "response_style": (
            r"\b(?:mình|tôi|em)\s+(?:vẫn\s+)?muốn\s+"
            r"(?:bạn\s+trả lời|(?:câu trả lời|style trả lời|phong cách trả lời)"
            r"(?:\s+theo dạng)?)\s+(.+)"
        ),
        "interests": (
            r"\b(?:mình|tôi|em)\s+(?:đang\s+)?quan tâm"
            r"(?:\s+(?:nhiều|nhất))?(?:\s+(?:đến|tới))?\s+(.+)"
        ),
        "favorite_drink": (
            r"\bđồ uống(?:\s+yêu thích)?"
            r"(?:\s+của\s+(?:mình|tôi|em))?\s+là\s+(.+)"
        ),
        "favorite_food": (
            r"\bmón(?:\s+ăn)?\s+yêu thích"
            r"(?:\s+của\s+(?:mình|tôi|em))?\s+là\s+(.+)"
        ),
        "pet": r"\b(?:mình|tôi|em)\s+(?:đang\s+)?nuôi\s+(.+)",
    }
    updates: dict[str, str] = {}

    for sentence in split_sentences(message):
        lowered = sentence.casefold()
        if "?" in sentence or re.search(
            r"\b(?:là gì|tên gì|con gì|ở đâu|làm gì|như thế nào|"
            r"phải không|đúng không|nhắc lại|nhớ lại|tóm tắt)\b",
            lowered,
        ) or any(
            phrase in lowered for phrase in ("câu đùa", "nói đùa", "đùa thôi")
        ):
            continue

        for field, pattern in patterns.items():
            for match in re.finditer(pattern, sentence, flags=re.IGNORECASE):
                value = next(group for group in match.groups() if group is not None)
                cut_pattern = r";|\s+(?:chứ không|rồi\b|nữa\b)"
                if field in {"name", "location", "profession"}:
                    cut_pattern += r"|,|\s+(?:dù\b|nhưng\b|để\b|và đang\b)"
                if field == "location":
                    cut_pattern += r"|\s+trong giai đoạn\b"

                value = re.split(
                    cut_pattern, value, maxsplit=1, flags=re.IGNORECASE
                )[0].strip(" .!,")

                if value and value.casefold() != "gì" and not value.casefold().startswith(
                    ("việc ", "ở ", "gì ", "là gì")
                ):
                    updates[field] = value

    return updates


def summarize_messages(messages: list[dict[str, str]], max_items: int = 6) -> str:
    """Giữ dữ kiện theo trường và một số trích đoạn ngắn từ lịch sử."""
    facts: dict[str, str] = {}
    excerpts: list[str] = []

    for message in messages:
        content = message["content"]

        if message["role"] == "summary":
            for line in content.splitlines():
                field_name, separator, value = line.partition(": ")
                if separator and field_name in PROFILE_FIELDS:
                    facts[field_name] = value
                elif line.startswith("- "):
                    excerpts.append(line[2:])
            continue

        if message["role"] == "user":
            updates = extract_profile_updates(content)
            if updates:
                facts.update(updates)
                continue

        excerpt = " ".join(content.split()[:12])
        if excerpt and excerpt not in excerpts:
            excerpts.append(excerpt)

    lines = [f"{name}: {value}" for name, value in facts.items()]
    if max_items > 0:
        lines.extend(f"- {excerpt}" for excerpt in excerpts[-max_items:])
    return "\n".join(lines)


@dataclass
class CompactMemoryManager:
    """Giữ tin nhắn gần nhất và tóm tắt lịch sử riêng cho từng thread."""

    threshold_tokens: int
    keep_messages: int
    state: dict[str, dict[str, object]] = field(default_factory=dict)

    def append(self, thread_id: str, role: str, content: str) -> None:
        thread = self.state.setdefault(thread_id, self.context(thread_id))
        messages = thread["messages"]
        messages.append({"role": role, "content": content})

        summary = thread["summary"]
        token_count = estimate_tokens(summary) + sum(
            estimate_tokens(message["content"]) for message in messages
        )
        old_count = len(messages) - self.keep_messages

        if token_count <= self.threshold_tokens or old_count <= 0:
            return

        old_messages = messages[:old_count]
        if summary:
            old_messages.insert(0, {"role": "summary", "content": summary})

        thread["summary"] = summarize_messages(old_messages)
        thread["messages"] = messages[old_count:]
        thread["compactions"] += 1

    def context(self, thread_id: str) -> dict[str, object]:
        return self.state.get(
            thread_id,
            {"messages": [], "summary": "", "compactions": 0},
        )

    def compaction_count(self, thread_id: str) -> int:
        return int(self.context(thread_id)["compactions"])
