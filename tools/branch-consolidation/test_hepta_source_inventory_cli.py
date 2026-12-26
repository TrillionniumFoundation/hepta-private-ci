"""The inventory CLI is read-only and cannot be substituted for an apply plan."""

import json
from pathlib import Path
import subprocess
import sys

import hepta_branch_consolidation as tool
from test_hepta_source_inventory import SourceInventoryFixture


class SourceInventoryCliTests(SourceInventoryFixture):
    def test_cli_freezes_exact_sources_and_refuses_apply_without_a_plan(self):
        donor = self.source_branch()
        before = tool.remote_heads(self.root)
        heads = self.home / "heads.tsv"
        prs = self.home / "prs.json"
        choices = self.home / "sources.json"
        heads.write_text("".join(f"{sha}\trefs/heads/{name}\n" for name, sha in before.items()))
        prs.write_text("[]")
        choices.write_text(json.dumps(self.choice(donor)))
        command = [
            sys.executable, str(Path(tool.__file__).resolve()), "inventory",
            "--root", str(self.root), "--output", str(self.out),
            "--heads-file", str(heads), "--pull-requests-file", str(prs),
            "--module-sources", str(choices),
        ]
        result = subprocess.run(command, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((self.out / "inventory.json").read_text())
        self.assertEqual(report["moduleSources"][0]["selection"]["revision"], donor)
        self.assertEqual(json.loads(result.stdout)["inventorySha256"], tool.sha256(self.out / "inventory.json"))
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["inventory.json"])
        self.assertFalse(report["retirementAuthorized"])
        with self.assertRaises(FileNotFoundError):
            tool.apply_retirement(self.root, self.out, tool.sha256(self.out / "inventory.json"))
        self.assertEqual(tool.remote_heads(self.root), before)

    def test_cli_requires_explicit_pull_request_snapshot(self):
        before = tool.remote_heads(self.root)
        result = subprocess.run(
            [sys.executable, str(Path(tool.__file__).resolve()), "inventory",
             "--root", str(self.root), "--output", str(self.out)],
            text=True, capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Frozen heads and open pull-request files", result.stderr)
        self.assertFalse(self.out.exists())
        self.assertEqual(tool.remote_heads(self.root), before)
