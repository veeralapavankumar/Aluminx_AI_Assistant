# Alumnx AI Labs Assistant

A WhatsApp-style web assistant that answers questions from a knowledge base, recommends jobs from a resume, and tracks token usage, cost and feedback.

## Features

- Knowledge base chat that says when it does not know the answer
- Saved conversations per user
- Resume upload (PDF or DOCX, up to 5 MB) with job matching through the Alumnx Jobs MCP server
- Job scoring in Python: skill match 60, experience fit 25, role title 15
- Happy / Neutral / Not happy feedback, with AI sentiment when none is given
- Analytics dashboard at `/dashboard`

## Tech stack

FastAPI, HTML and JavaScript, Google Gemini, ChromaDB, SQLite (local) or PostgreSQL (deployed).

## Project structure

```
app/main.py            API, login, upload, dashboard data
app/agent.py           Routing, knowledge base answers, resume analysis
app/ranking.py         Python job scoring
app/jobs.py            Alumnx Jobs MCP client
app/db.py              Database tables
static/                Chat and dashboard pages
data/knowledge_base.txt
```

## What you need

- Python 3.12 and Git
- Your own Gemini API key
- Your own Alumnx Jobs MCP link: sign in at https://alumnx.com/jobs and click "Connect through MCP"
- The knowledge base text

Never use another person's key or MCP link.

## Run locally

1. Clone and enter the project:

   ```
   git clone YOUR_REPO_URL
   cd YOUR_PROJECT_FOLDER
   ```

2. Create a virtual environment and install:

   ```
   python -m venv venv
   venv\Scripts\activate          # Windows
   source venv/bin/activate       # Mac or Linux
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and fill it in (see below).
4. Paste the knowledge base text into `data/knowledge_base.txt`.
5. Check the jobs connection. It should list two search tools:

   ```
   python -m app.jobs
   ```

6. Start the app from the project's main folder:

   ```
   uvicorn app.main:app --reload
   ```

7. Open http://localhost:8000. A new username creates an account.

## Environment variables

| Name | Value |
|---|---|
| `GEMINI_FDE_TALENT_HUNT_KEY` | Your Gemini API key |
| `GEMINI_BASE_URL` | `https://fde-talent-hunt-geminikeys.onrender.com` for event keys |
| `CHAT_MODEL` | `gemini-3.5-flash-lite` |
| `ALUMNX_MCP_URL` | Your personal MCP link |
| `APP_SECRET` | A long random string |
| `ADMIN_KEY` | Another random string, used to open the dashboard |
| `DATABASE_URL` | `sqlite:///local.db` locally, PostgreSQL when deployed |

Generate a random string with:

```
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

If you have a normal Google Gemini key instead of an event key, set `GEMINI_BASE_URL` to `https://generativelanguage.googleapis.com`.

## Deploy on Render

1. Push the project to GitHub. Check that `.env` is not included.
2. Create a PostgreSQL database (for example on Neon) and copy its connection string.
3. In Render, choose **New > Web Service** and connect your repository.
4. Use these settings if you choose the Python runtime (with the Docker runtime, the `Dockerfile` handles this):
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Variable: `PYTHON_VERSION` = `3.12.10`
5. Add the environment variables from the table.
6. Deploy, then test chat, resume upload, feedback and the dashboard.

## Troubleshooting

| Error | Fix |
|---|---|
| `No module named 'db'` | Keep the dots in imports, such as `from .db import ...` |
| `cannot import name 'ranking'` | Add `app/ranking.py` |
| `Could not parse SQLAlchemy URL` | Paste only the `postgresql://...` address into `DATABASE_URL` |
| `401 Invalid API key` | Copy the whole key again and check `GEMINI_BASE_URL` |
| `429` | Request or budget limit reached; try later |

## Security and limits

- Keep keys and links in environment variables, never in code.
- Only the two job search tools can be called; `post_job` is blocked.
- Resume files are not stored. Emails, phone numbers and links are pattern-redacted, but names and addresses may remain, so test with a made-up resume.
- Embedding token counts are estimates.
- Scanned and `.doc` resumes are not supported.
- Chat memory uses the last 10 messages.
