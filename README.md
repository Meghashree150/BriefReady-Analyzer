# BriefReady

Full-stack project requirements workspace for freelancers and small teams.
Paste a client request, review source-linked requirements, clarify unknowns,
track deliverables and export the saved brief.

## Run locally

Use Python 3.11 or 3.12. On Windows, double-click start.bat, or run:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m flask --app app:create_app db upgrade
    .\.venv\Scripts\python.exe serve.py

Open http://127.0.0.1:5000. Local development defaults to SQLite. To use
PostgreSQL, copy .env.example to .env and set DATABASE_URL to your connection
URL. Never commit .env or database files.

## Features

- Registration, login, logout, hashed passwords and profile settings
- Private user-owned projects, history, editing and confirmed deletion
- Python rule-based analysis of explicit requests, vague words and missing decisions
- Optional Google Gemini, OpenAI and Groq analysis with server-side API keys
- Copy a prompt to Gemini, ChatGPT or Groq and import the JSON response for verification
- Analysis progress, readiness scoring, project import/export and repeat analysis
- Import request text or Markdown, edit and save a request draft, then reanalyse it
- Expiring client review links, proposed edits and owner approval
- Privacy details and consent before sending a request to an external provider
- Exact source phrases, editable clarification questions and answers
- Editable deliverables checklist, clipboard copy and PDF export
- Responsive Bootstrap 5 interface with custom CSS media queries
- SQLAlchemy models, Flask-Migrate migrations and PostgreSQL support
- CSRF validation, secure cookie settings in production and ownership checks

Local analysis uses patterns and can miss context. Review all results before
sharing. External AI results are checked for exact source quotes and editable
before saving. Use the referral panel to copy a prompt into a tool manually.

## Optional AI connections

Set the following environment variables in your hosting dashboard or local
.env file. Each provider is available when both its key and model are set.
Choose model IDs supported by your provider account.

    GEMINI_API_KEY=
    GEMINI_MODEL=
    OPENAI_API_KEY=
    OPENAI_MODEL=
    GROQ_API_KEY=
    GROQ_MODEL=

Keys stay on the server. Provider usage may incur charges. Users must consent
before an API request is sent. Manual referrals share data only when the user
pastes it into the external tool.

## Test

    .\.venv\Scripts\python.exe -m pytest -q

Tests use temporary SQLite databases. Run the migration against PostgreSQL
and smoke-test the deployed site before submission.

## Deploy on Render

1. Push this folder's contents to a Git repository. Keep .env, instance/ and
   .venv/ out of version control.
2. Create a Blueprint in Render from that repository using render.yaml.
3. Review the selected plans and current limits before applying. The included
   configuration selects free plans for a demonstration. Free database
   availability and retention can change.
4. Render generates FLASK_SECRET_KEY and provides DATABASE_URL from Postgres.
   The start command applies migrations and starts Gunicorn.
5. Open the HTTPS URL, register a test account and verify the workflow. Test
   persistence after restarting.
6. Add verified website and repository URLs and screenshots to the Round 2 report.

For an existing PostgreSQL instance, configure DATABASE_URL, FLASK_SECRET_KEY,
APP_ENV=production and COOKIE_SECURE=1 on the web service. Bind Gunicorn to
0.0.0.0:$PORT. Keep secrets in the hosting dashboard.

## Structure

- app.py and config.py: application factory and configuration
- models/: relational models
- routes/: authentication, dashboard and project blueprints
- services/: analysis, persistence and PDF export
- templates/: server-rendered pages
- static/css/: Bootstrap and responsive styles
- static/js/: interactions
- migrations/: database schema migrations
- tests/: automated workflow tests

