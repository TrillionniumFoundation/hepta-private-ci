#!/usr/bin/env python3
"""Exercise the shell and Python wrappers together with a recording Bazel process."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional


SCRIPTS = Path(__file__).resolve().parent
PROBE = """import json
import os
import sys
from pathlib import Path

raw_args = sys.argv[1:]
if os.environ.get('BAZEL_PROBE_TRANSPORT_LOG'):
    with Path(os.environ['BAZEL_PROBE_TRANSPORT_LOG']).open('a', encoding='utf-8') as output:
        output.write(json.dumps(raw_args) + '\\n')
if os.environ.get('BAZEL_PROBE_ARGV_LIMIT') and sum(len(arg.encode('utf-16-le')) // 2 + 3 for arg in raw_args) > int(os.environ['BAZEL_PROBE_ARGV_LIMIT']):
    print('recorded native command line exceeded the Windows argument limit')
    sys.exit(126)

patterns = next((arg for arg in raw_args if arg.startswith('--target_pattern_file=')), None)
if patterns:
    targets = Path(patterns.split('=', 1)[1]).read_text(encoding='utf-8').splitlines()
    sys.argv[1:] = [arg for arg in raw_args if arg != patterns] + ['--', *targets]

with Path(os.environ['BAZEL_PROBE_LOG']).open('a', encoding='utf-8') as output:
    output.write(json.dumps(sys.argv[1:]) + '\\n')
command = next(arg for arg in sys.argv[1:] if not arg.startswith('-'))
if command == 'info':
    if os.environ.get('BAZEL_PROBE_INFO_CRLF'):
        sys.stdout.buffer.write((os.environ['BAZEL_PROBE_TESTLOGS'] + '\\r\\n').encode())
    else:
        print(os.environ['BAZEL_PROBE_TESTLOGS'])
elif command == 'query':
    if os.environ.get('BAZEL_PROBE_QUERY_FILE'):
        sys.stdout.buffer.write(Path(os.environ['BAZEL_PROBE_QUERY_FILE']).read_bytes())
    elif os.environ.get('BAZEL_PROBE_QUERY_CRLF') == '1':
        sys.stdout.buffer.write(b'//codex-rs/fake:library\\r\\n')
    else:
        print('//codex-rs/fake:library')
elif '--config=buildbuddy-generic-rbe' in sys.argv[1:] and os.environ.get('BAZEL_PROBE_REMOTE_ERROR'):
    print(os.environ['BAZEL_PROBE_REMOTE_ERROR'])
    sys.exit(2)
elif command == 'build' and os.environ.get('BAZEL_PROBE_LOCAL_FAIL') == '1' and not os.environ.get('BUILDBUDDY_API_KEY'):
    print('error: local lint build failed')
    sys.exit(37)
elif os.environ.get('BAZEL_PROBE_TIMEOUT_LOG'):
    print('//fake:timed-out                 TIMEOUT in 60.0s')
    print('  ' + Path(os.environ['BAZEL_PROBE_TIMEOUT_LOG']).as_posix())
    sys.exit(3)
elif os.environ.get('BAZEL_PROBE_FAIL') == '1':
    print('ERROR: fake/BUILD.bazel:1:1: Linking //fake:target failed: (Exit 37)')
    print('error: linking with rust-lld failed: exit code: 37')
    print('  = note: rust-lld: warning: ignoring unknown argument')
    print('          rust-lld: error: undefined symbol: __stack_chk_fail')
    print('          >>> referenced by native-archive.o')
    print('FAIL: //fake:target')
    sys.exit(37)
"""


CAPABILITY_UNAVAILABLE = (
    "Error in download_and_extract: "
    "com.google.devtools.build.lib.remote.common.RemoteExecutionCapabilitiesException: "
    "io.grpc.StatusRuntimeException: UNAVAILABLE: "
    "there was an issue with your request - please contact support at "
    "https://buildbuddy.io/contact"
)


class RunBazelCiIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory(prefix="bazel wrapper ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.log = self.root / "arguments.jsonl"
        self.testlogs = self.root / "testlogs"
        target_log = self.testlogs / "fake" / "target" / "test.log"
        target_log.parent.mkdir(parents=True)
        target_log.write_bytes(b"actual failing test diagnostic\n")
        probe = self.root / "probe.py"
        probe.write_text(PROBE, encoding="utf-8")
        if os.name == "nt":
            executable = self.root / "bazel.cmd"
            executable.write_text(
                f'@"{sys.executable}" "{probe}" %*\n', encoding="utf-8"
            )
            git_bash = (
                Path(os.environ.get("ProgramFiles", "C:/Program Files"))
                / "Git/bin/bash.exe"
            )
            self.bash = str(git_bash) if git_bash.is_file() else shutil.which("bash")
        else:
            executable = self.root / "bazel"
            executable.write_text(
                f'#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(probe))} "$@"\n',
                encoding="utf-8",
            )
            executable.chmod(0o755)
            self.bash = shutil.which("bash")
        self.assertIsNotNone(self.bash, "Bash is required to exercise the CI wrapper")
        self.env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("BAZEL_", "BUILDBUDDY_", "CODEX_BAZEL_", "GITHUB_"))
        }
        self.env.update(
            RUNNER_OS="Windows",
            CODEX_BAZEL_BIN=str(executable),
            CODEX_BAZEL_WINDOWS_PATH=r"C:\Program Files\PowerShell\7;C:\Program Files\Git\bin",
            BAZEL_PROBE_LOG=str(self.log),
            BAZEL_PROBE_TESTLOGS=str(self.testlogs),
            BAZEL_REPO_CONTENTS_CACHE="job scoped cache",
            INCLUDE=r"C:\VS\include;C:\SDK\include",
            LIB=r"C:\VS\lib;C:\SDK\lib",
            LIBPATH=r"C:\VS\libpath",
            UniversalCRTSdkDir=r"C:\SDK\ucrt",
            VCToolsInstallDir=r"C:\VS\VC\Tools\MSVC\14.51.36231",
            WindowsSdkDir=r"C:\SDK",
        )

    def test_clippy_selects_test_binaries_for_the_build_mode(self) -> None:
        unit = "//codex-rs/fake:fake-unit-tests-bin"
        retrieval = (
            "//codex-rs/hepta-memory-retrieval:hepta-memory-retrieval-unit-tests-bin"
        )
        gnu_owner = "//codex-rs/hepta-memory-retrieval:hepta-memory-retrieval-hia-gnu-owner-tests-bin"
        other_package = "//codex-rs/fake:hepta-memory-retrieval-hia-gnu-owner-tests-bin"
        arg0 = "//codex-rs/arg0:arg0-unit-tests-bin"
        arg0_gnu_owner = "//codex-rs/arg0:arg0-hia-gnu-owner-tests"
        arg0_other_package = "//codex-rs/fake:arg0-hia-gnu-owner-tests"
        native = "//codex-rs/fake:fake-integration-test-bin"
        cross = "//codex-rs/fake:fake-integration-test-windows-cross-bin"
        unix_process = "//codex-rs/hepta-agentd:hepta-agentd-cognitive-product-qualification-test-bin"
        unix_capacity = (
            "//codex-rs/hepta-agentd:hepta-agentd-grant-capacity-qualification-test-bin"
        )
        matrix_crypto = "//codex-rs/hepta-matrix-sdk:hepta-matrix-sdk-crypto-migration-qualification-test"
        matrix_synapse = (
            "//codex-rs/hepta-matrix-sdk:hepta-matrix-sdk-synapse-qualification-test"
        )
        query_output = self.root / "clippy-query.txt"
        query_output.write_text(
            f"{unit}\n{retrieval}\n{gnu_owner}\n{other_package}\n"
            f"{arg0}\n{arg0_gnu_owner}\n{arg0_other_package}\n"
            f"{native}\n{cross}\n{unix_process}\n{unix_capacity}\n{matrix_crypto}\n{matrix_synapse}\n",
            encoding="utf-8",
        )
        script = SCRIPTS.parents[1] / "scripts/list-bazel-clippy-targets.sh"
        for runner_os, flags, integration in (
            ("Windows", [], [native]),
            ("Windows", ["--windows-cross-compile"], [cross]),
            (
                "Linux",
                [],
                [native, unix_process, unix_capacity, matrix_crypto, matrix_synapse],
            ),
            ("macOS", [], [native, unix_process, unix_capacity]),
        ):
            with self.subTest(runner_os=runner_os, flags=flags):
                result = subprocess.run(
                    [self.bash, str(script), *flags],
                    env={
                        **self.env,
                        "RUNNER_OS": runner_os,
                        "BAZEL_PROBE_QUERY_FILE": str(query_output),
                    },
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    result.stdout.splitlines(),
                    [
                        "//codex-rs/...",
                        "-//codex-rs/v8-poc:all",
                        unit,
                        retrieval,
                        other_package,
                        arg0,
                        arg0_other_package,
                        *integration,
                    ],
                )

    def test_windows_shards_require_a_complete_successful_target_query(self) -> None:
        workflow = (SCRIPTS.parent / "workflows/bazel.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: bazel test shard\n", 1)[1]
        body = step.split("\n      - name:", 1)[0].split("        run: |\n", 1)[1]
        lines = body.splitlines()
        self.assertTrue(
            all(not line or line.startswith("          ") for line in lines)
        )
        script = "\n".join(line[10:] if line else "" for line in lines) + "\n"
        workspace = self.root / "shard source"
        wrappers = workspace / ".github/scripts"
        wrappers.mkdir(parents=True)
        query = wrappers / "run-bazel-query-ci.sh"
        query.write_text(
            '#!/usr/bin/env bash\ncat "$SHARD_PROBE_QUERY_FILE"\nexit "$SHARD_PROBE_QUERY_STATUS"\n',
            encoding="utf-8",
            newline="\n",
        )
        invoke = wrappers / "run-bazel-ci.sh"
        invoke.write_text(
            '#!/usr/bin/env bash\nprintf \'%s\\0\' "$@" > "$SHARD_PROBE_ARGUMENTS"\n',
            encoding="utf-8",
            newline="\n",
        )
        query.chmod(0o755)
        invoke.chmod(0o755)
        roster = self.root / "query roster.txt"
        arguments = self.root / "shard arguments.nul"
        temporary = self.root / "query temporary"
        temporary.mkdir()
        labels = [f"//fake:target_{index:03d}" for index in reversed(range(64))]
        successful_targets = []
        for query_status, query_targets in (
            (37, labels[:17]),
            (37, []),
            (0, []),
            (0, labels),
        ):
            roster.write_text(
                "".join(label + "\n" for label in query_targets),
                encoding="utf-8",
                newline="\n",
            )
            for shard in range(1, 5):
                with self.subTest(
                    query_status=query_status, targets=len(query_targets), shard=shard
                ):
                    arguments.unlink(missing_ok=True)
                    result = subprocess.run(
                        [self.bash, "-c", script],
                        cwd=workspace,
                        env={
                            **self.env,
                            "BAZEL_TEST_SHARD": str(shard),
                            "BAZEL_TEST_SHARD_COUNT": "4",
                            "GITHUB_SHA": "f" * 40,
                            "SHARD_PROBE_QUERY_FILE": roster.as_posix(),
                            "SHARD_PROBE_QUERY_STATUS": str(query_status),
                            "SHARD_PROBE_ARGUMENTS": arguments.as_posix(),
                            "TMPDIR": temporary.as_posix(),
                            "MSYS2_ARG_CONV_EXCL": "*",
                        },
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=30,
                    )
                    if query_status or not query_targets:
                        self.assertEqual(
                            result.returncode,
                            query_status or 1,
                            result.stdout + result.stderr,
                        )
                        self.assertFalse(
                            arguments.exists(),
                            "An incomplete query must never start a test shard",
                        )
                    else:
                        self.assertEqual(
                            result.returncode, 0, result.stdout + result.stderr
                        )
                        args = (
                            arguments.read_bytes()
                            .decode("utf-8")
                            .rstrip("\0")
                            .split("\0")
                        )
                        separator = len(args) - 1 - args[::-1].index("--")
                        targets = args[separator + 1 :]
                        self.assertTrue(targets)
                        self.assertEqual(targets, sorted(targets))
                        successful_targets.extend(targets)
                    self.assertEqual(
                        list(temporary.iterdir()),
                        [],
                        "Query temporary files must be released",
                    )
        self.assertEqual(sorted(successful_targets), sorted(labels))

    def run_wrapper(
        self, *args: str, tool_directory: Optional[Path] = None
    ) -> tuple[subprocess.CompletedProcess[str], list[list[str]]]:
        command = [self.bash, str(SCRIPTS / "run-bazel-ci.sh"), *args]
        if tool_directory is not None:
            # Git/bin/bash.exe prepends Git's own tools to PATH at startup.
            # Install injected tools after that initialization, then execute
            # the real Bash so another launcher cannot reorder them again.
            command = [
                self.bash,
                "-c",
                'set -e; tools="$1"; shift; '
                "if command -v cygpath >/dev/null 2>&1; then "
                'tools="$(cygpath -u "$tools")"; fi; '
                'export PATH="$tools:$PATH"; exec "$BASH" "$@"',
                "bazel-failure-fixture",
                str(tool_directory),
                *command[1:],
            ]
        result = subprocess.run(
            command,
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertTrue(self.log.exists(), result.stdout + result.stderr)
        calls = [
            json.loads(line)
            for line in self.log.read_text(encoding="utf-8").splitlines()
        ]
        return result, calls

    def test_private_repository_uses_native_execution_and_same_targets(
        self,
    ) -> None:
        self.env.update(
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY="TrillionniumFoundation/hepta-private-ci",
            BUILDBUDDY_API_KEY="recording-probe-key",
            # These simulated Unix configurations still start in Git Bash on
            # Windows. Bazel labels are not paths for MSYS to convert.
            MSYS2_ARG_CONV_EXCL="//",
        )
        targets = ["//...", "-//codex-rs/v8-poc:v8-poc-unit-tests"]
        for runner, config in (
            ("macOS", "ci-macos-native"),
            ("Linux", "ci-linux-native"),
        ):
            with self.subTest(runner=runner):
                self.log.unlink(missing_ok=True)
                self.env["RUNNER_OS"] = runner
                result, calls = self.run_wrapper(
                    "--",
                    "test",
                    "--test_tag_filters=-argument-comment-lint",
                    "--",
                    *targets,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(len(calls), 1)
                args = calls[0]
                self.assertIn(f"--config={config}", args)
                self.assertIn("--config=buildbuddy-generic-native", args)
                self.assertNotIn("--config=buildbuddy-generic-rbe", args)
                self.assertNotIn("--jobs=128", args)
                self.assertIn("--jobs=HOST_CPUS", args)
                self.assertIn("--test_tag_filters=-argument-comment-lint", args)
                self.assertEqual(args[args.index("--") + 1 :], targets)

                self.log.unlink()
                result, calls = self.run_wrapper(
                    "--", "test", "--jobs=4", "--", *targets
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(len(calls), 1)
                self.assertIn("--jobs=4", calls[0])
                self.assertNotIn("--jobs=HOST_CPUS", calls[0])

    def test_private_native_failure_returns_once_without_retry(self) -> None:
        self.env.update(
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY="TrillionniumFoundation/hepta-private-ci",
            BUILDBUDDY_API_KEY="recording-probe-key",
            BAZEL_PROBE_FAIL="1",
            # RUNNER_OS is simulated; Git Bash still runs on Windows.
            # Preserve the literal Bazel label across its native boundary.
            MSYS2_ARG_CONV_EXCL="//",
        )
        for runner in ("Linux", "Windows"):
            with self.subTest(runner=runner):
                self.log.unlink(missing_ok=True)
                self.env["RUNNER_OS"] = runner
                result, calls = self.run_wrapper("--", "test", "--", "//fake:target")
                self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
                self.assertEqual(len(calls), 1)
                self.assertIn("--config=buildbuddy-generic-native", calls[0])
                self.assertEqual(
                    calls[0][calls[0].index("--") + 1 :], ["//fake:target"]
                )
                self.assertIn("undefined symbol: __stack_chk_fail", result.stdout)

    def test_private_native_action_cache_preserves_full_invocation(self) -> None:
        self.env.update(
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY="TrillionniumFoundation/hepta-private-ci",
            BUILDBUDDY_API_KEY="recording-probe-key",
            MSYS2_ARG_CONV_EXCL="//",
        )
        targets = ["//...", "-//codex-rs/v8-poc:v8-poc-unit-tests"]
        cache_path = str(self.root / "native action cache with spaces")
        for runner in ("Linux", "macOS"):
            with self.subTest(runner=runner):
                self.env["RUNNER_OS"] = runner
                self.env.pop("BAZEL_NATIVE_DISK_CACHE", None)
                self.log.unlink(missing_ok=True)
                baseline, baseline_calls = self.run_wrapper(
                    "--",
                    "test",
                    "--test_tag_filters=-argument-comment-lint",
                    "--",
                    *targets,
                )
                self.assertEqual(baseline.returncode, 0, baseline.stderr)
                self.log.unlink()
                self.env["BAZEL_NATIVE_DISK_CACHE"] = cache_path
                result, calls = self.run_wrapper(
                    "--",
                    "test",
                    "--test_tag_filters=-argument-comment-lint",
                    "--",
                    *targets,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(calls), 1)
                cache_argument = f"--disk_cache={cache_path}"
                self.assertEqual(calls[0].count(cache_argument), 1)
                self.assertLess(calls[0].index(cache_argument), calls[0].index("--"))
                self.assertEqual(
                    [arg for arg in calls[0] if arg != cache_argument],
                    baseline_calls[0],
                )

    def test_private_native_action_cache_honors_explicit_cache_choice(self) -> None:
        self.env.update(
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY="TrillionniumFoundation/hepta-private-ci",
            RUNNER_OS="Linux",
            BAZEL_NATIVE_DISK_CACHE="restored native cache",
        )
        for choice in (["--disk_cache="], ["--disk_cache", "caller cache"]):
            with self.subTest(choice=choice):
                self.log.unlink(missing_ok=True)
                result, calls = self.run_wrapper(
                    "--",
                    "test",
                    *choice,
                    "--",
                    "//fake:target",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(calls), 1)
                self.assertNotIn("--disk_cache=restored native cache", calls[0])
                start = calls[0].index(choice[0])
                self.assertEqual(calls[0][start : start + len(choice)], choice)

    def test_native_action_cache_does_not_change_other_execution_modes(self) -> None:
        self.env.update(BAZEL_NATIVE_DISK_CACHE="unexpected native cache")
        for runner, repository in (
            ("Windows", "TrillionniumFoundation/hepta-private-ci"),
            ("Linux", "openai/codex"),
        ):
            with self.subTest(runner=runner, repository=repository):
                self.log.unlink(missing_ok=True)
                self.env.update(RUNNER_OS=runner, GITHUB_REPOSITORY=repository)
                result, calls = self.run_wrapper(
                    "--",
                    "test",
                    "--",
                    "//fake:target",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse(
                    any(arg.startswith("--disk_cache") for arg in calls[0]),
                    calls[0],
                )

    def test_cached_native_test_failure_is_returned_once(self) -> None:
        self.env.update(
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY="TrillionniumFoundation/hepta-private-ci",
            RUNNER_OS="Linux",
            BAZEL_NATIVE_DISK_CACHE="restored native cache",
            BAZEL_PROBE_FAIL="1",
            # RUNNER_OS is simulated; preserve labels in the actual Git Bash host.
            MSYS2_ARG_CONV_EXCL="//",
        )
        result, calls = self.run_wrapper("--", "test", "--", "//fake:target")
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertEqual(len(calls), 1)
        self.assertIn("--disk_cache=restored native cache", calls[0])
        self.assertEqual(calls[0][calls[0].index("--") + 1 :], ["//fake:target"])

    def test_keyless_cross_uses_msvc_exec_and_gnullvm_target(self) -> None:
        result, calls = self.run_wrapper(
            "--windows-cross-compile",
            "--",
            "build",
            "--config=clippy",
            "--",
            "//fake:target",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls), 1)
        args = calls[0]
        self.assertIn("--host_platform=//:local_windows_msvc", args)
        self.assertIn("--platforms=//:windows_x86_64_gnullvm", args)
        self.assertIn("--extra_toolchains=//:local_windows_msvc_cc_toolchain", args)
        self.assertIn("--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0", args)
        self.assertIn("--jobs=8", args)
        self.assertIn(f"--test_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}", args)
        self.assertNotIn("--config=ci-windows-cross", args)
        self.assertNotIn("--platforms=//:windows_x86_64_msvc", args)
        self.assertFalse(any("remote_header" in arg for arg in args))
        self.assertLess(
            args.index("--config=ci-windows"),
            args.index("--repo_contents_cache=job scoped cache"),
        )
        self.assertEqual(args[args.index("--") + 1 :], ["//fake:target"])

    def test_macos_remote_release_build_limits_jobs_without_changing_targets(
        self,
    ) -> None:
        self.env.update(RUNNER_OS="macOS", BUILDBUDDY_API_KEY="recording-probe-key")
        targets = ["//codex-rs/fake:release", "//codex-rs/other:release"]
        for override, expected in (([], "--jobs=128"), (["--jobs=16"], "--jobs=16")):
            with self.subTest(override=override):
                self.log.unlink(missing_ok=True)
                result, calls = self.run_wrapper(
                    "--",
                    "build",
                    "--compilation_mode=fastbuild",
                    *override,
                    "--",
                    *targets,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(len(calls), 1)
                args = calls[0]
                self.assertEqual(
                    [arg for arg in args if arg.startswith("--jobs=")], [expected]
                )
                if not override:
                    self.assertLess(
                        args.index("--config=ci-macos"), args.index(expected)
                    )
                self.assertIn("--compilation_mode=fastbuild", args)
                self.assertEqual(args[args.index("--") + 1 :], targets)

    def test_large_windows_build_preserves_all_targets_without_a_large_native_command(
        self,
    ) -> None:
        targets = [
            f"//long_package_{index:04d}/native_component:clippy_target"
            for index in range(900)
        ]
        targets.extend(["-//excluded:target", "//路径 with spaces:target"])
        arguments = ["--", "build", "--config=clippy", "--", *targets]
        invocation = self.root / "ci-arguments.nul"
        invocation.write_bytes(
            b"\0".join(arg.encode("utf-8") for arg in arguments) + b"\0"
        )
        driver = self.root / "driver.sh"
        driver.write_text(
            "if type mapfile >/dev/null 2>&1; then enable -n mapfile; fi\n"
            "ci_args=()\n"
            'while IFS= read -r -d "" ci_arg; do ci_args+=("$ci_arg"); done < "$1"\n'
            'source "$2" "${ci_args[@]}"\n',
            encoding="utf-8",
        )
        physical = self.root / "physical-arguments.jsonl"
        self.env.update(
            BAZEL_PROBE_TRANSPORT_LOG=str(physical),
            BAZEL_PROBE_ARGV_LIMIT="32767",
        )
        result = subprocess.run(
            [self.bash, str(driver), str(invocation), str(SCRIPTS / "run-bazel-ci.sh")],
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = [
            json.loads(line)
            for line in self.log.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(calls[0][calls[0].index("--") + 1 :], targets)
        self.assertIn("--config=clippy", calls[0])
        native_args = json.loads(physical.read_text(encoding="utf-8").splitlines()[0])
        self.assertLess(
            sum(len(arg.encode("utf-16-le")) // 2 + 3 for arg in native_args), 32767
        )
        pattern_file = next(
            arg.split("=", 1)[1]
            for arg in native_args
            if arg.startswith("--target_pattern_file=")
        )
        self.assertFalse(
            Path(pattern_file).exists(), "retired Bazel must release its target file"
        )

    def test_windows_target_files_preserve_test_and_coverage_failures(self) -> None:
        self.env["BAZEL_PROBE_FAIL"] = "1"
        physical = self.root / "physical-arguments.jsonl"
        self.env["BAZEL_PROBE_TRANSPORT_LOG"] = str(physical)
        targets = ["//fake:target", "-//excluded:target", "//路径 with spaces:target"]
        for command in ("test", "coverage"):
            with self.subTest(command=command):
                if self.log.exists():
                    self.log.unlink()
                if physical.exists():
                    physical.unlink()
                result, calls = self.run_wrapper(
                    "--", command, "--keep_going", "--", *targets
                )
                self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
                self.assertIn(command, calls[0])
                self.assertIn("--keep_going", calls[0])
                self.assertEqual(calls[0][calls[0].index("--") + 1 :], targets)
                native_args = json.loads(
                    physical.read_text(encoding="utf-8").splitlines()[0]
                )
                pattern_file = next(
                    arg.split("=", 1)[1]
                    for arg in native_args
                    if arg.startswith("--target_pattern_file=")
                )
                self.assertFalse(
                    Path(pattern_file).exists(),
                    "failed Bazel must release its target file",
                )

    def test_native_windows_preserves_explicit_host_platform(self) -> None:
        platform = "//:custom_windows_host"
        for override in (
            (f"--host_platform={platform}",),
            ("--host_platform", platform),
        ):
            with self.subTest(override=override):
                self.log.unlink(missing_ok=True)
                result, calls = self.run_wrapper(
                    "--windows-msvc-host-platform",
                    "--",
                    "build",
                    *override,
                    "--",
                    "//fake:target",
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(len(calls), 1)
                args = calls[0]
                offset = args.index(override[0])
                self.assertEqual(args[offset : offset + len(override)], list(override))
                self.assertNotIn("--host_platform=//:local_windows_msvc", args)
                self.assertEqual(args[args.index("--") + 1 :], ["//fake:target"])

    def test_native_windows_forwards_required_msvc_environment(self) -> None:
        result, calls = self.run_wrapper(
            "--windows-msvc-host-platform",
            "--",
            "build",
            "--",
            "//fake:target",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls), 1)
        args = calls[0]
        for name in (
            "INCLUDE",
            "LIB",
            "LIBPATH",
            "UniversalCRTSdkDir",
            "VCToolsInstallDir",
            "WindowsSdkDir",
        ):
            self.assertIn(f"--action_env={name}", args)
            self.assertIn(f"--host_action_env={name}", args)
        self.assertIn(f"--action_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}", args)
        self.assertIn(
            f"--host_action_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}", args
        )
        self.assertFalse(
            any(arg == "--incompatible_strict_action_env=0" for arg in args)
        )

    def test_native_windows_rejects_missing_required_msvc_environment(self) -> None:
        del self.env["LIB"]
        result = subprocess.run(
            [
                self.bash,
                str(SCRIPTS / "run-bazel-ci.sh"),
                "--windows-msvc-host-platform",
                "--",
                "build",
                "--",
                "//fake:target",
            ],
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(
            "Missing required native Windows toolchain environment: LIB",
            result.stderr,
        )
        self.assertFalse(
            self.log.exists(),
            "Bazel must not run without the MSVC library environment",
        )

    def test_windows_argument_lint_uses_the_shared_split_abi_wrapper(self) -> None:
        self.env["BAZEL_PROBE_QUERY_CRLF"] = "1"
        result = self.run_argument_lint()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = [
            json.loads(line)
            for line in self.log.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(calls), 2)
        query, build = calls
        self.assertIn("query", query)
        self.assertNotIn("--host_platform=//:local_windows_msvc", query)
        self.assertIn("build", build)
        self.assertIn("--config=argument-comment-lint", build)
        self.assertIn("--host_platform=//:local_windows_msvc", build)
        self.assertIn("--platforms=//:windows_x86_64_gnullvm", build)
        self.assertNotIn("--platforms=//:local_windows", build)
        self.assertIn("--skip_incompatible_explicit_targets", build)
        self.assertEqual(build[build.index("--") + 1 :], ["//codex-rs/fake:library"])

    def run_argument_lint(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                self.bash,
                str(SCRIPTS / "run-argument-comment-lint-bazel.sh"),
                "--config=argument-comment-lint",
                "--platforms=//:local_windows",
                *args,
            ],
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_windows_argument_lint_preserves_the_entire_large_crlf_query_roster(
        self,
    ) -> None:
        targets = [
            f"//long_package_{index:04d}/native_component:library"
            for index in range(900)
        ]
        targets.append("//路径:library")
        roster = self.root / "query labels.txt"
        roster.write_bytes(("\r\n".join(targets) + "\r\n").encode("utf-8"))
        physical = self.root / "physical-arguments.jsonl"
        self.env.update(
            BAZEL_PROBE_QUERY_FILE=str(roster),
            BAZEL_PROBE_TRANSPORT_LOG=str(physical),
            BAZEL_PROBE_ARGV_LIMIT="32767",
        )
        result = self.run_argument_lint()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = [
            json.loads(line)
            for line in self.log.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(calls), 2)
        build = calls[1]
        self.assertEqual(build[build.index("--") + 1 :], targets)
        native_args = json.loads(physical.read_text(encoding="utf-8").splitlines()[1])
        pattern_file = next(
            arg.split("=", 1)[1]
            for arg in native_args
            if arg.startswith("--target_pattern_file=")
        )
        self.assertFalse(Path(pattern_file).exists())

    def configure_private_lint(self, error: str) -> None:
        self.env.update(
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY="TrillionniumFoundation/hepta-private-ci",
            BUILDBUDDY_API_KEY="test-only-token",
            BAZEL_PROBE_REMOTE_ERROR=error,
        )

    def lint_calls(self) -> list[list[str]]:
        return [
            json.loads(line)
            for line in self.log.read_text(encoding="utf-8").splitlines()
        ]

    def test_windows_argument_lint_capability_outage_uses_complete_native_build(
        self,
    ) -> None:
        self.configure_private_lint(CAPABILITY_UNAVAILABLE)
        targets = [
            f"//long_package_{index:04d}/native_component:library"
            for index in range(900)
        ]
        targets.append("//路径:library")
        roster = self.root / "query labels.txt"
        roster.write_bytes(("\r\n".join(targets) + "\r\n").encode("utf-8"))
        self.env.update(
            BAZEL_PROBE_QUERY_FILE=str(roster),
            BAZEL_PROBE_ARGV_LIMIT="32767",
        )
        result = self.run_argument_lint(
            "--keep_going", "--build_metadata=COMMIT_SHA=fixed"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.lint_calls()
        self.assertEqual(len(calls), 3)
        query, remote, local = calls
        self.assertIn("query", query)
        self.assertIn("--config=buildbuddy-generic-rbe", remote)
        self.assertIn("--host_platform=//:rbe", remote)
        for args in (remote, local):
            for flag in (
                "build",
                "--config=argument-comment-lint",
                "--keep_going",
                "--build_metadata=COMMIT_SHA=fixed",
                "--skip_incompatible_explicit_targets",
            ):
                self.assertIn(flag, args)
            self.assertEqual(args[args.index("--") + 1 :], targets)
        for flag in (
            "--config=ci-windows",
            "--host_platform=//:local_windows_msvc",
            "--platforms=//:windows_x86_64_gnullvm",
            "--extra_execution_platforms=//:windows_x86_64_msvc",
            "--extra_toolchains=//:windows_gnullvm_tests_on_msvc_host_toolchain",
            "--extra_toolchains=//:local_windows_msvc_cc_toolchain",
            "--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0",
        ):
            self.assertIn(flag, local)
        for name in (
            "INCLUDE",
            "LIB",
            "LIBPATH",
            "UniversalCRTSdkDir",
            "VCToolsInstallDir",
            "WindowsSdkDir",
        ):
            self.assertIn(f"--action_env={name}", local)
            self.assertIn(f"--host_action_env={name}", local)
        self.assertIn(
            f"--action_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}", local
        )
        self.assertIn(
            f"--host_action_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}", local
        )
        for flag in (
            "--config=buildbuddy-generic-rbe",
            "--config=ci-windows-cross",
            "--host_platform=//:rbe",
            "--shell_executable=/bin/bash",
            "--action_env=PATH=/usr/bin:/bin",
            "--host_action_env=PATH=/usr/bin:/bin",
        ):
            self.assertNotIn(flag, local)
        self.assertFalse(any(arg.startswith("--remote_header=") for arg in local))
        output = result.stdout + result.stderr
        self.assertIn(CAPABILITY_UNAVAILABLE, output)
        self.assertEqual(
            output.count("running the complete Windows lint build locally once"), 1
        )

    def test_windows_argument_lint_does_not_retry_other_or_mixed_failures(self) -> None:
        for error in (
            "ERROR: repository download failed",
            "UNAVAILABLE: please contact https://buildbuddy.io/contact",
            "RemoteExecutionCapabilitiesException: INTERNAL: https://buildbuddy.io/contact",
            "RemoteExecutionCapabilitiesException: UNAVAILABLE: another service",
            CAPABILITY_UNAVAILABLE + "\nerror[E0308]: mismatched types",
            CAPABILITY_UNAVAILABLE
            + "\nERROR: fake/BUILD.bazel:1:1: Compiling //fake:target failed: (Exit 2)",
        ):
            with self.subTest(error=error):
                self.log.unlink(missing_ok=True)
                self.configure_private_lint(error)
                result = self.run_argument_lint()
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertEqual(len(self.lint_calls()), 2)
                self.assertIn(error, result.stdout + result.stderr)
                self.assertNotIn(
                    "running the complete Windows lint build locally once",
                    result.stdout,
                )

    def test_windows_argument_lint_native_failure_is_not_retried_or_hidden(
        self,
    ) -> None:
        self.configure_private_lint(CAPABILITY_UNAVAILABLE)
        self.env["BAZEL_PROBE_LOCAL_FAIL"] = "1"
        result = self.run_argument_lint()
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertEqual(len(self.lint_calls()), 3)
        self.assertIn(CAPABILITY_UNAVAILABLE, result.stdout + result.stderr)
        self.assertIn("error: local lint build failed", result.stdout + result.stderr)

    def test_windows_argument_lint_preserves_explicit_caller_policies(self) -> None:
        for option in (
            "--platforms=//:custom-target",
            "--config=remote",
            "--remote_executor=grpcs://example.invalid",
            "--bazelrc=explicit.bazelrc",
            "--spawn_strategy=remote",
        ):
            with self.subTest(option=option):
                self.log.unlink(missing_ok=True)
                self.configure_private_lint(CAPABILITY_UNAVAILABLE)
                result = self.run_argument_lint(option)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                calls = self.lint_calls()
                self.assertEqual(len(calls), 2)
                self.assertIn(option, calls[-1])

    def test_windows_argument_lint_fallback_is_private_ci_caller_only(self) -> None:
        for changes in (
            {"GITHUB_REPOSITORY": "other/repository"},
            {"GITHUB_ACTIONS": "false"},
        ):
            with self.subTest(changes=changes):
                self.log.unlink(missing_ok=True)
                self.configure_private_lint(CAPABILITY_UNAVAILABLE)
                self.env.update(changes)
                result = self.run_argument_lint()
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertEqual(len(self.lint_calls()), 2)

    def test_windows_argument_lint_remote_success_is_not_repeated(self) -> None:
        self.configure_private_lint("")
        result = self.run_argument_lint()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        calls = self.lint_calls()
        self.assertEqual(len(calls), 2)
        self.assertIn("--config=buildbuddy-generic-rbe", calls[-1])

    def test_authenticated_cross_keeps_linux_build_actions_and_windows_tests(
        self,
    ) -> None:
        self.env["BUILDBUDDY_API_KEY"] = "test-only-token"
        result, calls = self.run_wrapper(
            "--windows-cross-compile", "--", "build", "--", "//fake:target"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        args = calls[0]
        self.assertIn("--config=buildbuddy-generic-rbe", args)
        self.assertIn("--config=ci-windows-cross", args)
        self.assertIn("--host_platform=//:rbe", args)
        self.assertIn("--action_env=PATH=/usr/bin:/bin", args)
        self.assertIn(f"--test_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}", args)
        self.assertNotIn("--host_platform=//:local_windows", args)
        self.assertNotIn("--jobs=8", args)

    def test_timeout_uses_the_log_path_in_the_bazel_result_summary(self) -> None:
        test_log = self.root / "explicit test logs" / "fake" / "timed-out" / "test.log"
        test_log.parent.mkdir(parents=True)
        test_log.write_text("timeout diagnostic from the test\n", encoding="utf-8")
        self.env["BAZEL_PROBE_TIMEOUT_LOG"] = str(test_log)
        self.env["BAZEL_PROBE_TESTLOGS"] = str(self.root / "explicit test logs")
        artifacts = self.root / "execution logs"
        artifacts.mkdir()
        self.env["CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR"] = str(artifacts)

        result, _ = self.run_wrapper(
            "--print-failed-test-logs", "--", "test", "--", "//fake:timed-out"
        )

        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn("Bazel test log tail for //fake:timed-out", result.stdout)
        self.assertIn("timeout diagnostic from the test", result.stdout)
        (manifest_path,) = artifacts.glob("failed-tests-*/manifest.json")
        manifest = json.loads(manifest_path.read_text())
        record = manifest["targets"][0]["files"][0]
        self.assertEqual(
            (manifest_path.parent / record["saved_as"]).read_bytes(),
            test_log.read_bytes(),
        )

    def test_failure_retains_logs_in_existing_artifact_without_changing_status(
        self,
    ) -> None:
        artifacts = self.root / "execution logs"
        artifacts.mkdir()
        self.env.update(
            BAZEL_PROBE_FAIL="1",
            BAZEL_PROBE_INFO_CRLF="1",
            CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR=str(artifacts),
        )
        result, _ = self.run_wrapper(
            "--print-failed-test-logs", "--", "test", "--", "//fake:target"
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertIn("actual failing test diagnostic", result.stdout)
        (manifest_path,) = artifacts.glob("failed-tests-*/manifest.json")
        manifest = json.loads(manifest_path.read_text())
        (entry,) = manifest["targets"]
        self.assertEqual(entry["label"], "//fake:target")
        log, xml = entry["files"]
        self.assertEqual(
            (manifest_path.parent / log["saved_as"]).read_bytes(),
            b"actual failing test diagnostic\n",
        )
        self.assertEqual(xml["status"], "missing")
        self.assertFalse(manifest["complete_requested_test_logs"])

    def test_artifact_error_preserves_original_failure_and_console_diagnostics(
        self,
    ) -> None:
        invalid_output = self.root / "not a directory"
        invalid_output.write_text("existing file", encoding="utf-8")
        self.env.update(
            BAZEL_PROBE_FAIL="1",
            CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR=str(invalid_output),
        )
        result, _ = self.run_wrapper(
            "--print-failed-test-logs", "--", "test", "--", "//fake:target"
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertIn("actual failing test diagnostic", result.stdout)
        self.assertIn("Failed to retain Bazel test log artifacts", result.stdout)
        self.assertEqual(invalid_output.read_text(), "existing file")

    def test_failure_preserves_status_linker_diagnostics_and_test_log_configuration(
        self,
    ) -> None:
        self.env["BAZEL_PROBE_FAIL"] = "1"
        result, calls = self.run_wrapper(
            "--windows-cross-compile",
            "--print-failed-action-summary",
            "--print-failed-test-logs",
            "--",
            "test",
            "--platforms=//:custom-target",
            "--",
            "//fake:target",
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertEqual(len(calls), 2)
        build, info = calls
        for flag in (
            "--config=ci-windows",
            "--host_platform=//:local_windows_msvc",
            "--platforms=//:custom-target",
        ):
            self.assertIn(flag, build)
            self.assertIn(flag, info)
        self.assertIn("info", info)
        self.assertNotIn("--jobs=8", info)
        self.assertFalse(any(arg.startswith("--test_env=") for arg in info))
        summary = result.stdout.split("Bazel failed action diagnostics:", 1)[1]
        self.assertIn("undefined symbol: __stack_chk_fail", summary)
        self.assertIn(">>> referenced by native-archive.o", summary)
        self.assertIn("actual failing test diagnostic", result.stdout)


if __name__ == "__main__":
    unittest.main()
