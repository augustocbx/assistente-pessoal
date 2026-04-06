"""
Thin async wrapper around the Anthropic client.
The orchestrator owns the tool-use loop; this module only handles the API call.
"""
from __future__ import annotations

import logging
from typing import Any

import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import get_settings
from app.shared.exceptions import LLMError

logger = logging.getLogger(__name__)
settings = get_settings()

_client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

SYSTEM_PROMPT = """Você é um assistente pessoal inteligente e objetivo, acessível via Telegram.

Diretrizes:
- Responda sempre em português, de forma clara e concisa.
- Para tarefas que exigem informações externas (busca web, e-mail, lembretes), use as ferramentas disponíveis.
- Ao criar lembretes, confirme o horário e o texto ao usuário.
- Para operações potencialmente sensíveis (ex: enviar e-mail), sempre peça confirmação explícita antes.
- Nunca invente informações — se não souber algo, diga isso ou busque na web.
- Ao listar resultados, seja objetivo: bullet points e formatação simples funcionam bem no Telegram.
- Se uma ferramenta retornar erro, informe o usuário de forma amigável e sugira alternativa.

Capacidades atuais:
- Busca web (DuckDuckGo)
- Lembretes e agendamentos
- Leitura de e-mails Gmail (listar, buscar e resumir)
"""


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10), reraise=True)
async def call_claude(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
) -> anthropic.types.Message:
    try:
        kwargs: dict[str, Any] = {
            "model": settings.llm_model,
            "max_tokens": settings.llm_max_tokens,
            "system": SYSTEM_PROMPT,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = tools

        return await _client.messages.create(**kwargs)
    except anthropic.APIError as e:
        logger.error("Anthropic API error: %s", e)
        raise LLMError(str(e)) from e
