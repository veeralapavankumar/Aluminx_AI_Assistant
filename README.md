# Alumnx AI Labs Assistant

1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env`; set `GEMINI_FDE_TALENT_HUNT_KEY` and `APP_SECRET`.
3. Paste the Knowledge Base text into `data/knowledge_base.txt`.
4. `uvicorn app.main:app --reload`, then open http://localhost:8000

Features: knowledge chat, resume-to-jobs via MCP, feedback, AI sentiment, dashboard at `/dashboard`, token and cost tracking.

Set `ALUMNX_MCP_URL` and `ADMIN_KEY` in `.env`. Check the MCP connection with `python -m app.jobs`.
Deploy with the Dockerfile and set the variables on the host; use a PostgreSQL `DATABASE_URL`.

Limits: embedding tokens are estimated; scanned and `.doc` resumes are not supported; memory is the last 10 messages.
Emails and phone numbers are pattern-redacted before resume text goes to Gemini and the jobs portal. Files are not stored.
