# ORCHESTRATOR-WORKFLOW

Terminal-first manager/worker orchestration for planning bigger interdisciplinary AI-assisted projects.

## Contents

- `.codex/orchestrator` - orchestration state, planning notes, registry, roadmap, and coordination files.
- `.codex/agents` - agent template and role-oriented workspace structure.
- `orchestrator.py` - terminal manager that plans a project, selects domain workers, calls a model for each worker, and prints manager/worker activity live.
- `llm_client.py` - provider layer for Gemini, Ollama, OpenAI-compatible APIs, and dependency-free template mode.
- `tools/doc_index` - local document indexing and query utilities using Chroma and sentence-transformer embeddings.

## Terminal Orchestrator

Run a no-key dry run:

```powershell
python orchestrator.py --provider template --goal "Build an AI internship tracker with job scraping, resume matching, SQL analytics, and a web dashboard" --max-workers 6
```

Run with Gemini:

```powershell
copy .env.example .env
```

Edit `.env` and set:

```text
ORCHESTRATOR_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash
```

Then run:

```powershell
python orchestrator.py --goal "Build an AI internship tracker with job scraping, resume matching, SQL analytics, and a web dashboard" --max-workers 6
```

Run with a local Ollama model:

```powershell
python orchestrator.py --provider ollama --model qwen2.5:7b --goal "Build a local LLM research assistant" --max-workers 5
```

Force specific worker domains when you already know the project shape:

```powershell
python orchestrator.py --goal "Build a local LLM research assistant" --max-workers 5 --domains ai-ml,data-sql,backend,frontend,testing
```

The manager prints each step in the terminal, calls the selected model for each worker, creates a run folder under `.codex/runs/`, creates worker folders under `.codex/agents/`, and updates:

- `.codex/orchestrator/dispatch_queue.json`
- `.codex/orchestrator/agent_registry.json`
- `.codex/orchestrator/state.md`

Supported worker domains:

- `research`
- `ai-ml`
- `data-sql`
- `backend`
- `frontend`
- `engineering`
- `devops`
- `testing`
- `documentation`
- `product`

Useful options:

```powershell
python orchestrator.py --list-domains
python orchestrator.py --provider auto --max-workers 8
python orchestrator.py --provider gemini --model gemini-3.5-flash --temperature 0.2
python orchestrator.py --provider template --fail-fast
```

`template` mode is useful for testing the orchestration flow without a model. Real worker reasoning requires `gemini`, `ollama`, or `openai`.

## Verification

Run the test suite:

```powershell
python -m unittest discover -s tests
```

## Doc Index Tool

Install dependencies:

```powershell
python -m pip install -r tools/doc_index/requirements.txt
```

Build the index:

```powershell
python tools/doc_index/index.py
```

Query the index:

```powershell
python tools/doc_index/query.py "how does the orchestrator assign work?"
```

## Purpose

This repo is a practical playground for understanding orchestration: how tasks, tools, memory, planning, and review loops can be structured so multiple agents or workflows can cooperate without losing context.
