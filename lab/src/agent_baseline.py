from __future__ import annotations
import json
from dataclasses import dataclass, field
from typing import Any

from config import LabConfig, load_config
from memory_store import PROFILE_FIELDS, estimate_tokens, extract_profile_updates
from vi_text import normalize_text



@dataclass
class SessionState:
    messages: list[dict[str, str]] = field(default_factory=list)
    token_usage: int = 0
    prompt_tokens_processed: int = 0


class BaselineAgent:
    """TODO CP2: implement Agent A.

    Requirements:
    - Within-session memory only
    - No persistent `User.md`
    - Should forget long-term facts across new threads
    """

    def __init__(
        self, config: LabConfig | None = None, force_offline: bool = False
    ) -> None:
        self.config = config or load_config()
        self.force_offline = force_offline
        self.sessions: dict[str, SessionState] = {}
        self.session_keys: dict[str, set[str]] = {}
        self.langchain_agent = None

    def reply(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        session_key = json.dumps([user_id, thread_id])
        self.session_keys.setdefault(thread_id, set()).add(session_key)
        return self._reply_offline(session_key, message)

    def token_usage(self, thread_id: str) -> int:
        return sum(
            self.sessions[key].token_usage
            for key in self.session_keys.get(thread_id, ())
        )

    def prompt_token_usage(self, thread_id: str) -> int:
        return sum(
            self.sessions[key].prompt_tokens_processed
            for key in self.session_keys.get(thread_id, ())
        )

    def compaction_count(self, thread_id: str) -> int:
        return 0

    def memory_file_size(self, user_id: str) -> int:
        return 0

    def _reply_offline(self, thread_id: str, message: str) -> dict[str, Any]:
        session = self.sessions.setdefault(thread_id, SessionState())
        session.messages.append({"role": "user", "content": message})

        prompt_tokens = sum(
            estimate_tokens(item["content"]) for item in session.messages
        )

        facts: dict[str, str] = {}
        for item in session.messages:
            if item["role"] == "user":
                facts.update(extract_profile_updates(item["content"]))

        question = normalize_text(message).casefold()
        response = "Mình đã đọc tin nhắn của bạn."
        if "?" in question or any(
            phrase in question
            for phrase in ("nhắc lại", "nhớ lại", "tóm tắt về mình", "tóm tắt ngắn về mình")
        ):
            keywords = {
                "name": ("tên", "gọi mình"),
                "location": ("ở đâu", "nơi ở", "sống ở", "thành phố"),
                "profession": ("nghề", "công việc", "làm gì"),
                "response_style": ("style", "phong cách", "kiểu trả lời", "cách trả lời"),
                "interests": ("quan tâm", "chủ đề kỹ thuật"),
                "favorite_drink": ("đồ uống", "thích uống"),
                "favorite_food": ("món ăn", "món yêu thích", "thích ăn"),
                "pet": ("thú cưng", "nuôi con", "nuôi gì"),
            }
            answers = [
                f"{PROFILE_FIELDS[field]}: {facts[field]}"
                for field, phrases in keywords.items()
                if field in facts and any(phrase in question for phrase in phrases)
            ]
            response = "\n".join(answers) or "Mình chưa có thông tin đó trong cuộc trò chuyện này."

        session.messages.append({"role": "assistant", "content": response})
        session.token_usage += estimate_tokens(message) + estimate_tokens(response)
        session.prompt_tokens_processed += prompt_tokens

        return {"response": response, "prompt_tokens": prompt_tokens}

    def _maybe_build_langchain_agent(self):
        """TUỲ CHỌN (bonus live mode) — bỏ qua được nếu chỉ làm offline.

        Optionally wire `create_agent` + `InMemorySaver` here.

        Use `build_chat_model(self.config.model)` so the baseline can run with any supported provider.
        """

        raise NotImplementedError
