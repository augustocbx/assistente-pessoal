# Assistente Pessoal via Telegram

Assistente pessoal inteligente acessível pelo Telegram, com orquestração via Claude (Anthropic), rodando 100% em Docker — independente da sua máquina local.

## Arquitetura

```
Telegram → Bot (aiogram) → AuthMiddleware → ChatService → Claude (tool_use loop)
                                                                  ↓
                                              ┌───────────────────┼────────────────────┐
                                           web_search        reminders           gmail (read)
                                           (DuckDuckGo)    (APScheduler         (OAuth2)
                                                            + PostgreSQL)
```

**Camadas:**
- `transport/` — Telegram bot, middleware de autenticação, handlers
- `application/` — Orquestração do loop LLM
- `domain/` — Entidades puras (Conversation, Message, Reminder)
- `infrastructure/` — Banco, scheduler, integrações externas, tools

---

## Pré-requisitos

- Docker e Docker Compose
- Token do Telegram Bot (via [@BotFather](https://t.me/BotFather))
- Chave da API Anthropic ([console.anthropic.com](https://console.anthropic.com))
- (Opcional) Credenciais do Google Cloud para Gmail

---

## Configuração Inicial

### 1. Clone e configure o ambiente

```bash
git clone https://github.com/augustocbx/assistente-pessoal.git
cd assistente-pessoal
cp .env.example .env
```

### 2. Edite o `.env`

```env
TELEGRAM_BOT_TOKEN=seu_token_aqui
ALLOWED_USER_IDS=seu_telegram_user_id

ANTHROPIC_API_KEY=sua_chave_anthropic

# Para descobrir seu Telegram user ID, mande /start para @userinfobot
```

> **Segurança:** Nunca compartilhe o `.env`. Ele está no `.gitignore`.

### 3. Suba com Docker

```bash
docker compose up -d
```

O bot inicia em modo **polling** por padrão — funciona sem domínio ou HTTPS.

---

## Modo Webhook (Produção)

Necessário para rodar em servidor com domínio próprio:

```env
MODE=webhook
WEBHOOK_URL=https://seudominio.com
WEBHOOK_SECRET=string_aleatoria_segura
```

Configure o nginx usando `nginx/nginx.conf` como referência, substituindo `yourdomain.com`.

```bash
docker compose up -d
```

---

## Gmail (Leitura)

### 1. Configure um projeto no Google Cloud

1. Acesse [console.cloud.google.com](https://console.cloud.google.com)
2. Crie um projeto novo
3. Ative a **Gmail API**
4. Em "Credenciais" → "Criar credenciais" → "ID do cliente OAuth 2.0" → Tipo: **Aplicativo de computador**
5. Baixe o JSON e salve como `credentials/credentials.json`

### 2. Autorize o acesso (primeira vez)

```bash
docker compose run --rm bot python -c "
from app.infrastructure.tools.gmail_tool import _get_service
_get_service()
"
```

Isso abrirá um link de autorização. Após autorizar, o token é salvo em `credentials/token.json`.

> O token é renovado automaticamente. Nunca commite esses arquivos.

---

## Exemplos de uso

Envie mensagens em linguagem natural:

```
"Pesquise notícias sobre Open Finance no Brasil"
"Me lembre amanhã às 9h de pagar o boleto"
"Crie um lembrete toda segunda às 8h para revisar tarefas"
"Liste meus e-mails não lidos de hoje"
"Resuma meus últimos 5 e-mails"
"Busque no Gmail mensagens do David sobre DNS"
"Quais são meus lembretes ativos?"
"O que você consegue fazer?"
```

**Comandos diretos:**
- `/start` — Boas-vindas
- `/ajuda` — Lista de capacidades
- `/lembretes` — Lista lembretes ativos

---

## Rodando localmente (sem Docker)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Precisa de PostgreSQL rodando localmente
# Ajuste DATABASE_URL no .env para localhost

python -m app.main
```

---

## Rodando testes

```bash
pip install pytest pytest-asyncio aiosqlite
pytest
```

Os testes usam SQLite em memória — não precisam de PostgreSQL rodando.

---

## Como adicionar uma nova tool

### 1. Crie o arquivo da tool

```python
# app/infrastructure/tools/minha_tool.py

from typing import Any
from app.shared.exceptions import ToolExecutionError

async def run(tool_input: dict[str, Any], context: Any) -> dict[str, Any]:
    # tool_input: parâmetros definidos no JSON schema
    # context: ToolContext com chat_id, user_id, session
    try:
        resultado = ...  # sua lógica aqui
        return {"resultado": resultado}
    except Exception as e:
        raise ToolExecutionError("minha_tool", str(e)) from e
```

### 2. Registre o schema em `tool_registry.py`

```python
# app/infrastructure/llm/tool_registry.py → TOOL_DEFINITIONS

{
    "name": "minha_tool",
    "description": "Descrição clara do que a tool faz. Claude usa isso para decidir quando chamá-la.",
    "input_schema": {
        "type": "object",
        "properties": {
            "parametro": {"type": "string", "description": "Descrição do parâmetro"}
        },
        "required": ["parametro"]
    }
}
```

### 3. Adicione o handler no dispatcher

```python
# app/infrastructure/llm/tool_registry.py → dispatch()

from app.infrastructure.tools import minha_tool

handlers: dict[str, Any] = {
    ...
    "minha_tool": minha_tool.run,
}
```

Pronto. Claude automaticamente usará a tool quando julgar necessário.

---

## Estrutura do projeto

```
assistente-pessoal/
├── app/
│   ├── config.py                      # Configurações via env vars
│   ├── main.py                        # Entrypoint (polling ou webhook)
│   ├── transport/
│   │   ├── middleware/auth.py          # Bloqueia usuários não autorizados
│   │   └── handlers/message.py        # Handlers do Telegram
│   ├── application/
│   │   └── chat_service.py            # Loop de orquestração LLM
│   ├── domain/
│   │   ├── conversation.py            # Entidades de conversa
│   │   └── reminder.py                # Entidade de lembrete
│   ├── infrastructure/
│   │   ├── db/                        # SQLAlchemy, modelos, sessões
│   │   ├── repositories/              # Acesso ao banco de dados
│   │   ├── llm/
│   │   │   ├── claude.py              # Cliente Anthropic com retry
│   │   │   └── tool_registry.py       # Definições e dispatcher de tools
│   │   ├── tools/
│   │   │   ├── web_search.py          # DuckDuckGo
│   │   │   ├── reminder_tool.py       # Lembretes
│   │   │   └── gmail_tool.py          # Gmail (leitura)
│   │   └── scheduler/
│   │       └── apscheduler.py         # Scheduler persistente
│   └── shared/
│       └── exceptions.py              # Exceções do domínio
├── alembic/                           # Migrations do banco
├── tests/                             # Testes automatizados
├── credentials/                       # OAuth tokens (nunca commitar)
├── nginx/nginx.conf                   # Config nginx para produção
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Segurança

- **Autenticação por user ID:** toda mensagem passa pelo `AuthMiddleware` antes de qualquer handler
- **Sem acesso ao SO:** o container roda como usuário não-root sem permissões privilegiadas
- **Credenciais por env vars:** nenhuma chave hardcoded
- **Gmail somente leitura:** escopo `gmail.readonly` — nenhuma escrita possível sem mudança explícita
- **Confirmação para ações sensíveis:** o modelo instrui o LLM a pedir confirmação antes de ações irreversíveis
- **Timeout e retry:** chamadas LLM usam `tenacity` com backoff exponencial

---

## Limitações e próximos passos

**Limitações atuais:**
- Gmail: apenas leitura (sem envio no MVP)
- Sem suporte a múltiplos usuários com contextos separados (funciona, mas sem isolamento explícito)
- Sem interface web de gerenciamento

**Próximos passos sugeridos:**
- [ ] Envio de e-mail com confirmação explícita via Telegram
- [ ] Integração com Google Calendar
- [ ] Tool de browser automation (Playwright) para scraping
- [ ] Painel web simples para gerenciar lembretes e histórico
- [ ] Rate limiting por usuário
- [ ] Suporte a mídia (imagens, documentos)
- [ ] Multi-usuário com contextos e permissões separadas
