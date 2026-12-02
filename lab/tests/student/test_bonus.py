from dataclasses import replace

import agent_advanced
from agent_advanced import AdvancedAgent
from config import load_config


def test_confidence_threshold_controls_persistence(tmp_path, monkeypatch):
    monkeypatch.delenv("PROFILE_TTL_SECONDS", raising=False)
    config = load_config(tmp_path)
    uncertain = "Có lẽ mình sống ở Huế."
    confirmed = "Mình sống ở Đà Lạt."
    question = "Mình đang sống ở đâu?"

    for label, threshold, should_save in (("low", 0.3, True), ("high", 0.7, False)):
        settings = replace(
            config, state_dir=tmp_path / label, confidence_threshold=threshold
        )
        writer = AdvancedAgent(settings, force_offline=True)
        writer.reply("reader", "learn", uncertain)
        restarted = AdvancedAgent(settings, force_offline=True)
        answer = restarted.reply("reader", "fresh", question)["response"]
        assert ("Huế" in writer.profile_store.read_text("reader")) is should_save
        assert ("Huế" in answer) is should_save

        writer.reply("reader", "learn", confirmed)
        answer = restarted.reply("reader", "fresh-again", question)["response"]
        assert "Đà Lạt" in answer
        assert "Huế" not in answer


def test_decay_survives_restart_and_preserves_identity(tmp_path, monkeypatch):
    config = replace(load_config(tmp_path), confidence_threshold=0.7)
    now = 1_000
    monkeypatch.setattr(agent_advanced, "time", lambda: now)

    for ttl in (0, 10):
        now = 1_000
        monkeypatch.setenv("PROFILE_TTL_SECONDS", str(ttl))
        settings = replace(config, state_dir=tmp_path / str(ttl))
        writer = AdvancedAgent(settings, force_offline=True)
        writer.reply("reader", "learn", "Mình tên là Mai. Đồ uống yêu thích là trà sen.")

        now += 9
        restarted = AdvancedAgent(settings, force_offline=True)
        question = "Tên mình và đồ uống yêu thích là gì?"
        assert "trà sen" in restarted.reply("reader", "before", question)["response"]

        now += 1
        answer = restarted.reply("reader", "after", question)["response"]
        assert "Mai" in answer
        assert ("trà sen" in answer) is (ttl == 0)
        assert ("trà sen" in restarted.profile_store.read_text("reader")) is (ttl == 0)
