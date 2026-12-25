#!/usr/bin/env python3
"""Exercise the real lock-check shell with a recording dependency resolver.

The resolver is a fixture, not a Bazel execution or dependency-security verdict.
"""

import json
import os
import shlex
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import test_run_bazel_ci as original


SCRIPT = Path(__file__).resolve().parents[2] / "scripts/check-module-bazel-lock.sh"


class BazelLockFailureIdentityTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="lock check source ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.script = self.root / "scripts/check-module-bazel-lock.sh"
        self.script.parent.mkdir()
        shutil.copyfile(SCRIPT, self.script)
        self.driver = self.root / ".github/scripts/run_bazel_with_buildbuddy.py"
        self.driver.parent.mkdir(parents=True)
        self.calls = self.root / "calls.txt"
        self.arguments = self.root / "arguments.txt"
        self.workdir = self.root / "caller directory"
        self.workdir.mkdir()
        git_bash = (
            Path(os.environ.get("ProgramFiles", "C:/Program Files"))
            / "Git/bin/bash.exe"
        )
        self.bash = (
            str(git_bash)
            if os.name == "nt" and git_bash.is_file()
            else shutil.which("bash")
        )
        self.assertIsNotNone(self.bash, "Bash is required for the real shell wrapper")

    def execute(self, status, diagnostic):
        self.driver.write_text(
            "#!/usr/bin/env bash\n"
            "set -eu\n"
            'root="$(cd "$(dirname "$0")/../.." && pwd)"\n'
            'printf "call\\n" >> "$root/calls.txt"\n'
            'printf "%s\\n" "$@" > "$root/arguments.txt"\n'
            'printf "resolver stdout\\n"\n'
            f"printf '%s\\n' {shlex.quote(diagnostic)} >&2\n"
            f"exit {status}\n",
            encoding="utf-8",
        )
        self.driver.chmod(0o755)
        result = subprocess.run(
            [self.bash, str(self.script)],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(self.calls.read_text().splitlines(), ["call"])
        self.assertEqual(
            self.arguments.read_text().splitlines(),
            ["mod", "deps", "--lockfile_mode=error"],
        )
        self.assertEqual(result.returncode, status)
        self.assertEqual(result.stdout, "resolver stdout\n")
        self.assertEqual(result.stderr, diagnostic + "\n")

    def test_success_retains_exact_resolver_call(self):
        self.execute(0, "resolver completed")

    def test_real_lock_drift_retains_original_diagnostic(self):
        self.execute(1, "ERROR: MODULE.bazel.lock is no longer up-to-date")

    def test_http_500_does_not_become_lock_drift(self):
        self.execute(
            37, "ERROR: toml2json download: GET returned 500 Internal Server Error"
        )

    def test_integrity_failure_does_not_become_lock_drift(self):
        self.execute(32, "ERROR: repository archive checksum mismatch")

    def test_configuration_failure_does_not_become_lock_drift(self):
        self.execute(2, "ERROR: invalid module extension configuration")

    def test_interrupt_status_is_not_relabelled_or_retried(self):
        self.execute(130, "dependency resolver interrupted")

    def test_success_does_not_depend_on_diagnostic_keywords(self):
        self.execute(
            0, "INFO: no lockfile update required; cached previous error cleared"
        )

    def test_missing_resolver_remains_execution_failure(self):
        result = subprocess.run(
            [self.bash, str(self.script)],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 127)
        self.assertNotIn("out of date", result.stdout + result.stderr)
        self.assertFalse(self.calls.exists())


ROOT = Path(__file__).resolve().parents[2]
PROBE = """import json
import os
import sys
from pathlib import Path

with Path(os.environ['BAZEL_PROBE_LOG']).open('a', encoding='utf-8') as output:
    output.write(json.dumps(sys.argv[1:]) + '\\n')
print(os.environ['LOCK_PROBE_STDOUT'])
print(os.environ['LOCK_PROBE_STDERR'], file=sys.stderr)
sys.exit(int(os.environ['LOCK_PROBE_EXIT']))
"""


class BazelLockCheckOutcomeTests(unittest.TestCase):
    setUp = original.RunBazelCiIntegrationTest.setUp

    def observe(self, code, diagnostic):
        (self.root / "probe.py").write_text(PROBE, encoding="utf-8")
        self.env.update(
            LOCK_PROBE_STDOUT="original dependency observation",
            LOCK_PROBE_STDERR=diagnostic,
            LOCK_PROBE_EXIT=str(code),
        )
        if os.name == "nt":
            # Exercise the actual Windows recipe with its native shell, not a
            # Python reimplementation. The private PATH selects only the probe.
            recipe = (ROOT / "justfile").read_text(encoding="utf-8")
            start = recipe.index("[windows]\nbazel-lock-check:\n")
            command = recipe[start:].splitlines()[2].strip()
            powershell = shutil.which("pwsh") or shutil.which("powershell")
            self.assertIsNotNone(powershell, "PowerShell is required on Windows")
            argv = [powershell, "-NoProfile", "-NonInteractive", "-Command", command]
            self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]
        else:
            argv = [self.bash, str(ROOT / "scripts/check-module-bazel-lock.sh")]
        result = subprocess.run(
            argv,
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        self.assertTrue(self.log.exists(), result.stdout + result.stderr)
        calls = [
            json.loads(line)
            for line in self.log.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(calls), 1, "a failed check must not be retried")
        args = calls[0]
        index = args.index("mod")
        self.assertEqual(args[index : index + 2], ["mod", "deps"])
        self.assertIn("--lockfile_mode=error", args)
        self.assertNotIn("--lockfile_mode=update", args)
        self.assertNotIn("--lockfile_mode=off", args)
        self.assertIn(self.env["LOCK_PROBE_STDOUT"], result.stdout)
        self.assertIn(diagnostic, result.stderr)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        if code:
            if os.name == "nt":
                self.assertIn("could not verify MODULE.bazel.lock", result.stderr)
            self.assertNotIn("MODULE.bazel.lock is out of date.", result.stderr)
            self.assertNotIn("MODULE.bazel.lock is out of date.", result.stdout)
        else:
            self.assertNotIn("could not verify", result.stdout + result.stderr)
        self.assertFalse((self.root / "MODULE.bazel.lock").exists())

    def test_success_keeps_original_observation(self):
        self.observe(0, "dependency evaluation completed")

    def test_download_failure_does_not_assert_lockfile_drift(self):
        self.observe(37, "ERROR: dependency download: GET returned 500")

    def test_lockfile_error_remains_a_failure_with_original_diagnostic(self):
        self.observe(48, "ERROR: lockfile is no longer up-to-date")

    def test_interruption_retains_original_status(self):
        self.observe(130, "dependency evaluation interrupted")

    def test_unclassified_error_is_not_promoted_or_relabelled(self):
        self.observe(2, "ERROR: invalid Bazel configuration")

    def test_ordinary_one_failure_remains_nonzero(self):
        self.observe(1, "ERROR: dependency checksum mismatch")


if __name__ == "__main__":
    unittest.main()
