from __future__ import annotations

import argparse
import html
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
DEFAULT_SCENARIOS = ROOT / "evals" / "scenarios.json"
DEFAULT_REPORT_DIR = ROOT / "reports"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def estimate_tokens(text: str) -> int:
    return max(1, round(len(text) / 4)) if text else 0


@dataclass(frozen=True)
class ModelCall:
    text: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float | None


class TraceRecorder:
    def __init__(self, path: Path, run_id: str, provider: str, model: str) -> None:
        self.path = path
        self.run_id = run_id
        self.provider = provider
        self.model = model
        self.sequence = 0
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        actor: str,
        event_type: str,
        operation: str,
        status: str = "ok",
        latency_ms: float = 0.0,
        input_tokens: int = 0,
        output_tokens: int = 0,
        estimated_cost_usd: float | None = None,
        error: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.sequence += 1
        event = {
            "run_id": self.run_id,
            "sequence": self.sequence,
            "time": now_iso(),
            "actor": actor,
            "event_type": event_type,
            "operation": operation,
            "status": status,
            "provider": self.provider if event_type == "model" else "",
            "model": self.model if event_type == "model" else "",
            "latency_ms": round(latency_ms, 3),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "estimated_cost_usd": estimated_cost_usd,
            "error": error,
            "metadata": metadata or {},
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
        return event


def load_trace(path: Path) -> list[dict[str, Any]]:
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            events.append(json.loads(line))
    return events


def summarize_trace(path: Path) -> dict[str, Any]:
    events = load_trace(path)
    model_events = [event for event in events if event["event_type"] == "model"]
    failures = [event for event in events if event["status"] in {"error", "fallback", "blocked"}]
    costs = [event["estimated_cost_usd"] for event in model_events if event["estimated_cost_usd"] is not None]
    return {
        "events": len(events),
        "model_calls": len(model_events),
        "failed_or_fallback_events": len(failures),
        "model_latency_ms": round(sum(event["latency_ms"] for event in model_events), 3),
        "input_tokens": sum(event["input_tokens"] for event in model_events),
        "output_tokens": sum(event["output_tokens"] for event in model_events),
        "estimated_cost_usd": round(sum(costs), 8) if costs else None,
    }


def replay(path: Path) -> None:
    for event in load_trace(path):
        stamp = event["time"].split("T")[-1][:12]
        detail = f" [{event['status']}]" if event["status"] != "ok" else ""
        duration = f" {event['latency_ms']:.1f} ms" if event["latency_ms"] else ""
        print(f"{event['sequence']:03d} {stamp} {event['actor']:<12} {event['operation']}{detail}{duration}")


def load_scenarios(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Scenario file must contain a non-empty JSON list.")
    return data


def score_run(run_dir: Path, scenario: dict[str, Any], elapsed_ms: float) -> dict[str, Any]:
    manifest = json.loads((run_dir / "worker_manifest.json").read_text(encoding="utf-8"))
    trace_path = run_dir / "trace.jsonl"
    trace = summarize_trace(trace_path)
    roles = {worker["role"] for worker in manifest["workers"]}
    expected = set(scenario.get("expected_domains", []))
    statuses = [worker["status"] for worker in manifest["workers"]]
    fault = scenario.get("fault", "")
    expected_fault_handled = True
    if fault:
        matching = [event for event in load_trace(trace_path) if event["metadata"].get("fault") == fault]
        expected_fault_handled = bool(matching) and all(
            event["status"] in {"error", "blocked", "fallback"} for event in matching
        )
    domain_recall = len(roles & expected) / len(expected) if expected else 1.0
    checks = {
        "worker_limit_respected": len(statuses) <= scenario["max_workers"],
        "integration_plan_written": (run_dir / "integration_plan.md").stat().st_size > 80,
        "trace_written": trace["events"] > 0,
        "expected_domains_selected": domain_recall == 1.0,
        "controlled_fault_handled": expected_fault_handled,
    }
    return {
        "scenario": scenario["name"],
        "provider": manifest["provider"],
        "model": manifest["model"],
        "fault": fault or "none",
        "success": all(checks.values()),
        "checks": checks,
        "domain_recall": round(domain_recall, 3),
        "workers": len(statuses),
        "worker_fallbacks": sum("error" in status for status in statuses),
        "wall_latency_ms": round(elapsed_ms, 3),
        **trace,
        "run_dir": run_dir.relative_to(ROOT).as_posix(),
    }


def aggregate(results: list[dict[str, Any]]) -> dict[str, Any]:
    by_provider: dict[str, list[dict[str, Any]]] = {}
    for result in results:
        by_provider.setdefault(result["provider"], []).append(result)
    providers = {}
    for provider, rows in by_provider.items():
        known_costs = [row["estimated_cost_usd"] for row in rows if row["estimated_cost_usd"] is not None]
        providers[provider] = {
            "runs": len(rows),
            "success_rate": sum(row["success"] for row in rows) / len(rows),
            "mean_domain_recall": sum(row["domain_recall"] for row in rows) / len(rows),
            "mean_wall_latency_ms": sum(row["wall_latency_ms"] for row in rows) / len(rows),
            "model_calls": sum(row["model_calls"] for row in rows),
            "fallbacks": sum(row["worker_fallbacks"] for row in rows),
            "estimated_cost_usd": sum(known_costs) if known_costs else None,
        }
    return {"created_at": now_iso(), "runs": results, "providers": providers}


def write_reports(report: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "reliability_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Agent Reliability Report",
        "",
        "Repeatable orchestration checks across normal and controlled failure scenarios.",
        "",
        "| Provider | Runs | Success | Domain recall | Mean latency | Model calls | Fallbacks |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for provider, metrics in report["providers"].items():
        lines.append(
            f"| {provider} | {metrics['runs']} | {metrics['success_rate']:.0%} | "
            f"{metrics['mean_domain_recall']:.0%} | {metrics['mean_wall_latency_ms']:.1f} ms | "
            f"{metrics['model_calls']} | {metrics['fallbacks']} |"
        )
    lines.extend(["", "## Scenario Results", ""])
    for row in report["runs"]:
        verdict = "PASS" if row["success"] else "FAIL"
        lines.append(
            f"- **{row['scenario']} ({row['provider']})**: {verdict}. "
            f"Fault: {row['fault']}. Latency: {row['wall_latency_ms']:.1f} ms."
        )
    (output_dir / "reliability_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    rows = "".join(
        "<tr>"
        f"<td>{html.escape(row['scenario'])}</td><td>{html.escape(row['provider'])}</td>"
        f"<td>{html.escape(row['fault'])}</td><td class={'pass' if row['success'] else 'fail'}>"
        f"{'PASS' if row['success'] else 'FAIL'}</td><td>{row['wall_latency_ms']:.1f} ms</td>"
        f"<td>{row['model_calls']}</td><td>{row['worker_fallbacks']}</td></tr>"
        for row in report["runs"]
    )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent Reliability Report</title><style>
body{{font:15px system-ui;background:#0d1117;color:#e6edf3;margin:0}}main{{max-width:1050px;margin:40px auto;padding:0 24px}}
h1{{font-size:28px}}p{{color:#9da7b3}}table{{width:100%;border-collapse:collapse;background:#161b22}}
th,td{{padding:12px;border:1px solid #30363d;text-align:left}}th{{background:#21262d}}.pass{{color:#3fb950}}.fail{{color:#f85149}}
</style></head><body><main><h1>Agent Reliability Report</h1><p>Normal runs and controlled failures with traceable outcomes.</p>
<table><thead><tr><th>Scenario</th><th>Provider</th><th>Fault</th><th>Result</th><th>Latency</th><th>Calls</th><th>Fallbacks</th></tr></thead>
<tbody>{rows}</tbody></table></main></body></html>"""
    (output_dir / "reliability_dashboard.html").write_text(document, encoding="utf-8")


def benchmark(providers: list[str], scenarios_path: Path, output_dir: Path) -> dict[str, Any]:
    from orchestrator import run

    results = []
    for provider in providers:
        for scenario in load_scenarios(scenarios_path):
            started = time.perf_counter()
            run_dir = run(
                goal=scenario["goal"],
                max_workers=scenario["max_workers"],
                requested_domains=scenario.get("domains", []),
                provider=provider,
                model="",
                temperature=0.0,
                continue_on_error=True,
                injected_faults={scenario["fault"]} if scenario.get("fault") else set(),
            )
            results.append(score_run(run_dir, scenario, (time.perf_counter() - started) * 1000))
    report = aggregate(results)
    write_reports(report, output_dir)
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark and replay manager-worker orchestration runs.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    bench = subparsers.add_parser("benchmark", help="Run repeatable reliability scenarios.")
    bench.add_argument("--providers", default="template", help="Comma-separated providers.")
    bench.add_argument("--scenarios", type=Path, default=DEFAULT_SCENARIOS)
    bench.add_argument("--output", type=Path, default=DEFAULT_REPORT_DIR)
    replay_parser = subparsers.add_parser("replay", help="Replay a structured trace in the terminal.")
    replay_parser.add_argument("trace", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.command == "replay":
        replay(args.trace)
        return
    providers = [provider.strip() for provider in args.providers.split(",") if provider.strip()]
    report = benchmark(providers, args.scenarios, args.output)
    print(json.dumps(report["providers"], indent=2))


if __name__ == "__main__":
    main()
