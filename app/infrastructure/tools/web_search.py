"""
Web search tool using DuckDuckGo (no API key required).
"""
from __future__ import annotations

import logging
from typing import Any

from duckduckgo_search import DDGS
from tenacity import retry, stop_after_attempt, wait_exponential

from app.shared.exceptions import ToolExecutionError

logger = logging.getLogger(__name__)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=5), reraise=True)
async def run(tool_input: dict[str, Any], context: Any) -> dict[str, Any]:
    query: str = tool_input["query"]
    max_results: int = tool_input.get("max_results", 5)

    logger.info("Web search: query='%s', max_results=%d", query, max_results)

    try:
        with DDGS() as ddgs:
            raw_results = list(ddgs.text(query, max_results=max_results))
    except Exception as e:
        raise ToolExecutionError("web_search", f"DuckDuckGo search failed: {e}") from e

    if not raw_results:
        return {"results": [], "message": "Nenhum resultado encontrado para esta busca."}

    results = [
        {
            "title": r.get("title", ""),
            "url": r.get("href", ""),
            "snippet": r.get("body", ""),
        }
        for r in raw_results
    ]

    return {"query": query, "results": results}
