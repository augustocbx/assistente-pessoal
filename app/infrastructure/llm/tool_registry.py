"""
Tool registry: maps tool names to their definitions and implementations.

To add a new tool:
1. Create a function in app/infrastructure/tools/<name>.py
2. Add its JSON schema definition to TOOL_DEFINITIONS below
3. Register the function in _TOOL_HANDLERS below
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from app.shared.exceptions import ToolExecutionError

logger = logging.getLogger(__name__)

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "web_search",
        "description": (
            "Pesquisa na web usando DuckDuckGo. Use para responder perguntas sobre "
            "fatos atuais, notícias, informações gerais ou quando precisar de URLs."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Termo de busca"},
                "max_results": {
                    "type": "integer",
                    "description": "Número máximo de resultados (padrão: 5)",
                    "default": 5,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "create_reminder",
        "description": (
            "Cria um lembrete para o usuário em um horário específico. "
            "Exemplos: 'me lembre amanhã às 9h de pagar o boleto'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Texto do lembrete"},
                "remind_at": {
                    "type": "string",
                    "description": "Data e hora em formato ISO 8601 (ex: 2024-07-15T09:00:00)",
                },
                "recurrence": {
                    "type": "string",
                    "description": "Expressão cron para recorrência (opcional, ex: '0 9 * * 1' para toda segunda às 9h)",
                },
            },
            "required": ["text", "remind_at"],
        },
    },
    {
        "name": "list_reminders",
        "description": "Lista todos os lembretes ativos do usuário.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "cancel_reminder",
        "description": "Cancela um lembrete pelo seu ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "reminder_id": {
                    "type": "integer",
                    "description": "ID do lembrete a cancelar",
                }
            },
            "required": ["reminder_id"],
        },
    },
    {
        "name": "gmail_list_messages",
        "description": (
            "Lista e-mails recentes do Gmail. Retorna remetente, assunto, data e trecho. "
            "Use queries Gmail como 'is:unread', 'from:david', 'subject:DNS'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "max_results": {"type": "integer", "default": 10},
                "query": {
                    "type": "string",
                    "description": "Query no formato Gmail search (opcional)",
                },
            },
        },
    },
    {
        "name": "gmail_get_message",
        "description": "Obtém o conteúdo completo de um e-mail pelo seu ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "message_id": {"type": "string", "description": "ID do e-mail do Gmail"}
            },
            "required": ["message_id"],
        },
    },
]


class ToolContext:
    """Context passed to every tool execution, allowing tools to access request-scoped state."""

    def __init__(self, chat_id: int, user_id: int, session: Any) -> None:
        self.chat_id = chat_id
        self.user_id = user_id
        self.session = session


async def dispatch(
    tool_name: str, tool_input: dict[str, Any], context: ToolContext
) -> dict[str, Any]:
    """Dispatch a tool call to its handler. Returns a structured result dict."""
    # Import here to avoid circular imports
    from app.infrastructure.tools import web_search, reminder_tool, gmail_tool

    handlers: dict[str, Any] = {
        "web_search": web_search.run,
        "create_reminder": reminder_tool.create,
        "list_reminders": reminder_tool.list_all,
        "cancel_reminder": reminder_tool.cancel,
        "gmail_list_messages": gmail_tool.list_messages,
        "gmail_get_message": gmail_tool.get_message,
    }

    handler = handlers.get(tool_name)
    if handler is None:
        raise ToolExecutionError(tool_name, f"Unknown tool: {tool_name}")

    logger.info("Executing tool '%s' with input: %s", tool_name, tool_input)
    try:
        result = await handler(tool_input, context)
        logger.info("Tool '%s' completed successfully.", tool_name)
        return result
    except ToolExecutionError:
        raise
    except Exception as e:
        logger.error("Tool '%s' raised unexpected error: %s", tool_name, e)
        raise ToolExecutionError(tool_name, str(e)) from e
