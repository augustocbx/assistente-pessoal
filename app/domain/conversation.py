from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Message:
    role: str  # "user" | "assistant"
    content: list[dict[str, Any]]
    created_at: datetime = field(default_factory=datetime.utcnow)

    @classmethod
    def user(cls, text: str) -> "Message":
        return cls(role="user", content=[{"type": "text", "text": text}])

    @classmethod
    def assistant(cls, content: list[dict[str, Any]]) -> "Message":
        return cls(role="assistant", content=content)

    def to_api_dict(self) -> dict[str, Any]:
        return {"role": self.role, "content": self.content}


@dataclass
class Conversation:
    id: int
    telegram_chat_id: int
    created_at: datetime
    messages: list[Message] = field(default_factory=list)
