"""Run the architecture preflight shell with real Git inputs and its recorder."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/hepta-architecture-convergence.yml"
STEP = "      - name: Prospective merge identity regressions\n"


class ArchitecturePreflightTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="hepta-preflight-")
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.repo = self.directory / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Preflight regression")
        self.git("config", "user.email", "preflight@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        for path in (
            ".github/workflows/hepta-architecture-convergence.yml",
            "scripts/hepta_ci_exec.py",
            "scripts/hepta_ci_history.py",
            "scripts/hepta_ci_candidate.py",
            "scripts/hepta_ci_merge.py",
            "scripts/tests/test_hepta_ci_merge.py",
        ):
            target = self.repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, target)
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD")
        (self.repo / "source-input").write_text("queued source\n")
        self.git("add", ".")
        self.git("commit", "-qm", "source")
        self.source = self.git("rev-parse", "HEAD")
        self.source_tree = self.git("rev-parse", "HEAD^{tree}")
        workflow = WORKFLOW.read_text()
        self.assertLess(
            workflow.index(STEP), workflow.index("      - name: Bind tested identity")
        )
        block = workflow.split(STEP, 1)[1].split("      - name:", 1)[0]
        self.preamble, shell = block.split("        run: |\n", 1)
        self.shell = textwrap.dedent(shell)
        self.assertNotIn("continue-on-error", block)

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.repo, text=True, stderr=subprocess.PIPE
        ).strip()

    def execute(self, *, lane, step_binding=True, inherited=None):
        runner_temp = self.directory / lane
        runner_temp.mkdir()
        github_env = runner_temp / "github-env"
        github_env.write_text("UNCHANGED=original\n")
        env = {
            **os.environ,
            "SOURCE_SHA": self.source,
            "BASE_SHA": self.base,
            "RUNNER_TEMP": str(runner_temp),
            "GITHUB_ENV": str(github_env),
            "GH_TOKEN": "",
            "GIT_CONFIG_COUNT": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        env.pop("TESTED_SHA", None)
        env.pop("HEPTA_CI_LANE", None)
        env.update(inherited or {})
        if step_binding:
            env_block = self.preamble.split("        env:\n", 1)[1]
            for line in textwrap.dedent(env_block).splitlines():
                key, value = line.split(": ", 1)
                env[key] = value.replace("${{ env.SOURCE_SHA }}", self.source)
                self.assertNotIn("${{", env[key])
        result = subprocess.run(
            ["bash", "-c", self.shell],
            cwd=self.repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        record_path = (
            runner_temp / "hepta-command-records/prospective-merge-tests.json"
        )
        self.assertTrue(record_path.is_file(), result.stdout + result.stderr)
        record = json.loads(record_path.read_text())
        self.assertEqual(github_env.read_text(), "UNCHANGED=original\n")
        return result, record

    def test_both_matrix_preflights_execute_real_regressions_on_source_checkout(self):
        for lane in ("source-head", "base-merge"):
            with self.subTest(lane=lane):
                result, record = self.execute(lane=lane)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(record["status"], "passed")
                self.assertEqual(record["command_exit_code"], 0)
                self.assertGreaterEqual(record["observed_passed_tests"], 19)
                self.assertEqual(record["observed_failed_tests"], 0)
                self.assertEqual(record["lane"], "source-head")
                self.assertEqual(record["source_sha"], self.source)
                self.assertEqual(record["tested_sha"], self.source)
                self.assertEqual(record["before"], record["after"])
                self.assertEqual(record["before"]["tree"], self.source_tree)
                self.assertFalse(record["before"]["dirty"])

    def test_missing_preflight_binding_reproduces_ci_rejection_before_dispatch(self):
        result, record = self.execute(lane="missing-binding", step_binding=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(record["status"], "rejected")
        self.assertEqual(record["error"], "invalid tested_sha")
        self.assertIsNone(record["command_exit_code"])

    def test_wrong_source_checkout_still_rejects_before_dispatch(self):
        self.git("checkout", "-q", "--detach", self.base)
        result, record = self.execute(lane="wrong-checkout")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(record["status"], "rejected")
        self.assertIsNone(record["command_exit_code"])

    def test_dirty_source_checkout_still_rejects_before_dispatch(self):
        (self.repo / "source-input").write_text("uncommitted change\n")
        result, record = self.execute(lane="dirty-checkout")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(record["status"], "rejected")
        self.assertIsNone(record["command_exit_code"])

    def test_step_binding_does_not_inherit_or_publish_later_merge_identity(self):
        result, record = self.execute(
            lane="inherited-merge",
            inherited={"TESTED_SHA": "f" * 40, "HEPTA_CI_LANE": "base-merge"},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(record["tested_sha"], self.source)
        self.assertEqual(record["lane"], "source-head")


if __name__ == "__main__":
    unittest.main()
