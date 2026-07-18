from __future__ import annotations

import argparse
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from textwrap import dedent


REPO_ROOT = Path(__file__).resolve().parent
CODEX_DIR = REPO_ROOT / ".codex"
ORCHESTRATOR_DIR = CODEX_DIR / "orchestrator"
AGENTS_DIR = CODEX_DIR / "agents"
RUNS_DIR = CODEX_DIR / "runs"
AGENT_TEMPLATE = AGENTS_DIR / "_template" / ".codex"


@dataclass(frozen=True)
class Domain:
    key: str
    title: str
    mission: str
    keywords: tuple[str, ...]
    default_tasks: tuple[str, ...]


DOMAIN_CATALOG: tuple[Domain, ...] = (
    Domain(
        "research",
        "Research",
        "Clarify requirements, unknowns, constraints, prior art, and technical risks.",
        ("research", "paper", "unknown", "requirements", "market", "science", "compare"),
        (
            "Identify the core requirements and assumptions.",
            "List technical risks, open questions, and research sources needed.",
            "Produce a decision brief for the manager.",
        ),
    ),
    Domain(
        "ai-ml",
        "AI/ML",
        "Design model, agent, retrieval, evaluation, and data-learning components.",
        ("ai", "ml", "model", "llm", "agent", "rag", "embedding", "neural", "vision", "nlp"),
        (
            "Map the AI/ML components needed for the goal.",
            "Define model/data/tool interfaces and evaluation checks.",
            "Flag data, latency, cost, and reliability tradeoffs.",
        ),
    ),
    Domain(
        "data-sql",
        "Data/SQL",
        "Design data structures, database schema, queries, metrics, and analytics flow.",
        ("data", "database", "sql", "postgres", "sqlite", "analytics", "dashboard", "table"),
        (
            "Define entities, tables, and data flow.",
            "List core queries, metrics, and validation checks.",
            "Identify storage and migration concerns.",
        ),
    ),
    Domain(
        "backend",
        "Backend/API",
        "Design services, APIs, integrations, authentication, and server-side logic.",
        ("api", "backend", "server", "service", "auth", "endpoint", "webhook", "integration"),
        (
            "Define backend modules, endpoints, and service boundaries.",
            "List integration points and error-handling requirements.",
            "Identify security and deployment concerns.",
        ),
    ),
    Domain(
        "frontend",
        "Frontend/UX",
        "Design user flows, interface screens, state, and client-side behavior.",
        ("frontend", "ui", "ux", "web", "app", "dashboard", "interface", "react", "site"),
        (
            "Define the primary screens and workflows.",
            "List UI state, validation, and interaction requirements.",
            "Identify accessibility and responsiveness checks.",
        ),
    ),
    Domain(
        "engineering",
        "Engineering/Systems",
        "Handle low-level implementation, performance, hardware, numerical, and systems concerns.",
        ("c", "matlab", "hardware", "edge", "embedded", "performance", "simulation", "linux"),
        (
            "Identify systems constraints and performance bottlenecks.",
            "Define implementation boundaries and build/toolchain needs.",
            "List measurement checks for latency, memory, or correctness.",
        ),
    ),
    Domain(
        "devops",
        "DevOps/Git",
        "Plan environment setup, packaging, CI, deployment, versioning, and repository workflow.",
        ("deploy", "ci", "cd", "docker", "git", "github", "pipeline", "release", "cloud"),
        (
            "Define local setup, dependency, and environment strategy.",
            "Plan CI/test/release workflow.",
            "Identify secrets, configuration, and deployment risks.",
        ),
    ),
    Domain(
        "testing",
        "Testing/QA",
        "Design tests, validation, review loops, and acceptance criteria.",
        ("test", "qa", "quality", "verify", "validation", "bug", "review", "eval"),
        (
            "Turn the goal into acceptance criteria.",
            "Define unit, integration, smoke, and evaluation checks.",
            "List regression risks and manual verification steps.",
        ),
    ),
    Domain(
        "documentation",
        "Documentation",
        "Produce clear documentation, onboarding notes, demos, and handoff material.",
        ("docs", "readme", "document", "portfolio", "explain", "guide", "tutorial"),
        (
            "Define the README/demo story for the project.",
            "List setup, usage, architecture, and evidence to document.",
            "Identify screenshots or examples needed for presentation.",
        ),
    ),
    Domain(
        "product",
        "Product/Planning",
        "Shape milestones, scope, user value, tradeoffs, and delivery order.",
        ("product", "plan", "roadmap", "feature", "user", "internship", "portfolio"),
        (
            "Define the MVP and follow-up milestones.",
            "Prioritize the project by value, risk, and dependencies.",
            "Create a manager-facing integration plan.",
        ),
    ),
)


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return slug[:60] or "project"


def print_event(actor: str, message: str) -> None:
    stamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{stamp}] {actor:<10} {message}")


def score_domain(goal: str, domain: Domain) -> int:
    lowered = goal.lower()
    return sum(1 for keyword in domain.keywords if keyword in lowered)


def select_domains(goal: str, requested: list[str], max_workers: int) -> list[Domain]:
    by_key = {domain.key: domain for domain in DOMAIN_CATALOG}
    selected: list[Domain] = []

    for key in requested:
        normalized = key.strip().lower()
        if normalized in by_key and by_key[normalized] not in selected:
            selected.append(by_key[normalized])

    scored = sorted(
        ((score_domain(goal, domain), domain) for domain in DOMAIN_CATALOG if domain not in selected),
        key=lambda item: (-item[0], item[1].key),
    )

    for score, domain in scored:
        if len(selected) >= max_workers:
            break
        if score > 0 or domain.key in {"product", "testing", "documentation"}:
            selected.append(domain)

    return selected[:max_workers]


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def repo_relative(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT).as_posix()


def create_worker_files(run_id: str, domain: Domain, goal: str, index: int) -> dict[str, str]:
    agent_id = f"{run_id}-{index:02d}-{domain.key}"
    agent_root = AGENTS_DIR / agent_id
    agent_codex = agent_root / ".codex"

    if AGENT_TEMPLATE.exists():
        shutil.copytree(AGENT_TEMPLATE, agent_codex, dirs_exist_ok=True)
    else:
        agent_codex.mkdir(parents=True, exist_ok=True)

    task_id = f"{run_id.upper()}-{index:02d}"
    report = dedent(
        f"""
        # {domain.title} Worker Report

        ## Assignment
        Project goal: {goal}

        Worker mission: {domain.mission}

        ## Proposed Work
        {chr(10).join(f"- {task}" for task in domain.default_tasks)}

        ## Handoff To Manager
        - Status: planned
        - Needs implementation: yes
        - Suggested next step: manager should integrate this worker's plan with the other domain plans, then turn it into concrete build tasks.
        """
    ).strip() + "\n"

    agents_text = dedent(
        f"""
        # {domain.title} Worker

        You are the {domain.title} worker for this project.

        ## Goal
        {goal}

        ## Mission
        {domain.mission}

        ## Boundaries
        - Focus on your domain only.
        - Do not spawn other workers.
        - Report risks, dependencies, assumptions, and acceptance checks clearly.
        - Ask the manager when blocked by ambiguous architecture, security, cost, licensing, or ownership.
        """
    ).strip() + "\n"

    memory_log = {
        "agent_id": agent_id,
        "task_id": task_id,
        "role": domain.key,
        "title": domain.title,
        "status": "planned",
        "spawned_at": now_iso(),
        "goal": goal,
        "touched_paths": [],
        "open_questions": [],
    }

    write_text(agent_codex / "AGENTS.md", agents_text)
    write_text(agent_codex / "report.md", report)
    write_text(agent_codex / "scratchpad.md", f"# Scratchpad\n\nGoal: {goal}\n")
    write_text(agent_codex / "questions.md", "# Questions\n\n")
    write_text(agent_codex / "work_history.md", f"# Work History\n\n- {now_iso()} spawned for {domain.title} planning.\n")
    write_text(agent_codex / "memory.md", f"# Memory\n\n- Project goal: {goal}\n")
    write_json(agent_codex / "memory_log.json", memory_log)

    return {
        "agent_id": agent_id,
        "task_id": task_id,
        "role": domain.key,
        "title": domain.title,
        "status": "planned",
        "report": repo_relative(agent_codex / "report.md"),
    }


def build_integration_plan(goal: str, workers: list[dict[str, str]]) -> str:
    lines = [
        "# Manager Integration Plan",
        "",
        f"Goal: {goal}",
        "",
        "## Active Workers",
    ]
    lines.extend(f"- {worker['title']}: `{worker['agent_id']}`" for worker in workers)
    lines.extend(
        [
            "",
            "## Manager Sequence",
            "1. Read each worker report.",
            "2. Merge overlapping assumptions and remove duplicate work.",
            "3. Convert worker proposals into concrete implementation tasks.",
            "4. Assign bounded write scopes before any code edits.",
            "5. Run review and verification before accepting work.",
            "6. Update roadmap, state, and dispatch queue.",
            "",
            "## Verification Gate",
            "- Every worker claim must be checked against files, tests, command output, or user confirmation.",
            "- No worker should edit shared files at the same time as another worker unless the manager explicitly resolves ownership.",
        ]
    )
    return "\n".join(lines) + "\n"


def run(goal: str, max_workers: int, requested_domains: list[str]) -> Path:
    if max_workers < 1:
        raise ValueError("--max-workers must be at least 1")

    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + slugify(goal)
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    print_event("MANAGER", f"received goal: {goal}")
    print_event("MANAGER", f"active worker limit: {max_workers}")

    domains = select_domains(goal, requested_domains, max_workers)
    print_event("MANAGER", f"selected {len(domains)} worker domains")

    workers: list[dict[str, str]] = []
    for index, domain in enumerate(domains, start=1):
        print_event("MANAGER", f"spawning worker {index}/{len(domains)}: {domain.title}")
        worker = create_worker_files(run_id, domain, goal, index)
        workers.append(worker)
        print_event("WORKER", f"{worker['agent_id']} wrote {worker['report']}")

    queue = {
        "run_id": run_id,
        "goal": goal,
        "created_at": now_iso(),
        "max_workers": max_workers,
        "queue": [
            {
                "task_id": worker["task_id"],
                "agent_id": worker["agent_id"],
                "status": worker["status"],
                "priority": "normal",
                "assigned_at": now_iso(),
                "completed_at": "",
                "description": f"{worker['title']} planning for: {goal}",
                "acceptance_criteria": [
                    "Report includes domain-specific tasks.",
                    "Report identifies risks or dependencies.",
                    "Manager can integrate the report into an implementation plan.",
                ],
            }
            for worker in workers
        ],
    }

    registry = {
        "run_id": run_id,
        "active_agent_limit": max_workers,
        "agents": [
            {
                "agent_id": worker["agent_id"],
                "task_id": worker["task_id"],
                "role": worker["role"],
                "status": worker["status"],
                "spawned_at": now_iso(),
                "destroyed_at": "",
                "result": "planned",
                "report": worker["report"],
            }
            for worker in workers
        ],
    }

    integration_plan = build_integration_plan(goal, workers)

    write_text(run_dir / "goal.md", f"# Goal\n\n{goal}\n")
    write_text(run_dir / "integration_plan.md", integration_plan)
    write_json(run_dir / "worker_manifest.json", {"run_id": run_id, "workers": workers})
    write_json(ORCHESTRATOR_DIR / "dispatch_queue.json", queue)
    write_json(ORCHESTRATOR_DIR / "agent_registry.json", registry)
    write_text(ORCHESTRATOR_DIR / "state.md", integration_plan)

    print_event("MANAGER", f"wrote run folder: {run_dir}")
    print_event("MANAGER", "updated dispatch queue, agent registry, and state")
    print_event("MANAGER", "ready for review/integration")

    return run_dir


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Spawn a bounded visible manager/worker planning run.")
    parser.add_argument("--goal", help="Project goal to plan. If omitted, you will be prompted.")
    parser.add_argument("--max-workers", type=int, default=6, help="Upper limit for spawned workers.")
    parser.add_argument(
        "--domains",
        default="",
        help="Optional comma-separated domain keys to force, such as ai-ml,data-sql,backend,frontend.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    goal = args.goal or input("Project goal: ").strip()
    if not goal:
        raise SystemExit("No goal provided.")

    requested_domains = [item.strip() for item in args.domains.split(",") if item.strip()]
    run_dir = run(goal=goal, max_workers=args.max_workers, requested_domains=requested_domains)
    print(f"\nRun files: {run_dir}")


if __name__ == "__main__":
    main()
