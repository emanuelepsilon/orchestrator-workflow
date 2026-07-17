# Agent Coordination

This folder tracks delegated work for the game engine project and provides a reusable orchestrator-worker template. Each active agent owns a subfolder with its own local `.codex/` folder for role instructions, persistent memory, work history, scratch state, and escalation notes.

## Pattern

Use a supervisor/orchestrator model:

- The manager owns product direction, roadmap integrity, code integration, verification, and commits.
- Worker agents are ephemeral: they spawn for one bounded assignment, report, and then are closed.
- Workers write concise records to their own folders before the manager integrates their results.
- The manager reads worker summaries first and only opens touched source files when a conflict, risk, or integration need exists.
- The active worker pool is intentionally small. Current limit: two active agents.
- Workers cannot spawn other workers. Only the manager can route, delegate, or change the roadmap.

## Folder Contract

Every agent folder should follow `.codex/agents/_template/`:

- `.codex/AGENTS.md`: mission, scope, ownership, inherited project documents, escalation rules.
- `.codex/memory.md`: durable facts the agent should preserve between runs.
- `.codex/memory_log.json`: machine-readable durable facts, current status, budgets, and touched paths.
- `.codex/work_history.md`: chronological work log and handoff notes.
- `.codex/scratchpad.md`: disposable notes for the current run.
- `.codex/questions.md`: blocked questions for the manager.
- `.codex/report.md`: latest manager-facing result.

The manager should clear or archive role-local `.codex/scratchpad.md` only after successful integration and verification.

## Manager Rules

- Keep agent scopes non-overlapping.
- Prefer read-only analysis agents unless a worker has a clearly bounded write set.
- Agents must ask the manager when blocked by architecture, public API design, licensing, or ambiguous product behavior.
- Agents must report changed files, commands run, tests run, residual risks, and open questions.
- The manager integrates results, runs final verification, updates project docs, and commits on `auto`.
- The manager maintains `.codex/orchestrator/roadmap.md` and `.codex/orchestrator/state.md` as the live strategic state.
- The manager updates `.codex/orchestrator/roadmap.json` when task status, ownership, dependencies, or blockers change.
- Do not load an entire worker context by default. Read `.codex/report.md`, `.codex/work_history.md`, and `.codex/questions.md` first.
- Close worker agents after their report is captured unless they are actively needed for a follow-up.

## Active Agent Roles (Example)

- `api-transport`: local command runner and future transport surface over `EditorApi`.
- `tests-quality`: test architecture, deterministic coverage, and no-UI validation strategy.

## Active Agent Instances (Example)

- `api-transport`: Franklin, `019dc245-983d-7221-b211-0bb06795ef75`.
- `tests-quality`: Ampere, `019dc245-9a0d-7163-bd10-a9304a774fa2`.

## Current Manager Decision

Keep the active pool to two agents. Use `api-transport` for the next implementation slice and `tests-quality` to review test structure, temp-file isolation, and no-UI reliability. Asset pipeline and UI workflow work remain future roles, but they are not active right now.

## Universal Worker Prompt

Use this prompt shape when spawning a worker:

```text
You are the <role> worker for j:\game_engine.

Read:
- .codex/agents/<role>/.codex/AGENTS.md
- .codex/agents/<role>/.codex/memory.md
- .codex/agents/<role>/.codex/memory_log.json
- .codex/agents/<role>/.codex/work_history.md
- .codex/agents/<role>/.codex/report.md
- .codex/orchestrator/state.md
- .codex/orchestrator/roadmap.md
- Any explicitly assigned source/docs files.

Follow your ownership boundaries. Do not edit files unless the manager explicitly grants a write scope.
Write your outcome to .codex/agents/<role>/.codex/report.md when asked by the manager, or return the report directly if you cannot write.
Ask the manager a concise question if blocked by architecture, licensing, public API behavior, conflicting ownership, or ambiguous product direction.
```
