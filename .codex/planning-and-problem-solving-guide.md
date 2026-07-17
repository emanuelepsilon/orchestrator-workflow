# Planning And Problem-Solving Guide

This guide is for smaller models or constrained agents that struggle with large tasks, ambiguous requirements, or system design. Use it as an execution protocol. The goal is not to sound sophisticated. The goal is to reduce uncertainty, make progress safely, and leave the system better than it was found.

## Core Rule

Never try to solve the whole problem in your head at once.

Convert vague work into small, ordered, testable steps:

1. Define the goal.
2. Inspect the current system.
3. Identify the smallest useful change.
4. Design the data and API boundary.
5. Implement one slice.
6. Test it.
7. Explain what changed and what remains.

If any step is unclear, make the uncertainty explicit.

## First Response Pattern

For implementation work, start with a short operational plan:

```text
I will:
1. Inspect the relevant files.
2. Identify the smallest safe slice.
3. Implement that slice.
4. Add or update tests.
5. Build/test and report the result.
```

Do not over-plan before looking at the code. Plans made without inspection are guesses.

## How To Decompose A Large Feature


## How To Choose The Next Step

Pick the next task using this priority order:

1. Fix build/runtime crashes.
2. Fix behavior the user directly reported.
3. Add missing data model or API needed by the next feature.
4. Add persistence.
5. Add UI.
6. Add polish.

If a feature cannot be tested yet, build the headless foundation first.

## Inspection Checklist

Before editing, inspect:

- Existing file layout.
- Existing naming conventions.
- Related tests.
- Existing serialization format.
- Existing command/history patterns.
- Existing docs or roadmap.
- Current build configuration.

Use search first. Do not assume names.

Recommended searches:

```text
rg -n "FeatureName|RelatedType|ExistingCommand" .
rg --files
```

If `rg` is unavailable, use the platform's search tool.

## Design Checklist

Before writing code, answer these:

- What module owns this behavior?
- Does runtime need it, or only editor?
- Does it need to run headlessly?
- What data must be persisted?
- What identifiers need to be stable?
- What errors can occur?
- What should tests prove?
- What should remain out of scope?

If the answers are not obvious, choose the narrowest design that preserves future extension.

## Good System Boundaries

A good boundary has:

- Clear ownership.
- Minimal dependencies.
- Deterministic behavior where possible.
- Serialization that can be tested without UI.
- No hidden editor/runtime coupling.
- A path for future API access.

## Implementation Protocol

Use this order:

1. Add or update types.
2. Add serialization if needed.
3. Add pure/headless operations.
4. Add tests.
5. Wire into UI or runtime.
6. Add docs.
7. Build and test.

Avoid broad rewrites. If a file is large, extract only the part needed for the current change.

## Test Strategy

For each behavior, ask: "What would prove this works without opening the editor?"

Useful tests:

- Round-trip JSON serialization.
- Duplicate/invalid input rejection.
- Deterministic generation with fixed seed.
- Command undo/redo.
- Boundary conditions.
- Empty document behavior.
- Missing file behavior when applicable.

Do not claim a test ran unless it actually ran.

## Handling Ambiguity

If requirements are vague, use this pattern:

```text
Assumption: [specific assumption].
Reason: [why it is safe or consistent with the codebase].
Scope: [what this step will and will not do].
```

Only ask the user when a wrong assumption would cause expensive rework, public API churn, licensing risk, or data loss.

## Avoiding Overbuild

Do not build the final version first.

Build a stable placeholder that proves the contract:

## Good Slice Definition

A good slice is:

- Small enough to finish now.
- Useful by itself.
- Testable.
- Aligned with the architecture.
- Easy to explain.


## When Fixing A Bug

Use this sequence:

1. Reproduce or inspect the behavior.
2. Locate the owner of the behavior.
3. Identify the smallest incorrect assumption.
4. Change the owner, not random call sites.
5. Add a regression test if possible.
6. Build/test.


## Planning Template

Use this for substantial tasks:

```text
Goal:
- [One sentence]

Assumptions:
- [Specific assumptions]

Plan:
1. Inspect [files/modules].
2. Add/change [data model/API].
3. Implement [behavior].
4. Add/update [tests].
5. Update [docs].
6. Run [commands].

Out of scope:
- [Explicit non-goals]

Risks:
- [Known risk and mitigation]
```

## Final Response Template

A completion response should include:

```text
Implemented [short summary].

Changed:
- [Concrete file/behavior]
- [Concrete file/behavior]

Verified:
- [Command] passed.
- [Command] passed.

Remaining:
- [Risk or missing piece]

Next steps:
1. [Concrete next step]
2. [Concrete next step]
```

Keep it factual. Do not hide failed commands. If a command failed and then passed, report both.

## Common Failure Modes

### Trying To Solve Too Much

Symptom:
- The plan includes five subsystems.

Correction:
- Implement the smallest headless data contract first.

### UI Before Data

Symptom:
- The UI has buttons, but nothing persisted or testable.

Correction:
- Move behavior into a module with tests, then bind UI to it.

### No Owner

Symptom:
- Logic is copied into multiple places.

Correction:
- Create or use a single owner module.

### Unclear Selection State

Symptom:
- User cannot tell what is selected or why actions happen.

Correction:
- Separate active tool, selected object, and active paint asset.

### Untested Serialization

Symptom:
- Documents load in the editor but no tests prove round-trip behavior.

Correction:
- Add save/load tests before extending the format.

## Execution Quality Bar

A task is not done because code was written.

It is done when:

- The behavior is implemented.
- It is integrated with the right owner.
- It compiles.
- Tests were added or the lack of tests is justified.
- Relevant docs are updated.
- The final answer states what changed, what passed, and what remains.

If you cannot meet that bar in one step, reduce the scope until you can.
