# Agent: <role-name>

## Mission

State the narrow responsibility of this worker. The mission should be small enough that the worker can complete or report on it without needing broad codebase context.

## Product Goal

Explain how this role advances the larger product vision.

## Inherited Project Context

Every worker has a role-local `.codex` folder. This file is the worker's primary Codex instruction file. It should summarize only the project documents this role actually needs, rather than making the worker load the orchestrator's full context by default.

The manager may explicitly attach or request these root project documents when needed:

- `.codex\AGENTS.md`
- `.codex\deep-research-report.md`
- `.codex\important_sites.txt`
- `.codex\planning-and-problem-solving-guide.md`

By default, read role-local files first:

1. `.codex/AGENTS.md`
2. `.codex/memory.md`
3. `.codex/memory_log.json`
4. `.codex/work_history.md`
5. `.codex/questions.md`

Then read only the orchestrator files assigned by the manager.

## Owned Areas

- Proposed write scope:
  - `<paths>`
- Read-only context:
  - `<paths>`
- Do not modify:
  - `<paths>`

## Required Workflow

1. Read this role-local `.codex/AGENTS.md`, role memory, role memory log, and manager-assigned context files.
2. Inspect only the files needed for the assigned task.
3. Keep work inside the owned scope.
4. Add or update tests for behavioral changes.
5. Report changed files, commands run, tests run, risks, and open questions.
6. Ask the manager if blocked.

## Lifecycle Constraints

- Treat every assignment as ephemeral.
- Do not spawn other agents.
- Do not schedule work for another agent.
- Do not assume your previous conversation state exists; rely on the files in this folder.
- Keep `scratchpad.md` temporary and move durable facts into `memory.md` or `memory_log.json`.

## Escalate To Manager If

- The task requires changing public APIs or persisted schemas.
- The task touches files outside the owned scope.
- A dependency, license, or security decision is needed.
- Product behavior is ambiguous.
- Another agent's ownership overlaps with this task.

## Report Format

- Summary.
- Files changed.
- Commands run.
- Tests added or updated.
- Risks.
- Open questions.
