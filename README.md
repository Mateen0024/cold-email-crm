# Cold Email CRM

A self-hosted cold-email outreach CRM. Bring your own SMTP mailbox, import leads, and let an AI research agent
(LangGraph) read each lead's website and draft a personal first email. **A human approves every email before it
is sent.**

> **Status: early scaffold, work in progress.** Working today: the draft agent (website → facts → draft → review), the
> SMTP sender with its dry-run outbox, suppression check and daily cap, and a small API (`/health`, `/drafts`).
> Everything else below is planned; see the [roadmap](#roadmap).

## Why this one is different
- **Research-first drafts.** A LangGraph agent visits the lead's website, pulls out facts (what they do, recent news,
  who they serve) and writes an email that cites one real detail. Every fact must come with a word-for-word quote
  from the page; a fact whose quote isn't really there is thrown away. If nothing is left, the draft is flagged.
- **Self-review step.** A separate graph node checks each draft for length, spam-trigger words, links and unfilled
  placeholders. A draft that fails goes back for one rewrite, then is flagged for you.
- **Your mailbox, your rules.** It sends through your own SMTP account with a daily cap. Random gaps between sends and
  business-hours windows are planned.
- **Safe by default.** Sending is OFF until you turn it on. Until then every "send" is written to a local outbox
  folder so you can see exactly what would go out.
- **Compliance built in.** An unsubscribe line on every email, a suppression check before every send, and the
  sender's postal address in the footer. You are still responsible for following the law where you send (CAN-SPAM, GDPR).

## Feature plan
| Area | Features |
|---|---|
| Leads | CSV import, dedupe by email/domain, tags, status pipeline (new → researched → drafted → approved → sent → replied / bounced / unsubscribed) |
| AI agent | Website research, fact extraction, personalised draft, self-review, tone presets, model choice |
| Campaigns | Sequences (first email + follow-ups after N days), stop on reply, per-campaign limits |
| Sending | SMTP (STARTTLS / SSL), daily cap, jittered schedule, send window, dry-run outbox |
| Inbox | IMAP reply and bounce detection, auto-stop the sequence |
| Dashboard | Pipeline board, approval queue (edit / approve / reject a draft), stats |
| Compliance | Unsubscribe link, suppression list, address footer, no open-tracking by default |

## Stack
| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12+ | LangGraph is Python-first |
| AI agent | **LangGraph** + LangChain chat models | Explicit, testable graph of steps with state; model-agnostic |
| Models | Any LangChain chat model: **Ollama** for a free, local one, or a paid hosted API | Pick per your budget |
| API | FastAPI | Typed, async, auto docs |
| Database | SQLite (one file) via SQLModel; Postgres later | Zero set-up for one user |
| Web pages | httpx + a small HTML-to-text cleaner | Polite fetch, robots.txt respected |
| Email | smtplib (send), imaplib (replies, planned) | Standard, no paid service |
| Frontend | Phase 2: Next.js + Tailwind + shadcn/ui | Clean portfolio UI |
| Tooling | pytest, ruff | Fast, standard |

## Architecture
The target design. The scaffold covers the agent and the sender; the database, queue, scheduler, IMAP and dashboard come next.
```mermaid
flowchart LR
  CSV[CSV import] --> DB[(SQLite)]
  UI[Dashboard] <--> API[FastAPI]
  API <--> DB
  API --> G
  subgraph G[LangGraph draft agent]
    F[fetch_site] --> X[extract_facts] --> W[write_draft] --> R[review_draft]
    R -- fails, 1 retry --> W
  end
  G --> Q[Approval queue]
  Q -- approved --> S[Scheduler: caps, window, jitter]
  S --> M{SEND_ENABLED?}
  M -- no --> O[outbox/*.eml]
  M -- yes --> SMTP[Your SMTP]
  IMAP[Your IMAP] --> API
```

## Folder layout
```
src/coldcrm/
  config.py        settings from environment / .env
  mailer.py        SMTP sender with the dry-run outbox and suppression check
  web.py           polite website fetch + HTML to clean text
  agent/graph.py   LangGraph: fetch -> extract -> draft -> review
  api.py           FastAPI app (stub)
tests/             unit tests (run without network or real email)
```

## Roadmap
1. **Scaffold** (this): config, safe mailer, website reader, agent graph, API stub, tests.
2. Database models, CSV import, lead pipeline API.
3. Agent on real leads with a local or hosted model; approval queue.
4. Scheduler with caps and windows; IMAP reply and bounce detection.
5. Next.js dashboard.
6. Docker compose, demo data, screenshots.

## Run
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,ollama]"   # ollama = free, local model
cp .env.example .env             # keep SEND_ENABLED=false while you try it
pytest
uvicorn coldcrm.api:app --env-file .env
```
Then open http://127.0.0.1:8000/docs. Drafting needs a model: a local [Ollama](https://ollama.com) one, or a hosted one with an API key (see `.env.example`).

The API has no login yet and fetches whatever website address it is given, so keep it on your own machine.

## Licence
MIT, see [LICENSE](LICENSE).
