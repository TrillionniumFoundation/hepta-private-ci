#!/usr/bin/env python3
"""Exercise explicit historical source setup, including real local Git fetches."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import patch_application_ci as application
import validate


class ApplicationHistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="application-history-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_current_oracle_discovery_keeps_the_whole_published_crate(self):
        rows = validate.git_oracles(REPO)
        admitted = application.historical_inputs(REPO)
        self.assertTrue(all(row in rows for row in admitted))
        published = [row for row in admitted if row["revision"] == "a53d6606382f736cc1069078a7b5589b015094c3"]
        self.assertEqual(len(published), 102)
        self.assertTrue(all(row["path"].startswith("codex-rs/apply-patch/") for row in published))
        self.assertEqual(len({row["revision"] for row in admitted}), 4)

    def test_selected_source_cannot_omit_or_change_the_frozen_manifest(self):
        directory = self.root / "hia/tests/fixtures"
        directory.mkdir(parents=True)
        selection = self.root / "hia/toolchain.json"
        selection.write_text(json.dumps({"modules": ["patch_application"]}))
        target = directory / "patch_application_v2_originals.json"
        original = REPO / "hia/tests/fixtures/patch_application_v2_originals.json"
        shutil.copyfile(original, target)
        self.assertEqual(application.historical_inputs(self.root), application.historical_inputs(REPO))
        target.write_bytes(target.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            application.historical_inputs(self.root)
        target.unlink()
        with self.assertRaises(FileNotFoundError):
            application.historical_inputs(self.root)
        selection.write_text(json.dumps({"modules": ["other"]}))
        self.assertEqual(application.historical_inputs(self.root), [])

    def test_workflow_fetches_each_commit_once_but_checks_every_blob(self):
        authority, source = self.root / "authority", self.root / "source"
        def git(root, *args):
            return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE).decode().strip()
        authority.mkdir()
        git(authority, "init", "-q")
        rows = []
        for name in ("first", "second"):
            (authority / name).write_text(name + "\n")
            git(authority, "add", name)
            git(authority, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", name)
            rows.append({"revision": git(authority, "rev-parse", "HEAD"), "path": name,
                         "sha256": hashlib.sha256((authority / name).read_bytes()).hexdigest()})
        rows.insert(1, dict(rows[0]))
        subprocess.run(["git", "clone", "--quiet", "--no-checkout", "--depth=1", authority.as_uri(), str(source)],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        lines = (REPO / ".github/workflows/hia-native.yml").read_text().splitlines()
        start = next(i for i, line in enumerate(lines) if line.strip().startswith("for revision in dict.fromkeys("))
        end = next(i for i in range(start, len(lines)) if lines[i].strip() == "PY")
        nodes = [node for node in ast.parse("\n".join(line[10:] for line in lines[start:end])).body
                 if isinstance(node, ast.For)]
        self.assertEqual([node.target.id for node in nodes], ["revision", "row"])
        fetched, checked = [], []
        def run(command, **kwargs):
            fetched.append(command[-1])
            command = [*command[:2], str(source), *command[3:]]
            return subprocess.run(command, **kwargs, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        def check_output(command, **kwargs):
            checked.append(command[-1])
            return subprocess.check_output([*command[:2], str(source), *command[3:]], **kwargs)
        env = {"privacy_revisions": [], "rows": rows, "subprocess": SimpleNamespace(run=run, check_output=check_output),
               "env": dict(os.environ), "hashlib": hashlib, "workspaces": {}, "Path": Path}
        code = compile(ast.Module(body=nodes, type_ignores=[]), "actual-workflow-historical-loop", "exec")
        exec(code, env)
        self.assertEqual(fetched, [rows[0]["revision"], rows[2]["revision"]])
        self.assertEqual(checked, [row["revision"] + ":" + row["path"] for row in rows])
        rows[1]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "historical oracle hash differs"):
            exec(code, env)


if __name__ == "__main__":
    unittest.main()
