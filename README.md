# JobFit AI

Compares a CV with a job advert, marks the CV for content, formatting and spelling, estimates the chance of being shortlisted and finds matching jobs. Built with FastAPI, the Model Context Protocol (MCP) and scikit-learn.

**Live website:** https://jobfit-ai-bgb9.onrender.com

```
Website ──> FastAPI REST API ──> CV reader, ML model, Remotive and Arbeitnow jobs APIs
   │              ▲
   └─ /api/chat   │ HTTP
        │         │
     AI agent ──> MCP client ──stdio──> MCP server (10 tools)
        │
        └──> language model API (optional)
```

## What it does

- Scores a CV against a job, with marks for content, formatting and spelling
- Marks the mistakes in the CV text and estimates the chance of being shortlisted
- Rewrites weak CV lines, drafts a cover letter and lists interview questions
- Finds live jobs ranked against the CV, and keeps a list of applications in the browser

AI text is checked before it is shown: a rewritten line with a number or a tool that the original line did not have is rejected, and a letter comes with warnings about claims the CV does not support.

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Mac or Linux
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000. API docs are at `/docs`. If you use another port, set the `PORT` environment variable to the same number so the MCP server can find the API. Avoid `--reload` on Windows: it can stop the agent from starting the MCP server.

## Turn on the language model

The app works without a key, using a small rule-based planner that calls the same MCP tools. For free-form chat, copy `.env.example` to `.env` and add a key from https://console.groq.com/keys. Any OpenAI-compatible provider that supports tool calling works: change `LLM_BASE_URL` and `LLM_MODEL`.

Never commit `.env`.

## Use the MCP server from Claude Desktop

Start the backend, then add this to the Claude Desktop config with your own paths:

```json
{
  "mcpServers": {
    "jobfit-ai": {
      "command": "C:\\path\\to\\jobfit-ai\\.venv\\Scripts\\python.exe",
      "args": ["-m", "app.mcp_server"],
      "env": { "PYTHONPATH": "C:\\path\\to\\jobfit-ai", "API_BASE_URL": "http://127.0.0.1:8000" }
    }
  }
}
```

## Deploy on Render

1. Push this folder to GitHub.
2. In Render choose **New > Blueprint** and pick the repository. `render.yaml` holds the settings.
3. Enter `LLM_API_KEY` when asked, or leave it empty.

Use one worker only, because CVs are kept in memory.

## Test

```bash
pip install -r requirements-dev.txt
python -m pytest
```

More detail: [docs/PROJECT_DESCRIPTION.md](docs/PROJECT_DESCRIPTION.md)
