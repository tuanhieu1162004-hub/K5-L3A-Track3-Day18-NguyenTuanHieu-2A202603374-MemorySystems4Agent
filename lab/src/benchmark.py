from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from typing import Any

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from config import load_config


@dataclass
class BenchmarkRow:
    agent_name: str
    agent_tokens_only: int
    prompt_tokens_processed: int
    recall_score: float
    response_quality: float
    memory_growth_bytes: int
    compactions: int


def load_conversations(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def recall_points(answer: str, expected: list[str]) -> float:
    if not expected:
        return 0.0

    normalized_answer = _normalize(answer)
    matched = sum(_normalize(value) in normalized_answer for value in expected)

    if matched == len(expected):
        return 1.0
    return 0.5 if matched else 0.0


def heuristic_quality(answer: str, expected: list[str]) -> float:
    if not answer.strip() or not expected:
        return 0.0

    normalized_answer = _normalize(answer)
    matched = sum(_normalize(value) in normalized_answer for value in expected)
    return 5.0 * matched / len(expected)


def run_agent_benchmark(
    agent_name: str, agent, conversations: list[dict[str, Any]], config
) -> BenchmarkRow:
    user_ids = {conversation["user_id"] for conversation in conversations}
    memory_before = sum(agent.memory_file_size(user_id) for user_id in user_ids)
    thread_ids: list[str] = []
    recall_scores: list[float] = []
    quality_scores: list[float] = []

    for index, conversation in enumerate(conversations):
        user_id = conversation["user_id"]
        training_thread = f"train-{index}"
        thread_ids.append(training_thread)

        for turn in conversation["turns"]:
            agent.reply(user_id, training_thread, turn)

        for question_index, item in enumerate(conversation["recall_questions"]):
            recall_thread = f"recall-{index}-{question_index}"
            thread_ids.append(recall_thread)

            answer = agent.reply(user_id, recall_thread, item["question"])["response"]
            expected = item["expected_contains"]
            recall_scores.append(recall_points(answer, expected))
            quality_scores.append(heuristic_quality(answer, expected))

    memory_after = sum(agent.memory_file_size(user_id) for user_id in user_ids)

    return BenchmarkRow(
        agent_name=agent_name,
        agent_tokens_only=sum(agent.token_usage(thread) for thread in thread_ids),
        prompt_tokens_processed=sum(
            agent.prompt_token_usage(thread) for thread in thread_ids
        ),
        recall_score=mean(recall_scores) if recall_scores else 0.0,
        response_quality=mean(quality_scores) if quality_scores else 0.0,
        memory_growth_bytes=memory_after - memory_before,
        compactions=sum(agent.compaction_count(thread) for thread in thread_ids),
    )


def format_rows(rows: list[BenchmarkRow]) -> str:
    lines = [
        "| Agent | Agent tokens only | Prompt tokens processed | "
        "Cross-session recall | Response quality | Memory growth (bytes) | Compactions |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    for row in rows:
        lines.append(
            f"| {row.agent_name} | {row.agent_tokens_only} | "
            f"{row.prompt_tokens_processed} | {row.recall_score:.3f} | "
            f"{row.response_quality:.2f} | {row.memory_growth_bytes} | "
            f"{row.compactions} |"
        )
    return "\n".join(lines)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    config = load_config(root)
    data_dir = root / "lab" / "raw-data"
    suites = [
        ("Standard benchmark", "conversations.json"),
        ("Long-context stress benchmark", "advanced_long_context.json"),
    ]

    for title, filename in suites:
        conversations = load_conversations(data_dir / filename)
        with TemporaryDirectory(prefix="memory-benchmark-") as temp_dir:
            suite_dir = Path(temp_dir)
            baseline_config = replace(config, state_dir=suite_dir / "baseline")
            advanced_config = replace(config, state_dir=suite_dir / "advanced")
            baseline = BaselineAgent(baseline_config, force_offline=True)
            advanced = AdvancedAgent(advanced_config, force_offline=True)

            rows = [
                run_agent_benchmark("Baseline", baseline, conversations, baseline_config),
                run_agent_benchmark("Advanced", advanced, conversations, advanced_config),
            ]

        print(f"\n## {title}\n")
        print(format_rows(rows))


if __name__ == "__main__":
    main()