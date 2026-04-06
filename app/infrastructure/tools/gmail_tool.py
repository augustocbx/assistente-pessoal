"""
Gmail tool (read-only MVP).
Authenticates via OAuth2. Credentials must be mounted at GOOGLE_CREDENTIALS_PATH.
Run `docker exec -it agente python -m app.infrastructure.tools.gmail_auth` to authorize.
"""
from __future__ import annotations

import base64
import email as email_lib
import logging
import os
from typing import Any

from app.config import get_settings
from app.shared.exceptions import GmailNotConfiguredError, ToolExecutionError

logger = logging.getLogger(__name__)
settings = get_settings()

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def _get_service() -> Any:
    """Build and return an authenticated Gmail API service."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as e:
        raise GmailNotConfiguredError(
            "Google API libraries not installed. Check requirements.txt."
        ) from e

    creds = None
    token_path = settings.google_token_path
    creds_path = settings.google_credentials_path

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(creds_path):
                raise GmailNotConfiguredError(
                    f"Google credentials not found at {creds_path}. "
                    "See README for Gmail setup instructions."
                )
            flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(token_path, "w") as token_file:
            token_file.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def _extract_body(payload: dict) -> str:
    """Recursively extract plain text body from Gmail message payload."""
    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

    for part in payload.get("parts", []):
        body = _extract_body(part)
        if body:
            return body

    return ""


async def list_messages(tool_input: dict[str, Any], context: Any) -> dict[str, Any]:
    max_results: int = tool_input.get("max_results", 10)
    query: str = tool_input.get("query", "")

    try:
        service = _get_service()
        result = service.users().messages().list(
            userId="me",
            maxResults=max_results,
            q=query,
        ).execute()
    except GmailNotConfiguredError:
        raise
    except Exception as e:
        raise ToolExecutionError("gmail_list_messages", str(e)) from e

    messages_meta = result.get("messages", [])
    if not messages_meta:
        return {"messages": [], "message": "Nenhum e-mail encontrado."}

    messages = []
    for meta in messages_meta:
        try:
            msg = service.users().messages().get(
                userId="me", id=meta["id"], format="metadata",
                metadataHeaders=["From", "Subject", "Date"]
            ).execute()

            headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
            messages.append({
                "id": meta["id"],
                "from": headers.get("From", ""),
                "subject": headers.get("Subject", ""),
                "date": headers.get("Date", ""),
                "snippet": msg.get("snippet", ""),
            })
        except Exception as e:
            logger.warning("Failed to fetch message %s: %s", meta["id"], e)

    return {"messages": messages, "total": len(messages)}


async def get_message(tool_input: dict[str, Any], context: Any) -> dict[str, Any]:
    message_id: str = tool_input["message_id"]

    try:
        service = _get_service()
        msg = service.users().messages().get(
            userId="me", id=message_id, format="full"
        ).execute()
    except GmailNotConfiguredError:
        raise
    except Exception as e:
        raise ToolExecutionError("gmail_get_message", str(e)) from e

    payload = msg.get("payload", {})
    headers = {h["name"]: h["value"] for h in payload.get("headers", [])}
    body = _extract_body(payload)

    return {
        "id": message_id,
        "from": headers.get("From", ""),
        "to": headers.get("To", ""),
        "subject": headers.get("Subject", ""),
        "date": headers.get("Date", ""),
        "body": body[:4000],  # Truncate for LLM context
    }
