from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

import orchestrator
from reliability import aggregate, load_trace, score_run, summarize_trace, write_reports


class ReliabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.original_paths = (
            orchestrator.REPO_ROOT,
            orchestrator.CODEX_DIR,
            orchestrator.ORCHESTRATOR_DIR,
            orchestrator.AGENTS_DIR,
            orchestrator.RUNS_DIR,
            orchestrator.AGENT_TEMPLATE,
        )
        self.root = Path.cwd() / "test_scratch" / "reliability_workspace"
        if self.root.exists():
            shutil.rmtree(self.root)
        self.root.mkdir(parents=True)
        orchestrator.REPO_ROOT = self.root
        orchestrator.CODEX_DIR = self.root / ".codex"
        orchestrator.ORCHESTRATOR_DIR = orchestrator.CODEX_DIR / "orchestrator"
        orchestrator.AGENTS_DIR = orchestrator.CODEX_DIR / "agents"
        orchestrator.RUNS_DIR = orchestrator.CODEX_DIR / "runs"
        orchestrator.AGENT_TEMPLATE = orchestrator.AGENTS_DIR / "_template" / ".codex"

    def tearDown(self) -> None:
        (
            orchestrator.REPO_ROOT,
            orchestrator.CODEX_DIR,
            orchestrator.ORCHESTRATOR_DIR,
            orchestrator.AGENTS_DIR,
            orchestrator.RUNS_DIR,
            orchestrator.AGENT_TEMPLATE,
        ) = self.original_paths

    def run_template(self, fault: str = "") -> Path:
        return orchestrator.run(
            goal="Plan an AI service with SQL and testing",
            max_workers=3,
            requested_domains=["ai-ml", "data-sql", "testing"],
            provider="template",
            model="",
            temperature=0.0,
            continue_on_error=True,
            injected_faults={fault} if fault else set(),
        )

    def test_trace_records_model_and_manager_decisions(self) -> None:
        run_dir = self.run_template()
        events = load_trace(run_dir / "trace.jsonl")
        summary = summarize_trace(run_dir / "trace.jsonl")
        self.assertTrue(any(event["operation"] == "select_worker_domains" for event in events))
        self.assertEqual(summary["model_calls"], 4)
        self.assertEqual(summary["failed_or_fallback_events"], 0)

    def test_invalid_response_is_traced_and_recovered(self) -> None:
        run_dir = self.run_template("invalid_model_response")
        manifest = json.loads((run_dir / "worker_manifest.json").read_text(encoding="utf-8"))
        events = load_trace(run_dir / "trace.jsonl")
        self.assertEqual(manifest["workers"][0]["status"], "reported_with_model_error")
        self.assertTrue(any(event["metadata"].get("fault") == "invalid_model_response" for event in events))

    def test_scoring_and_reports_cover_controlled_tool_failure(self) -> None:
        run_dir = self.run_template("unavailable_tool")
        scenario = {
            "name": "unavailable tool",
            "goal": "test",
            "max_workers": 3,
            "expected_domains": ["ai-ml", "data-sql", "testing"],
            "fault": "unavailable_tool",
        }
        result = score_run(run_dir, scenario, 12.0)
        report = aggregate([result])
        output = self.root / "reports"
        write_reports(report, output)
        self.assertTrue(result["success"])
        self.assertTrue((output / "reliability_report.md").exists())
        self.assertTrue((output / "reliability_dashboard.html").exists())


if __name__ == "__main__":
    unittest.main()
