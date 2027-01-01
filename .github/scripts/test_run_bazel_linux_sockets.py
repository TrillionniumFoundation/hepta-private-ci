"""Exercise the workflow's actual socket-root setup with a recording child."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]


class LinuxSocketWorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="bazel socket workflow ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.socket_root = self.root / "sockets"
        self.calls = self.root / "calls.json"
        self.allocations = self.root / "allocations.json"
        self.bash = shutil.which("bash")
        if os.name == "nt":
            git_bash = (
                Path(os.environ.get("ProgramFiles", "C:/Program Files"))
                / "Git/bin/bash.exe"
            )
            if git_bash.is_file():
                self.bash = str(git_bash)
        self.assertIsNotNone(self.bash, "Bash is required for workflow execution")
        workflow = (ROOT / ".github/workflows/bazel.yml").read_text()
        block = workflow.split("      - name: bazel test //...\n", 1)[1]
        block = block.split("\n      - ", 1)[0].split("        run: |\n", 1)[1]
        self.script = textwrap.dedent(block).replace("${{ matrix.os }}", "ubuntu-24.04")
        allocator = self.root / "allocate.py"
        allocator.write_text(
            "import json, os, sys\n"
            "from pathlib import Path\n"
            "Path(os.environ['ALLOCATIONS']).write_text(json.dumps(sys.argv[1:]))\n"
            "if os.environ.get('ALLOCATE_EXIT'):\n"
            "    raise SystemExit(int(os.environ['ALLOCATE_EXIT']))\n"
            "root = Path(os.environ['SOCKET_ROOT'])\n"
            "root.mkdir(mode=0o700)\n"
            "print(root.as_posix())\n"
        )
        # Intercept allocation inside this shell so fixtures stay in the test
        # directory while retaining the workflow's actual requested template.
        # Native Python under Git Bash would otherwise rewrite Linux arguments.
        # Disable that conversion only for the fixture's recording commands.
        python = shlex.quote(Path(sys.executable).as_posix())
        self.script = (
            f'mktemp() {{ MSYS2_ARG_CONV_EXCL="*" {python} '
            f'{shlex.quote(allocator.as_posix())} "$@"; }}\n' + self.script
        )
        recorder = self.root / "record.py"
        recorder.write_text(
            "import json, os, sys\n"
            "from pathlib import Path\n"
            "Path(os.environ['CALLS']).write_text(json.dumps({\n"
            "    'args': sys.argv[1:],\n"
            "    'root_exists': Path(os.environ['SOCKET_ROOT']).is_dir(),\n"
            "}))\n"
            "raise SystemExit(int(os.environ.get('CHILD_EXIT', '0')))\n"
        )
        wrapper = self.root / ".github/scripts/run-bazel-ci.sh"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text(
            "#!/usr/bin/env bash\n"
            "export MSYS2_ARG_CONV_EXCL='*'\n"
            f'exec {python} {shlex.quote(recorder.as_posix())} "$@"\n'
        )
        wrapper.chmod(0o755)

    def invoke(self, **overrides):
        return subprocess.run(
            [
                self.bash,
                "--noprofile",
                "--norc",
                "-e",
                "-o",
                "pipefail",
                "-c",
                self.script,
            ],
            cwd=self.root,
            env={
                **os.environ,
                "RUNNER_OS": "Linux",
                "GITHUB_SHA": "1" * 40,
                "SOCKET_ROOT": str(self.socket_root),
                "ALLOCATIONS": str(self.allocations),
                "CALLS": str(self.calls),
                "ALLOCATE_EXIT": "",
                "CHILD_EXIT": "0",
                **overrides,
            },
            text=True,
            capture_output=True,
            timeout=10,
        )

    def test_linux_owner_overrides_share_the_writable_root_and_cleanup(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        record = json.loads(self.calls.read_text())
        self.assertTrue(record["root_exists"])
        arguments = record["args"]
        root = self.socket_root.as_posix()
        self.assertIn(f"--test_env=CODEX_BAZEL_LINUX_SOCKET_TMPDIR={root}", arguments)
        self.assertIn(f"--test_env=HEPTA_NATIVE_CAPTURE_TEST_TMPDIR={root}", arguments)
        self.assertIn(f"--sandbox_writable_path={root}", arguments)
        self.assertEqual(
            json.loads(self.allocations.read_text()), ["-d", "/var/tmp/cbz.XXXXXX"]
        )
        self.assertFalse(self.socket_root.exists())

    def test_child_failure_is_preserved_after_socket_root_cleanup(self):
        result = self.invoke(CHILD_EXIT="37")
        self.assertEqual(result.returncode, 37, result.stderr)
        self.assertTrue(json.loads(self.calls.read_text())["root_exists"])
        self.assertFalse(self.socket_root.exists())

    def test_failed_allocation_never_dispatches_bazel(self):
        result = self.invoke(ALLOCATE_EXIT="73")
        self.assertEqual(result.returncode, 73, result.stderr)
        self.assertFalse(self.calls.exists())

    def test_macos_keeps_its_existing_root_and_concurrency(self):
        result = self.invoke(RUNNER_OS="macOS")
        self.assertEqual(result.returncode, 0, result.stderr)
        arguments = json.loads(self.calls.read_text())["args"]
        root = self.socket_root.as_posix()
        self.assertIn(f"--test_env=CODEX_BAZEL_MAC_TEST_TMPDIR={root}", arguments)
        self.assertIn("--local_test_jobs=4", arguments)
        self.assertFalse(
            any("CODEX_BAZEL_LINUX_SOCKET_TMPDIR=" in value for value in arguments)
        )
