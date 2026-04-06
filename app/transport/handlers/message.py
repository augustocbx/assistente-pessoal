"""
Main message handler: delegates to chat_service and replies.
"""
from __future__ import annotations

import logging

from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from app.infrastructure.db.session import get_session

logger = logging.getLogger(__name__)

router = Router(name="message")


@router.message(CommandStart())
async def handle_start(message: Message) -> None:
    await message.answer(
        "👋 Olá! Sou seu assistente pessoal.\n\n"
        "Posso ajudar com:\n"
        "• 🔍 Busca web\n"
        "• 🔔 Lembretes\n"
        "• 📧 E-mails Gmail (leitura)\n\n"
        "Basta me enviar uma mensagem em linguagem natural!\n\n"
        "Use /ajuda para ver todos os comandos."
    )


@router.message(Command("ajuda"))
async def handle_help(message: Message) -> None:
    await message.answer(
        "*Comandos disponíveis:*\n\n"
        "/start — Mensagem de boas-vindas\n"
        "/ajuda — Esta mensagem\n"
        "/lembretes — Lista seus lembretes ativos\n\n"
        "*Exemplos de uso:*\n"
        "• \"Pesquise notícias sobre Open Finance no Brasil\"\n"
        "• \"Me lembre amanhã às 9h de pagar o boleto\"\n"
        "• \"Resuma meus últimos e-mails não lidos\"\n"
        "• \"Busque no meu Gmail mensagens do David sobre DNS\"\n"
        "• \"Quais são meus lembretes ativos?\"\n"
        "• \"O que você consegue fazer?\"",
        parse_mode="Markdown",
    )


@router.message(Command("lembretes"))
async def handle_list_reminders(message: Message) -> None:
    """Shortcut to list reminders without going through the LLM."""
    from app.infrastructure.repositories.reminder_repo import ReminderRepository

    async for session in get_session():
        repo = ReminderRepository(session)
        reminders = await repo.list_active(message.chat.id)

        if not reminders:
            await message.answer("Você não tem lembretes ativos.")
            return

        lines = ["*Seus lembretes ativos:*\n"]
        for r in reminders:
            lines.append(
                f"• *#{r.id}* — {r.text}\n"
                f"  📅 {r.remind_at.strftime('%d/%m/%Y às %H:%M')}"
                + (f"\n  🔁 Recorrência: `{r.recurrence}`" if r.recurrence else "")
            )
        await message.answer("\n\n".join(lines), parse_mode="Markdown")


@router.message()
async def handle_text(message: Message) -> None:
    """Handle all natural language messages through the LLM orchestrator."""
    from app.application.chat_service import handle_message

    if not message.text:
        await message.answer("Por favor, envie uma mensagem de texto.")
        return

    # Show typing indicator while processing
    await message.bot.send_chat_action(message.chat.id, "typing")

    async for session in get_session():
        response = await handle_message(
            chat_id=message.chat.id,
            user_id=message.from_user.id,
            text=message.text,
            session=session,
        )
        await message.answer(response)
