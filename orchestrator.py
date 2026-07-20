from __future__ import annotations

import argparse
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from textwrap import dedent

from llm_client import LLMClient, LLMError, load_dotenv, make_config
from reliability import TraceRecorder, summarize_trace


REPO_ROOT = Path(__file__).resolve().parent
CODEX_DIR = REPO_ROOT / ".codex"
ORCHESTRATOR_DIR = CODEX_DIR / "orchestrator"
AGENTS_DIR = CODEX_DIR / "agents"
RUNS_DIR = CODEX_DIR / "runs"
AGENT_TEMPLATE = AGENTS_DIR / "_template" / ".codex"
EVENT_LOG_PATH: Path | None = None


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
    if EVENT_LOG_PATH is not None:
        EVENT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        event = {
            "time": now_iso(),
            "actor": actor,
            "message": message,
        }
        with EVENT_LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event) + "\n")


def generate_traced(
    client: LLMClient,
    recorder: TraceRecorder,
    actor: str,
    operation: str,
    system_prompt: str,
    user_prompt: str,
    inject_invalid_response: bool = False,
) -> str:
    try:
        result = client.generate_with_metrics(system_prompt, user_prompt)
        if inject_invalid_response:
            recorder.record(
                actor,
                "model",
                operation,
                status="error",
                latency_ms=result.latency_ms,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                estimated_cost_usd=result.estimated_cost_usd,
                error="Response failed structural validation.",
                metadata={"fault": "invalid_model_response"},
            )
            raise LLMError("Model response failed structural validation.")
        recorder.record(
            actor,
            "model",
            operation,
            latency_ms=result.latency_ms,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            estimated_cost_usd=result.estimated_cost_usd,
        )
        return result.text
    except LLMError as error:
        if not inject_invalid_response:
            recorder.record(actor, "model", operation, status="error", error=str(error))
        raise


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


def build_worker_system_prompt(domain: Domain) -> str:
    return dedent(
        f"""
        You are the {domain.title} worker in a manager-worker AI project orchestration system.

        Your mission:
        {domain.mission}

        Rules:
        - Stay inside your domain.
        - Do not pretend to edit files or run commands.
        - Produce practical implementation guidance for a real project.
        - Include risks, dependencies, deliverables, and acceptance checks.
        - Be specific enough that a manager can assign implementation work.
        - If a requirement is ambiguous, state the assumption and continue.
        """
    ).strip()


def build_worker_user_prompt(goal: str, domain: Domain, max_workers: int) -> str:
    return dedent(
        f"""
        Project goal:
        {goal}

        Active worker limit:
        {max_workers}

        Your domain:
        {domain.title}

        Produce a worker report using this structure:

        # {domain.title} Worker Report

        ## Domain Interpretation
        Explain what this project needs from your domain.

        ## Proposed Work
        List concrete tasks.

        ## Interfaces And Dependencies
        Explain what your domain needs from other workers.

        ## Risks
        List practical risks or failure modes.

        ## Acceptance Checks
        List checks that prove this domain's work is done.

        ## Manager Handoff
        Give the manager the next best implementation tasks.
        """
    ).strip()


def build_manager_system_prompt() -> str:
    return dedent(
        """
        You are the manager/orchestrator in a multi-agent AI project system.

        Your job is to merge worker reports into a coherent build plan.
        You do not write hype. You produce concrete project-management output:
        milestones, task order, dependencies, risks, and verification gates.
        Keep scope realistic and make cross-domain conflicts explicit.
        """
    ).strip()


def build_manager_user_prompt(goal: str, workers: list[dict[str, str]], reports: list[str]) -> str:
    report_block = "\n\n---\n\n".join(reports)
    worker_names = ", ".join(worker["title"] for worker in workers)
    return dedent(
        f"""
        Project goal:
        {goal}

        Workers involved:
        {worker_names}

        Worker reports:
        {report_block}

        Create the final manager integration plan with:

        # Manager Integration Plan

        ## Executive Direction
        Briefly explain what should be built.

        ## Milestones
        Give ordered milestones.

        ## Cross-Domain Dependencies
        Explain how worker domains depend on each other.

        ## Implementation Queue
        Create concrete tasks with owners.

        ## Verification Gate
        Define tests, reviews, demos, and acceptance checks.

        ## Open Questions
        List only questions that truly block implementation.
        """
    ).strip()


def build_template_integration_plan(goal: str, workers: list[dict[str, str]]) -> str:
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


def read_report(worker: dict[str, str]) -> str:
    report_path = REPO_ROOT / worker["report"]
    return report_path.read_text(encoding="utf-8")


def run(
    goal: str,
    max_workers: int,
    requested_domains: list[str],
    provider: str,
    model: str,
    temperature: float,
    continue_on_error: bool,
    injected_faults: set[str] | None = None,
) -> Path:
    if max_workers < 1:
        raise ValueError("--max-workers must be at least 1")

    load_dotenv(REPO_ROOT / ".env")
    llm_config = make_config(provider=provider, model=model, temperature=temperature)
    llm_client = LLMClient(llm_config)

    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + slugify(goal)
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    global EVENT_LOG_PATH
    EVENT_LOG_PATH = run_dir / "events.jsonl"
    recorder = TraceRecorder(run_dir / "trace.jsonl", run_id, llm_config.provider, llm_config.model)
    remaining_faults = set(injected_faults or set())

    print_event("MANAGER", f"received goal: {goal}")
    print_event("MANAGER", f"active worker limit: {max_workers}")
    print_event("MANAGER", f"model provider: {llm_config.provider} / {llm_config.model}")
    recorder.record("manager", "decision", "accept_goal", metadata={"max_workers": max_workers})

    if "unavailable_tool" in remaining_faults:
        recorder.record(
            "manager",
            "tool",
            "document_index_availability",
            status="blocked",
            error="Document index unavailable; continuing without retrieval.",
            metadata={"fault": "unavailable_tool", "recovery": "continue_without_optional_tool"},
        )
        print_event("MANAGER", "document index unavailable; continuing without the optional tool")
    if "weak_retrieval" in remaining_faults:
        recorder.record(
            "manager",
            "retrieval",
            "evidence_quality_gate",
            status="blocked",
            error="Retrieved evidence did not meet the support threshold.",
            metadata={"fault": "weak_retrieval", "recovery": "abstain_from_unsupported_claims"},
        )
        print_event("MANAGER", "retrieval evidence was weak; unsupported claims were blocked")

    domains = select_domains(goal, requested_domains, max_workers)
    print_event("MANAGER", f"selected {len(domains)} worker domains")
    recorder.record(
        "manager",
        "decision",
        "select_worker_domains",
        metadata={"domains": [domain.key for domain in domains], "requested": requested_domains},
    )

    workers: list[dict[str, str]] = []
    reports: list[str] = []
    for index, domain in enumerate(domains, start=1):
        print_event("MANAGER", f"spawning worker {index}/{len(domains)}: {domain.title}")
        recorder.record(
            "manager",
            "decision",
            "spawn_worker",
            metadata={"domain": domain.key, "worker_index": index, "worker_limit": max_workers},
        )
        worker = create_worker_files(run_id, domain, goal, index)
        report_path = REPO_ROOT / worker["report"]
        try:
            print_event("WORKER", f"{worker['agent_id']} calling model")
            inject_invalid = "invalid_model_response" in remaining_faults
            report = generate_traced(
                llm_client,
                recorder,
                worker["agent_id"],
                "write_worker_report",
                system_prompt=build_worker_system_prompt(domain),
                user_prompt=build_worker_user_prompt(goal, domain, max_workers),
                inject_invalid_response=inject_invalid,
            )
            if inject_invalid:
                remaining_faults.remove("invalid_model_response")
            write_text(report_path, report.strip() + "\n")
            worker["status"] = "reported"
            print_event("WORKER", f"{worker['agent_id']} completed model report")
        except LLMError as error:
            if "invalid_model_response" in remaining_faults:
                remaining_faults.remove("invalid_model_response")
            if not continue_on_error:
                raise
            fallback = read_report(worker)
            error_report = (
                fallback
                + "\n## Model Error\n"
                + f"The worker fell back to template mode because the model call failed: {error}\n"
            )
            write_text(report_path, error_report)
            worker["status"] = "reported_with_model_error"
            recorder.record(
                worker["agent_id"],
                "decision",
                "worker_fallback",
                status="fallback",
                error=str(error),
                metadata={"fault": "invalid_model_response" if "structural validation" in str(error) else "provider_error"},
            )
            print_event("WORKER", f"{worker['agent_id']} model failed; wrote fallback report")
        workers.append(worker)
        reports.append(read_report(worker))
        print_event("WORKER", f"{worker['agent_id']} wrote {worker['report']}")
        recorder.record(
            worker["agent_id"],
            "tool",
            "write_worker_report",
            metadata={"path": worker["report"], "status": worker["status"]},
        )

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
                "description": f"{worker['title']} work for: {goal}",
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
                "result": worker["status"],
                "report": worker["report"],
            }
            for worker in workers
        ],
    }

    try:
        print_event("MANAGER", "synthesizing worker reports")
        integration_plan = generate_traced(
            llm_client,
            recorder,
            "manager",
            "synthesize_integration_plan",
            system_prompt=build_manager_system_prompt(),
            user_prompt=build_manager_user_prompt(goal, workers, reports),
        ).strip() + "\n"
        manager_status = "synthesized"
    except LLMError as error:
        if not continue_on_error:
            raise
        integration_plan = (
            build_template_integration_plan(goal, workers)
            + "\n## Model Error\n"
            + f"Manager synthesis fell back to template mode because the model call failed: {error}\n"
        )
        manager_status = "synthesized_with_model_error"
        recorder.record("manager", "decision", "manager_fallback", status="fallback", error=str(error))
        print_event("MANAGER", "model synthesis failed; wrote fallback integration plan")

    write_text(run_dir / "goal.md", f"# Goal\n\n{goal}\n")
    write_text(run_dir / "integration_plan.md", integration_plan)
    write_json(
        run_dir / "worker_manifest.json",
        {
            "run_id": run_id,
            "provider": llm_config.provider,
            "model": llm_config.model,
            "manager_status": manager_status,
            "injected_faults": sorted(injected_faults or set()),
            "workers": workers,
        },
    )
    write_json(ORCHESTRATOR_DIR / "dispatch_queue.json", queue)
    write_json(ORCHESTRATOR_DIR / "agent_registry.json", registry)
    write_text(ORCHESTRATOR_DIR / "state.md", integration_plan)

    print_event("MANAGER", f"wrote run folder: {run_dir}")
    print_event("MANAGER", "updated dispatch queue, agent registry, and state")
    print_event("MANAGER", "ready for review/integration")
    recorder.record(
        "manager",
        "tool",
        "write_run_artifacts",
        metadata={"run_dir": repo_relative(run_dir), "manager_status": manager_status},
    )
    write_json(run_dir / "run_summary.json", summarize_trace(run_dir / "trace.jsonl"))
    EVENT_LOG_PATH = None

    return run_dir


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a bounded visible manager/worker LLM orchestration pass.")
    parser.add_argument("--goal", help="Project goal to plan. If omitted, you will be prompted.")
    parser.add_argument("--list-domains", action="store_true", help="List available worker domains and exit.")
    parser.add_argument("--max-workers", type=int, default=6, help="Upper limit for spawned workers.")
    parser.add_argument(
        "--provider",
        default="auto",
        choices=("auto", "template", "gemini", "ollama", "openai"),
        help="Model provider. auto uses env vars; template is a no-network dry run.",
    )
    parser.add_argument("--model", default="", help="Model name. Defaults depend on provider.")
    parser.add_argument("--temperature", type=float, default=0.2, help="Model temperature.")
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Stop immediately if a model call fails. By default the run writes fallback reports.",
    )
    parser.add_argument(
        "--domains",
        default="",
        help="Optional comma-separated domain keys to force, such as ai-ml,data-sql,backend,frontend.",
    )
    parser.add_argument(
        "--inject-failure",
        default="",
        help="Controlled test faults: unavailable_tool, weak_retrieval, invalid_model_response.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.list_domains:
        for domain in DOMAIN_CATALOG:
            print(f"{domain.key:<15} {domain.title} - {domain.mission}")
        return

    goal = args.goal or input("Project goal: ").strip()
    if not goal:
        raise SystemExit("No goal provided.")

    requested_domains = [item.strip() for item in args.domains.split(",") if item.strip()]
    injected_faults = {item.strip() for item in args.inject_failure.split(",") if item.strip()}
    allowed_faults = {"unavailable_tool", "weak_retrieval", "invalid_model_response"}
    unknown_faults = injected_faults - allowed_faults
    if unknown_faults:
        raise SystemExit(f"Unknown injected failure: {', '.join(sorted(unknown_faults))}")
    run_dir = run(
        goal=goal,
        max_workers=args.max_workers,
        requested_domains=requested_domains,
        provider=args.provider,
        model=args.model,
        temperature=args.temperature,
        continue_on_error=not args.fail_fast,
        injected_faults=injected_faults,
    )
    print(f"\nRun files: {run_dir}")


if __name__ == "__main__":
    main()
