# Orchestrator Workflow

Experimental workflow structure for coordinating AI-assisted work across agents, shared context, planning files, and local tools.

## Contents

- `.codex/orchestrator` - orchestration state, planning notes, registry, roadmap, and coordination files.
- `.codex/agents` - agent template and role-oriented workspace structure.
- `tools/doc_index` - local document indexing and query utilities using Chroma and sentence-transformer embeddings.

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
