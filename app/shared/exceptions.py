class AgentError(Exception):
    """Base exception for the assistant."""


class UnauthorizedUserError(AgentError):
    """Raised when a Telegram user is not in the allowlist."""


class ToolExecutionError(AgentError):
    """Raised when a tool fails to execute."""

    def __init__(self, tool_name: str, reason: str) -> None:
        self.tool_name = tool_name
        self.reason = reason
        super().__init__(f"Tool '{tool_name}' failed: {reason}")


class LLMError(AgentError):
    """Raised when the LLM call fails."""


class ReminderNotFoundError(AgentError):
    """Raised when a reminder is not found or does not belong to the user."""


class GmailNotConfiguredError(AgentError):
    """Raised when Gmail credentials are missing or not yet authorized."""
