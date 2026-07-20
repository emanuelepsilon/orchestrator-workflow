# Agent Reliability Platform

A terminal manager and worker system for planning larger projects with language models. It combines bounded multi-agent orchestration with structured traces, controlled failure tests and repeatable provider benchmarks.

The manager selects specialist domains from a project goal. Each worker receives a separate model call and writes a report. The manager then combines those reports into one implementation plan.

## Reliability Layer

Each run records:

- Manager decisions and worker assignments
- Model latency and estimated token use
- Tool decisions and blocked retrieval evidence
- Fallbacks, errors and recovery paths
- Run artifacts and final status

Traces use JSON Lines so they can be inspected, replayed or loaded into another analysis system. Cost estimates are included only when model rates are configured in the environment.

## Providers

- Gemini
- Ollama
- OpenAI compatible APIs
- Template mode for offline tests

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

Set one provider and its key in `.env`. Template mode needs no key or network connection.

## Run An Orchestration

```powershell
python orchestrator.py --provider template --goal "Plan a document intelligence service with an API and SQL analytics" --max-workers 5
```

Use a local model through Ollama:

```powershell
python orchestrator.py --provider ollama --model qwen2.5:7b --goal "Plan a local research assistant" --max-workers 5
```

Choose workers directly:

```powershell
python orchestrator.py --goal "Plan a research assistant" --domains ai-ml,data-sql,backend,testing
```

Each run is visible in the terminal and written under `.codex/runs/`. The folder contains worker reports, the integration plan, a structured trace and a summary.

## Benchmark Reliability

Run the included normal and failure scenarios:

```powershell
python reliability.py benchmark --providers template
```

Compare configured providers on identical scenarios:

```powershell
python reliability.py benchmark --providers gemini,ollama
```

The benchmark writes:

- `reports/reliability_report.md`
- `reports/reliability_report.json`
- `reports/reliability_dashboard.html`

The scenarios test worker bounds, domain selection, artifact creation and trace completeness. They also inject an unavailable tool, weak retrieval evidence and an invalid model response.

## Replay A Trace

```powershell
python reliability.py replay .codex/runs/<run-id>/trace.jsonl
```

Replay shows the exact order of manager, worker, model and tool events with failures and timing.

## Worker Domains

```text
research       ai-ml          data-sql       backend
frontend       engineering    devops         testing
documentation  product
```

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Document Index

The optional tool in `tools/doc_index` builds a local Chroma index.

```powershell
python -m pip install -r tools/doc_index/requirements.txt
python tools/doc_index/index.py
python tools/doc_index/query.py "How are workers assigned?"
```
