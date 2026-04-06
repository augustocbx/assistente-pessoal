from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Reminder:
    id: int
    telegram_chat_id: int
    telegram_user_id: int
    text: str
    remind_at: datetime
    recurrence: str | None
    apscheduler_job_id: str
    is_active: bool
    created_at: datetime
