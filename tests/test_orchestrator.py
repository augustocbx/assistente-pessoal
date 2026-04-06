"""Tests for the LLM orchestration loop."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.application.chat_service import handle_message, _extract_text


@pytest.mark.asyncio
async def test_simple_text_response(db_session):
    """When Claude returns end_turn with a text block, the text is returned directly."""
    mock_block = MagicMock()
    mock_block.type = "text"
    mock_block.text = "Olá! Como posso ajudar?"

    mock_response = MagicMock()
    mock_response.stop_reason = "end_turn"
    mock_response.content = [mock_block]
    mock_response.model_dump = MagicMock(return_value={"type": "text", "text": "Olá! Como posso ajudar?"})

    with patch("app.application.chat_service.claude.call_claude", new_callable=AsyncMock) as mock_claude:
        mock_claude.return_value = mock_response

        # Mock model_dump on blocks for storage
        mock_block.model_dump.return_value = {"type": "text", "text": "Olá! Como posso ajudar?"}

        result = await handle_message(
            chat_id=111,
            user_id=222,
            text="Oi",
            session=db_session,
        )

    assert "Olá" in result


@pytest.mark.asyncio
async def test_tool_use_loop(db_session):
    """When Claude requests a tool, the loop executes it and returns the final response."""
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.id = "toolu_01"
    tool_block.name = "web_search"
    tool_block.input = {"query": "Open Finance Brasil"}
    tool_block.model_dump.return_value = {
        "type": "tool_use", "id": "toolu_01", "name": "web_search", "input": {"query": "Open Finance Brasil"}
    }

    tool_response = MagicMock()
    tool_response.stop_reason = "tool_use"
    tool_response.content = [tool_block]

    final_text_block = MagicMock()
    final_text_block.type = "text"
    final_text_block.text = "Aqui estão as notícias sobre Open Finance."
    final_text_block.model_dump.return_value = {"type": "text", "text": "Aqui estão as notícias sobre Open Finance."}

    final_response = MagicMock()
    final_response.stop_reason = "end_turn"
    final_response.content = [final_text_block]

    tool_result = {"results": [{"title": "Open Finance", "url": "http://example.com", "snippet": "..."}]}

    with (
        patch("app.application.chat_service.claude.call_claude", new_callable=AsyncMock) as mock_claude,
        patch("app.application.chat_service.tool_registry.dispatch", new_callable=AsyncMock) as mock_dispatch,
    ):
        mock_claude.side_effect = [tool_response, final_response]
        mock_dispatch.return_value = tool_result

        result = await handle_message(
            chat_id=111,
            user_id=222,
            text="Pesquise sobre Open Finance",
            session=db_session,
        )

    assert "Open Finance" in result
    mock_dispatch.assert_awaited_once()


def test_extract_text_from_content_blocks():
    """_extract_text should join all text blocks."""
    blocks = [
        MagicMock(type="text", text="Parte 1."),
        MagicMock(type="tool_use"),
        MagicMock(type="text", text="Parte 2."),
    ]
    # Ensure tool_use block doesn't have .text to avoid AttributeError
    blocks[1].text = None

    result = _extract_text(blocks)
    assert "Parte 1." in result
    assert "Parte 2." in result
