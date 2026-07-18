# Orchestrator Workflow

Experimental workflow structure for coordinating AI-assisted work across agents, shared context, planning files, and local tools.

## Contents

- `.codex/orchestrator` - orchestration state, planning notes, registry, roadmap, and coordination files.
- `.codex/agents` - agent template and role-oriented workspace structure.
- `orchestrator.py` - terminal manager that plans a project, selects domain workers, spawns bounded worker folders, and prints manager/worker activity live.
- `tools/doc_index` - local document indexing and query utilities using Chroma and sentence-transformer embeddings.

## Terminal Orchestrator

Run an interdisciplinary planning pass:

```powershell
python orchestrator.py --goal "Build an AI internship tracker with job scraping, resume matching, SQL analytics, and a web dashboard" --max-workers 6
```

Force specific worker domains:

```powershell
python orchestrator.py --goal "Build a local LLM research assistant" --max-workers 5 --domains ai-ml,data-sql,backend,frontend,testing
```

The manager prints each step in the terminal, creates a run folder under `.codex/runs/`, creates worker folders under `.codex/agents/`, and updates:

- `.codex/orchestrator/dispatch_queue.json`
- `.codex/orchestrator/agent_registry.json`
- `.codex/orchestrator/state.md`

This first version creates visible planning workers and structured handoff reports. It is intentionally dependency-free; an LLM execution backend can be added later.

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
