from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from config import load_config
from memory_store import CompactMemoryManager, UserProfileStore


def make_config(tmp_path: Path):
    return replace(
        load_config(tmp_path),
        state_dir=tmp_path / "agent-state",
        compact_threshold_tokens=100,
        compact_keep_messages=2,
    )


def test_user_markdown_read_write_edit(tmp_path: Path) -> None:
    store = UserProfileStore(tmp_path / "profiles")
    assert store.read_text("mai") == ""

    path = store.write_text("mai", "Huế và Huế")
    store.write_text("nam", "Cần Thơ")
    assert path.name == "User.md"
    assert store.edit_text("mai", "Huế", "Đà Lạt") is True
    assert store.edit_text("mai", "Hải Phòng", "Hội An") is False

    reopened = UserProfileStore(store.root_dir)
    assert reopened.read_text("mai") == "Đà Lạt và Huế"
    assert reopened.read_text("nam") == "Cần Thơ"


def test_compact_trigger(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    manager = CompactMemoryManager(
        threshold_tokens=config.compact_threshold_tokens,
        keep_messages=config.compact_keep_messages,
    )
    manager.append("main", "user", "Mình tên là Khánh Linh.")

    recent = []
    for index in range(8):
        content = f"Ghi chú số {index}. " + "Bối cảnh kỹ thuật chi tiết. " * 20
        recent.append({"role": "user", "content": content})
        manager.append("main", "user", content)

    context = manager.context("main")
    assert context["compactions"] >= 2
    assert context["messages"] == recent[-2:]
    assert "Khánh Linh" in context["summary"]
    assert manager.compaction_count("other") == 0


def test_cross_session_recall(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    baseline = BaselineAgent(config, force_offline=True)
    advanced = AdvancedAgent(config, force_offline=True)

    for agent in (baseline, advanced):
        agent.reply("learner", "learn", "Mình tên là Khánh Linh.")
        same_thread = agent.reply("learner", "learn", "Mình tên gì?")
        assert "khánh linh" in same_thread["response"].casefold()

    restarted = AdvancedAgent(config, force_offline=True)
    advanced_answer = restarted.reply("learner", "fresh", "Mình tên gì?")
    baseline_answer = baseline.reply("learner", "fresh", "Mình tên gì?")
    other_answer = restarted.reply("other", "fresh", "Mình tên gì?")

    assert "khánh linh" in advanced_answer["response"].casefold()
    assert "khánh linh" not in baseline_answer["response"].casefold()
    assert "khánh linh" not in other_answer["response"].casefold()


def test_compact_reduces_prompt_load_on_long_thread(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    baseline = BaselineAgent(config, force_offline=True)
    advanced = AdvancedAgent(config, force_offline=True)

    for index in range(24):
        message = f"Lượt {index}. " + "Tài liệu mô tả hệ thống và quy trình kiểm tra. " * 16
        baseline.reply("learner", "long", message)
        advanced.reply("learner", "long", message)

    assert advanced.compaction_count("long") > 0
    assert 0 < advanced.prompt_token_usage("long") < baseline.prompt_token_usage("long")


def test_recall_without_question_mark_preserves_profile(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    agent = AdvancedAgent(config, force_offline=True)
    agent.reply(
        "reader", "learn",
        "Mình tên là Thanh Mai. Đồ uống yêu thích là nước mơ. Mình nuôi mèo.",
    )
    original = agent.profile_store.read_text("reader")
    agent.reply("reader", "recall", "Bạn nhớ lại đồ uống yêu thích là gì.")
    agent.reply("reader", "recall", "Nhắc lại mình tên và mình nuôi con gì.")
    assert agent.profile_store.read_text("reader") == original

    restarted = AdvancedAgent(config, force_offline=True)
    answer = restarted.reply(
        "reader", "new", "Mình tên gì, đồ uống yêu thích và thú cưng là gì?"
    )["response"]
    assert all(value in answer for value in ("Thanh Mai", "nước mơ", "mèo"))
