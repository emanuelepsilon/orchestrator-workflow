from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

import orchestrator


class OrchestratorTests(unittest.TestCase):
    def test_template_run_spawns_bounded_workers_and_writes_state(self) -> None:
        original_paths = (
            orchestrator.REPO_ROOT,
            orchestrator.CODEX_DIR,
            orchestrator.ORCHESTRATOR_DIR,
            orchestrator.AGENTS_DIR,
            orchestrator.RUNS_DIR,
            orchestrator.AGENT_TEMPLATE,
        )

        try:
            root = Path.cwd() / "test_scratch" / "workspace"
            if root.exists():
                shutil.rmtree(root)
            root.mkdir(parents=True)

            orchestrator.REPO_ROOT = root
            orchestrator.CODEX_DIR = root / ".codex"
            orchestrator.ORCHESTRATOR_DIR = root / ".codex" / "orchestrator"
            orchestrator.AGENTS_DIR = root / ".codex" / "agents"
            orchestrator.RUNS_DIR = root / ".codex" / "runs"
            orchestrator.AGENT_TEMPLATE = root / ".codex" / "agents" / "_template" / ".codex"

            run_dir = orchestrator.run(
                goal="Build an AI web dashboard with SQL analytics",
                max_workers=3,
                requested_domains=[],
                provider="template",
                model="",
                temperature=0.2,
                continue_on_error=True,
            )

            registry = json.loads((orchestrator.ORCHESTRATOR_DIR / "agent_registry.json").read_text())
            manifest = json.loads((run_dir / "worker_manifest.json").read_text())

            self.assertEqual(len(registry["agents"]), 3)
            self.assertEqual(manifest["provider"], "template")
            self.assertTrue((run_dir / "integration_plan.md").exists())
            self.assertTrue((run_dir / "trace.jsonl").exists())
            self.assertTrue((run_dir / "run_summary.json").exists())
            self.assertTrue(all(worker["status"] == "reported" for worker in manifest["workers"]))
        finally:
            (
                orchestrator.REPO_ROOT,
                orchestrator.CODEX_DIR,
                orchestrator.ORCHESTRATOR_DIR,
                orchestrator.AGENTS_DIR,
                orchestrator.RUNS_DIR,
                orchestrator.AGENT_TEMPLATE,
            ) = original_paths


if __name__ == "__main__":
    unittest.main()
