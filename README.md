# Multi-Channel AI Customer Support Agent

![Multi-Channel AI Customer Support Agent dashboard](thumbnail.png)

A customer-support agent that handles enquiries across web, Telegram, and WhatsApp. It uses OpenAI for structured support decisions, retrieves verified business information from ChromaDB, stores conversation history in PostgreSQL, and escalates requests that require human action.

The included admin dashboard lets a support operator review escalations, inspect customer and AI conversation history, resolve tickets, and return conversations to automatic AI handling.

## Features

- One support workflow for web, Telegram, and WhatsApp messages
- Retrieval-augmented responses based on verified business information
- Structured AI decisions: answer the customer or escalate to a human
- Persistent customers, conversations, messages, and support tickets
- Conversation context from the ten most recent messages
- Human-support mode that pauses automatic replies after an escalation
- Admin escalation queue with open and resolved filters
- Read-only conversation viewer with independently scrollable threads
- Resolve-and-resume action for returning conversations to the AI
- Responsive admin interface built with plain HTML, CSS, and JavaScript

## How it works

```text
Web / Telegram / WhatsApp
            │
            ▼
      Chat service
            │
      ┌─────┴─────┐
      │           │
 Verified RAG   Conversation
  knowledge       history
      │           │
      └─────┬─────┘
            ▼
       AI decision
      ┌─────┴─────┐
      │           │
    Answer     Escalate
      │           │
 AI response   Human mode
                  │
                  ▼
            Admin dashboard
                  │
          Resolve and resume AI
```

Requests such as general questions about services, pricing, opening hours, or policies can be answered from the indexed business knowledge. Requests involving refunds, billing investigations, complaints, or explicit human assistance are escalated.

## Technology

- Python 3.10+
- FastAPI
- PostgreSQL, SQLAlchemy, and Alembic
- OpenAI and LangChain
- ChromaDB
- Python Telegram Bot
- Playwright for WhatsApp Web
- Plain HTML, CSS, and JavaScript for the admin dashboard

## Project structure

```text
.
├── admin-dashboard/          # Admin UI and its same-origin proxy server
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── serve.py
├── alembic/                  # Database migrations
├── app/
│   ├── agent.py              # AI prompt and structured decision
│   ├── chat_service.py       # Shared message-processing workflow
│   ├── database.py           # SQLAlchemy engine and sessions
│   ├── main.py               # FastAPI endpoints
│   ├── models.py             # Database models
│   ├── rag.py                # Chroma retrieval
│   ├── schemas.py            # Request and response schemas
│   ├── telegram_bot.py       # Telegram channel
│   └── whatsapp_playwright.py# WhatsApp Web channel
├── data/business.txt         # Verified support knowledge
├── scripts/index_knowledge.py
└── thumbnail.png
```

## Prerequisites

- Python 3.10 or newer
- PostgreSQL
- An OpenAI API key
- A Telegram bot token if using Telegram
- Chromium installed through Playwright if using WhatsApp

## Installation

Create and activate a virtual environment:

```bash
python3 -m venv env
source env/bin/activate
```

Install the project dependencies:

```bash
python -m pip install \
  fastapi uvicorn python-dotenv pydantic \
  sqlalchemy "psycopg[binary]" alembic \
  langchain-openai langchain-core langchain-chroma \
  langchain-text-splitters \
  python-telegram-bot requests playwright
```

For WhatsApp support, also install the Playwright browser:

```bash
python -m playwright install chromium
```

## Database setup

Install and start PostgreSQL on Ubuntu or Debian:

```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo systemctl enable --now postgresql
```

Create a database and user. Replace the example password before using this outside local development:

```bash
sudo -u postgres psql
```

```sql
CREATE USER techagent WITH PASSWORD 'change_this_password';
CREATE DATABASE techsolutions OWNER techagent;
\q
```

## Environment variables

Create a `.env` file in the project root:

```dotenv
DATABASE_URL=postgresql+psycopg://techagent:change_this_password@localhost:5432/techsolutions

OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4.1-mini

CHROMA_DB_PATH=./chroma_db
CHROMA_COLLECTION=techsolutions_knowledge

# Optional channels
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
WHATSAPP_TEST_SENDER_ID=whatsapp_test_customer_1
```

The `.env` file is ignored by Git. Never commit real API keys, database credentials, or channel tokens.

## Initialize the application

Apply the database migrations:

```bash
alembic upgrade head
```

Index the verified business knowledge from `data/business.txt`:

```bash
python scripts/index_knowledge.py
```

Re-run the indexing command whenever the business knowledge changes. The script replaces the existing documents in the configured Chroma collection.

## Run the API

Start FastAPI on port `8000`:

```bash
uvicorn app.main:app --reload --port 8000
```

Useful development URLs:

- API root: <http://127.0.0.1:8000>
- Interactive API documentation: <http://127.0.0.1:8000/docs>
- OpenAPI schema: <http://127.0.0.1:8000/openapi.json>

## API

### Send a message

`POST /chat`

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "platform": "web",
    "sender_id": "customer-123",
    "message": "How much does a basic website cost?"
  }'
```

Supported platform values are `web`, `whatsapp`, and `telegram`.

Example response:

```json
{
  "customer_id": 1,
  "conversation_id": 1,
  "message_id": 2,
  "reply": "Basic website development starts at £500."
}
```

When a conversation is in human mode, new messages are stored but `reply` is `null`.

### List support tickets

`GET /tickets`

```bash
curl http://127.0.0.1:8000/tickets
```

### Resolve tickets and resume AI replies

`POST /conversation/{conversation_id}/resume`

```bash
curl -X POST http://127.0.0.1:8000/conversation/1/resume
```

This resolves all open tickets for the conversation and changes its mode back to `auto`.

## Admin dashboard

The dashboard server serves the static interface and proxies API requests to FastAPI. This keeps browser requests on one origin and avoids requiring changes to the API's CORS configuration.

With FastAPI running on port `8000`, start the dashboard in another terminal from the project root:

```bash
source env/bin/activate
python3 admin-dashboard/serve.py --port 3001
```

Open <http://127.0.0.1:3001>.

If the API runs at another address:

```bash
python3 admin-dashboard/serve.py \
  --port 3001 \
  --api-url http://127.0.0.1:8080
```

The dashboard provides the following internal routes:

- `/admin/tickets` — enriches ticket data with its customer channel
- `/admin/conversations` — returns a read-only conversation history

These routes use the same project models and database configuration. Run the dashboard server from the activated project environment.

## Telegram

Set `TELEGRAM_BOT_TOKEN`, then run:

```bash
python -m app.telegram_bot
```

The bot sends text messages through the same chat service used by the web API. When a request is escalated, the conversation enters human mode and the bot stops sending automatic replies for that conversation.

## WhatsApp Web

Set `WHATSAPP_TEST_SENDER_ID`, then run:

```bash
python -m app.whatsapp_playwright
```

On the first run:

1. Sign in to WhatsApp Web using the displayed Chromium window.
2. Open the customer conversation that should be monitored.
3. Return to the terminal and press Enter.

The browser login is stored under `.whatsapp_session/`, which is ignored by Git because it can contain private session data.

The current WhatsApp integration is intended for controlled testing with an opened conversation. For production use, prefer the official WhatsApp Business Platform and implement authentication, webhook verification, rate limiting, and delivery monitoring.

## Business knowledge

Verified company information lives in [`data/business.txt`](data/business.txt). Keep factual information such as services, prices, opening hours, and policies in this file, then rebuild the Chroma index:

```bash
python scripts/index_knowledge.py
```

The agent treats retrieved content as reference information and escalates requests that cannot be answered reliably from that knowledge.

## Data model

- `Customer` — identifies a sender by platform and sender ID
- `Conversation` — stores the customer and current `auto` or `human` mode
- `Message` — stores inbound and outbound conversation messages
- `SupportTicket` — stores the escalated question, reason, status, and resolution time

## Development notes

- The most recent conversation for a customer is reused.
- The ten most recent messages are supplied to the AI as context.
- Escalations create an open support ticket and switch the conversation to human mode.
- Resolving a conversation closes all of its open tickets and restores automatic replies.
- The local Chroma database, virtual environment, `.env`, and browser sessions are ignored by Git.

## Troubleshooting

### Dashboard says it cannot load data

Confirm FastAPI is running on port `8000`, then start the included dashboard server rather than opening `index.html` directly:

```bash
python3 admin-dashboard/serve.py --port 3001
```

### Address already in use

Select another dashboard port:

```bash
python3 admin-dashboard/serve.py --port 3002
```

The dashboard port is independent of the API port.

### Conversations endpoint returns 404

An older dashboard process may still be running. Stop it and restart `admin-dashboard/serve.py` from the current source.

### Database connection fails

Check that PostgreSQL is running and that `DATABASE_URL` contains the correct username, password, host, port, and database name.

### AI or knowledge retrieval fails

Confirm that `OPENAI_API_KEY` is valid and run `python scripts/index_knowledge.py` to build the local knowledge index.

## Security

- Do not commit `.env`, WhatsApp sessions, local databases, or Chroma data.
- Protect the admin dashboard with authentication before exposing it publicly.
- Use a restricted database account and rotate leaked credentials immediately.
- Add request authentication, authorization, rate limiting, and audit logging before production deployment.
- Treat the Playwright WhatsApp integration as a local development integration.

