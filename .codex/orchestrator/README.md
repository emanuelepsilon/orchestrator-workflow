# Orchestrator System

This folder stores the manager-level state for the supervisor-worker pattern.

The orchestrator is responsible for:

- Maintaining the product roadmap.
- Assigning narrow work to active agents.
- Auditing worker reports against the codebase.
- Detecting ownership conflicts and dependency order.
- Integrating accepted changes.
- Running final verification.
- Updating project documentation and memories.
- Committing coherent checkpoints on `auto`.

## Operating Loop

1. Observe: read `.codex/memories.md`, `state.md`, `roadmap.md`, and active worker reports.
2. Orient: identify completed work, blockers, conflicts, stale tasks, and changed dependencies.
3. Decide: update `roadmap.md` and choose the next bounded task.
4. Act: assign work to at most two active agents or implement directly.
5. Audit: review worker outputs and touched files.
6. Integrate: apply accepted changes, update docs/tests, run checks.
7. Commit: create a coherent commit on `auto`.

## Ephemeral Worker Lifecycle

1. Spawn the worker with only its role brief, memory files, roadmap state, and assigned source/docs files.
2. Worker executes or analyzes within its ownership boundary.
3. Worker reports results, touched files, commands, tests, risks, and questions.
4. Manager audits the report against the codebase.
5. Manager integrates accepted work and updates roadmap/state/memories.
6. Manager closes the worker unless an immediate follow-up is required.

Workers do not delegate, schedule, or spawn other agents. This keeps the workflow deterministic and auditable.

## Context Rules

- Read worker summaries before reading full source files.
- Read full source files only when integrating, verifying, or resolving conflict.
- Prefer physical state files over long prompt memory.
- Keep active agents few and specialized.

## Memory Layers

- File logs are the current source of truth for this repo.
- Vector search is deferred until file logs become too large for efficient keyword lookup.
- A graph store is deferred until cross-module dependency relationships become too complex for the roadmap and architecture docs.

## Failure Controls

- Treat worker output as untrusted until verified.
- Use tests, build checks, schema checks, or focused source inspection to validate code claims.
- Track blockers in `questions.md` and `roadmap.json`.
- Avoid parallel writes to overlapping files.
- Do not run test binaries with shared temp filenames concurrently until the persistence tests use unique temp roots.
