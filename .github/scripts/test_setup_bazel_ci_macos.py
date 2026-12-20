#!/usr/bin/env python3
"""Run the actual macOS installer shell with a local, bounded download fixture."""

import hashlib
import os
import shutil
import subprocess
import textwrap
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ACTION = Path(__file__).resolve().parents[1] / "actions/setup-bazel-ci/action.yml"
ASSET_URL = (
    "https://github.com/bazelbuild/bazelisk/releases/download/"
    "v1.28.1/bazelisk-darwin-amd64"
)
ASSET_SHA256 = "023225736cea5dc88f2b0807d5b1af4eb0f69a4ed45e3994b2c18c263bc80e48"
ACTION_PIN = "bazel-contrib/setup-bazel@c5acdfb288317d0b5c0bbd7a396a3dc868bb0f86"
INSTALL_STEP = "Install verified Bazelisk (macOS Intel)"
FIXTURE_BYTES = b"normal bounded Bazelisk download fixture\n"
CURL_STUB = """#!/usr/bin/env bash
set -euo pipefail
printf '%s\\n' "$@" > "$CURL_ARGUMENTS"
output=""
while [ "$#" -gt 0 ]; do
  if [ "$1" = "--output" ]; then
    output="$2"
    shift 2
  else
    shift
  fi
done
if [ "$CURL_FAIL" = "1" ]; then
  exit 22
fi
test -n "$output"
cp "$CURL_FIXTURE" "$output"
"""


def action_step(name: str) -> str:
    marker = f"    - name: {name}\n"
    content = ACTION.read_text(encoding="utf-8")
    return content.split(marker, 1)[1].split("\n    - ", 1)[0]


def installer_script() -> str:
    return textwrap.dedent(action_step(INSTALL_STEP).split("      run: |\n", 1)[1])


class MacosBazeliskInstallerTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory(prefix="macos bazelisk ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.runner_temp = self.root / "runner temp"
        self.runner_temp.mkdir()
        self.tools = self.root / "tools"
        self.tools.mkdir()
        curl = self.tools / "curl"
        curl.write_text(CURL_STUB, encoding="utf-8")
        curl.chmod(0o755)
        self.asset = self.root / "download fixture"
        self.asset.write_bytes(FIXTURE_BYTES)
        self.path_file = self.root / "github path"
        self.arguments = self.root / "curl arguments"
        self.bash = shutil.which("bash")
        self.assertIsNotNone(self.bash, "Bash is required for the installer regression")
        self.env = dict(
            os.environ,
            PATH=str(self.tools) + os.pathsep + os.environ.get("PATH", ""),
            RUNNER_TEMP=str(self.runner_temp),
            GITHUB_PATH=str(self.path_file),
            CURL_FIXTURE=str(self.asset),
            CURL_ARGUMENTS=str(self.arguments),
            CURL_FAIL="0",
        )
        self.destination = self.runner_temp / "hepta-bazelisk-1.28.1"
        script = installer_script()
        self.assertEqual(script.count(ASSET_SHA256), 1)
        # Only the pinned digest is substituted so the shell can use a tiny fixture.
        # The real release asset and its unchanged production digest are audited separately.
        self.script = script.replace(
            ASSET_SHA256, hashlib.sha256(FIXTURE_BYTES).hexdigest()
        )

    def run_installer(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [self.bash, "-c", self.script],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def test_verified_download_is_installed_and_path_is_appended(self) -> None:
        self.path_file.write_text("existing path\n", encoding="utf-8")
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        binary = self.destination / "bazel"
        self.assertEqual(binary.read_bytes(), FIXTURE_BYTES)
        if os.name != "nt":
            self.assertTrue(binary.stat().st_mode & 0o111)
        self.assertEqual(
            self.path_file.read_text(encoding="utf-8").splitlines(),
            ["existing path", str(self.destination)],
        )
        self.assertEqual(
            sorted(path.name for path in self.destination.iterdir()), ["bazel"]
        )
        arguments = self.arguments.read_text(encoding="utf-8").splitlines()
        self.assertEqual(arguments[-1], ASSET_URL)
        self.assertIn("--proto", arguments)
        self.assertIn("--proto-redir", arguments)
        self.assertEqual(arguments.count("=https"), 2)
        self.assertEqual(arguments[arguments.index("--connect-timeout") + 1], "20")
        self.assertEqual(arguments[arguments.index("--max-time") + 1], "180")

    def test_checksum_failure_keeps_existing_binary_and_does_not_publish_path(
        self,
    ) -> None:
        self.destination.mkdir()
        binary = self.destination / "bazel"
        binary.write_bytes(b"previous verified binary\n")
        self.asset.write_bytes(b"different download fixture\n")
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(binary.read_bytes(), b"previous verified binary\n")
        self.assertFalse(self.path_file.exists())
        self.assertEqual(
            sorted(path.name for path in self.destination.iterdir()), ["bazel"]
        )

    def test_download_failure_cleans_temporary_file_without_publishing_path(
        self,
    ) -> None:
        self.env["CURL_FAIL"] = "1"
        result = self.run_installer()
        self.assertEqual(result.returncode, 22, result.stdout + result.stderr)
        self.assertFalse(self.path_file.exists())
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_platform_routes_preserve_pin_and_output_base(self) -> None:
        install = action_step(INSTALL_STEP)
        normal = action_step("Set up Bazel")
        macos = action_step("Configure Bazel caches (macOS Intel)")
        macos_condition = "if: runner.os == 'macOS' && runner.arch == 'X64'"
        self.assertIn(macos_condition, install)
        self.assertIn(macos_condition, macos)
        self.assertIn("if: runner.os != 'macOS' || runner.arch != 'X64'", normal)
        self.assertIn(ACTION_PIN, normal)
        self.assertIn(ACTION_PIN, macos)
        output_base = (
            "output-base: " + chr(36) + "{{ steps.setup_ci.outputs.bazel-output-base }}"
        )
        self.assertIn(output_base, normal)
        self.assertIn(output_base, macos)
        self.assertIn("bazelisk-version: 1.28.1", normal)
        self.assertNotIn("bazelisk-version:", macos)
        self.assertIn(ASSET_URL, installer_script())
        self.assertIn(ASSET_SHA256, installer_script())


if __name__ == "__main__":
    unittest.main()
