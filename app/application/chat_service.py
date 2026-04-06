"""
Core orchestration: receives a user message, runs the Claude tool-use loop,
persists history, and returns the final text response.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.infrastructure.llm import claude, tool_registry
from app.infrastructure.repositories.conversation_repo import ConversationRepository
from app.shared.exceptions import LLMError, ToolExecutionError

logger = logging.getLogger(__name__)
settings = get_settings()


async def handle_message(
    chat_id: int,
    user_id: int,
    text: str,
    session: AsyncSession,
) -> str:
    """
    Full agentic loop:
    1. Load conversation history
    2. Append user message
    3. Call Claude → check for tool_use
    4. Execute tools concurrently
    5. Feed results back to Claude
    6. Repeat until stop_reason == "end_turn"
    7. Return final text response
    """
    repo = ConversationRepository(session)
    context = tool_registry.ToolContext(chat_id=chat_id, user_id=user_id, session=session)

    # Get or create conversation
    conv = await repo.get_or_create(chat_id)

    # Persist user message
    user_content = [{"type": "text", "text": text}]
    await repo.append_message(conv.id, "user", user_content)

    # Load recent history (includes the message we just added)
    history = await repo.get_recent_messages(conv.id, limit=settings.llm_history_limit)

    for iteration in range(settings.llm_max_iterations):
        logger.info("LLM iteration %d for chat_id=%d", iteration + 1, chat_id)

        try:
            response = await claude.call_claude(history, tools=tool_registry.TOOL_DEFINITIONS)
        except LLMError as e:
            logger.error("LLM call failed: %s", e)
            return "Desculpe, ocorreu um erro ao processar sua mensagem. Tente novamente."

        # Persist assistant response
        assistant_content = [block.model_dump() for block in response.content]
        await repo.append_message(conv.id, "assistant", assistant_content)
        history.append({"role": "assistant", "content": assistant_content})

        # Check stop reason
        if response.stop_reason == "end_turn":
            await session.commit()
            return _extract_text(response.content)

        if response.stop_reason == "tool_use":
            tool_results = await _execute_tools(response.content, context)

            # Tool results must be role="user" per Claude API spec
            await repo.append_message(conv.id, "user", tool_results)
            history.append({"role": "user", "content": tool_results})
            # Continue loop — Claude will process results
            continue

        # Unexpected stop reason
        logger.warning("Unexpected stop_reason: %s", response.stop_reason)
        await session.commit()
        return _extract_text(response.content) or "Não entendi a resposta. Tente novamente."

    await session.commit()
    logger.warning("Max iterations reached for chat_id=%d", chat_id)
    return "Atingi o limite de iterações ao processar sua solicitação. Por favor, tente reformular."


async def _execute_tools(
    content_blocks: list[Any], context: tool_registry.ToolContext
) -> list[dict[str, Any]]:
    """Execute all tool_use blocks concurrently and return tool_result blocks."""
    tool_use_blocks = [b for b in content_blocks if b.type == "tool_use"]

    async def run_one(block: Any) -> dict[str, Any]:
        try:
            result = await tool_registry.dispatch(block.name, block.input, context)
            return {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": json.dumps(result, ensure_ascii=False, default=str),
            }
        except ToolExecutionError as e:
            logger.error("Tool '%s' failed: %s", e.tool_name, e.reason)
            return {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": json.dumps({"error": e.reason}, ensure_ascii=False),
                "is_error": True,
            }

    return await asyncio.gather(*[run_one(b) for b in tool_use_blocks])


def _extract_text(content_blocks: list[Any]) -> str:
    """Extract and join all text blocks from the response."""
    parts = []
    for block in content_blocks:
        block_type = getattr(block, "type", None) or block.get("type")
        if block_type == "text":
            text = getattr(block, "text", None) or block.get("text", "")
            if text:
                parts.append(text)
    return "\n".join(parts).strip()
