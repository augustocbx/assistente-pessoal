"""Tests for individual tools."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.shared.exceptions import ToolExecutionError


@pytest.mark.asyncio
async def test_web_search_returns_results():
    """Web search tool should parse DuckDuckGo results correctly."""
    from app.infrastructure.tools.web_search import run

    mock_results = [
        {"title": "Open Finance", "href": "https://example.com", "body": "Texto resumo"},
    ]

    with patch("app.infrastructure.tools.web_search.DDGS") as mock_ddgs:
        mock_ddgs.return_value.__enter__.return_value.text.return_value = mock_results

        result = await run({"query": "Open Finance Brasil", "max_results": 1}, context=None)

    assert result["query"] == "Open Finance Brasil"
    assert len(result["results"]) == 1
    assert result["results"][0]["title"] == "Open Finance"
    assert result["results"][0]["url"] == "https://example.com"


@pytest.mark.asyncio
async def test_web_search_empty_results():
    """Web search should handle empty results gracefully."""
    from app.infrastructure.tools.web_search import run

    with patch("app.infrastructure.tools.web_search.DDGS") as mock_ddgs:
        mock_ddgs.return_value.__enter__.return_value.text.return_value = []

        result = await run({"query": "query sem resultado"}, context=None)

    assert result["results"] == []
    assert "message" in result


@pytest.mark.asyncio
async def test_web_search_error_raises_tool_exception():
    """DuckDuckGo failure should raise ToolExecutionError."""
    from app.infrastructure.tools.web_search import run

    with patch("app.infrastructure.tools.web_search.DDGS") as mock_ddgs:
        mock_ddgs.return_value.__enter__.return_value.text.side_effect = Exception("Timeout")

        with pytest.raises(ToolExecutionError) as exc_info:
            await run({"query": "test"}, context=None)

    assert "web_search" in str(exc_info.value)


@pytest.mark.asyncio
async def test_tool_registry_dispatch_unknown_tool():
    """Dispatching an unknown tool should raise ToolExecutionError."""
    from app.infrastructure.llm.tool_registry import dispatch, ToolContext

    context = MagicMock(spec=ToolContext)
    with pytest.raises(ToolExecutionError) as exc_info:
        await dispatch("nonexistent_tool", {}, context)

    assert "Unknown tool" in str(exc_info.value)
