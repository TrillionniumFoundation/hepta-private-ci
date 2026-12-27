#!/usr/bin/env python3
"""Exercise the shell and Python wrappers together with a recording Bazel process."""

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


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
if command not in ('info', 'query') and os.environ.get('BAZEL_PROBE_SUMMARY_FILE'):
    sys.stdout.buffer.write(Path(os.environ['BAZEL_PROBE_SUMMARY_FILE']).read_bytes())
    sys.stdout.flush()
if command == 'info':
    print(os.environ['BAZEL_PROBE_TESTLOGS'])
elif command == 'query':
    if os.environ.get('BAZEL_PROBE_QUERY_FILE'):
        sys.stdout.buffer.write(Path(os.environ['BAZEL_PROBE_QUERY_FILE']).read_bytes())
    elif os.environ.get('BAZEL_PROBE_QUERY_CRLF') == '1':
        sys.stdout.buffer.write(b'//codex-rs/fake:library\\r\\n')
    else:
        print('//codex-rs/fake:library')
elif command == 'cquery':
    sys.stdout.buffer.write(Path(os.environ['BAZEL_PROBE_CQUERY_FILE']).read_bytes())
elif os.environ.get('BUILDBUDDY_API_KEY') and os.environ.get('BAZEL_PROBE_REMOTE_ERROR'):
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
    if '//other:target' in sys.argv[1:]:
        print('FAIL: //other:target')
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

    def test_authenticated_native_windows_keeps_cache_and_matching_c_toolchain(
        self,
    ) -> None:
        self.env["BUILDBUDDY_API_KEY"] = "test-token"
        result, calls = self.run_wrapper(
            "--windows-msvc-host-platform",
            "--",
            "test",
            "--platforms=//:windows_x86_64_msvc",
            "--",
            "//fake:target",
            "//fake:other",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls), 1)
        args = calls[0]
        self.assertIn("--config=buildbuddy-generic", args)
        self.assertIn("--remote_header=x-buildbuddy-api-key=test-token", args)
        self.assertIn("--host_platform=//:local_windows_msvc", args)
        self.assertIn("--platforms=//:windows_x86_64_msvc", args)
        self.assertIn("--extra_toolchains=//:local_windows_msvc_cc_toolchain", args)
        self.assertIn("--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0", args)
        self.assertFalse(any(arg.endswith("-rbe") for arg in args))
        self.assertEqual(
            args[args.index("--") + 1 :], ["//fake:target", "//fake:other"]
        )

    def test_clippy_selects_test_binaries_for_the_build_mode(self) -> None:
        unit = "//codex-rs/fake:fake-unit-tests-bin"
        native = "//codex-rs/fake:fake-integration-test-bin"
        cross = "//codex-rs/fake:fake-integration-test-windows-cross-bin"
        unix_process = "//codex-rs/hepta-agentd:hepta-agentd-cognitive-product-qualification-test-bin"
        unix_control = "//codex-rs/hepta-supervisor:hepta-supervisor-control-plane-qualification-test-bin"
        unix_caller = "//codex-rs/hepta-supervisor:hepta-supervisor-production-caller-feature-test-bin"
        compatible_supervisor = (
            "//codex-rs/hepta-supervisor:hepta-supervisor-qualification-unit-tests-bin"
        )
        query_output = self.root / "clippy-query.txt"
        query_output.write_text(
            f"{unit}\n{native}\n{cross}\n{unix_process}\n"
            f"{unix_control}\n{unix_caller}\n{compatible_supervisor}\n",
            encoding="utf-8",
        )
        configured_query_output = self.root / "clippy-configured-query.txt"
        script = SCRIPTS.parents[1] / "scripts/list-bazel-clippy-targets.sh"
        for runner_os, flags, integration in (
            ("Windows", [], [native, compatible_supervisor]),
            ("Windows", ["--windows-cross-compile"], [cross, compatible_supervisor]),
            (
                "Linux",
                [],
                [
                    native,
                    unix_process,
                    unix_control,
                    unix_caller,
                    compatible_supervisor,
                ],
            ),
            (
                "macOS",
                [],
                [
                    native,
                    unix_process,
                    unix_control,
                    unix_caller,
                    compatible_supervisor,
                ],
            ),
        ):
            with self.subTest(runner_os=runner_os, flags=flags):
                compatible = {unit, *integration}
                configured_query_output.write_text(
                    "".join(
                        ("compatible" if label in compatible else "incompatible")
                        + "\t"
                        + label
                        + "\n"
                        for label in query_output.read_text(
                            encoding="utf-8"
                        ).splitlines()
                    ),
                    encoding="utf-8",
                )
                result = subprocess.run(
                    [self.bash, str(script), *flags],
                    env={
                        **self.env,
                        "RUNNER_OS": runner_os,
                        "BAZEL_PROBE_QUERY_FILE": str(query_output),
                        "BAZEL_PROBE_CQUERY_FILE": str(configured_query_output),
                    },
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    result.stdout.splitlines(),
                    ["//codex-rs/...", "-//codex-rs/v8-poc:all", *sorted(compatible)],
                )

    def run_wrapper(
        self, *args: str
    ) -> tuple[subprocess.CompletedProcess[str], list[list[str]]]:
        result = subprocess.run(
            [self.bash, str(SCRIPTS / "run-bazel-ci.sh"), *args],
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

    def run_python_wrapper(
        self, *args: str
    ) -> tuple[subprocess.CompletedProcess[str], list[str]]:
        self.log.unlink(missing_ok=True)
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "run_bazel_with_buildbuddy.py"), *args],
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
        self.assertEqual(len(calls), 1)
        return result, calls[0]

    def test_keyless_unix_shell_keeps_ci_policy_and_child_failure(self) -> None:
        for runner_os, config in (("Linux", "ci-bazel"), ("macOS", "ci-macos")):
            with self.subTest(runner_os=runner_os):
                self.log.unlink(missing_ok=True)
                self.env.update(
                    RUNNER_OS=runner_os, GITHUB_ACTIONS="true", BAZEL_PROBE_FAIL="1"
                )
                if os.name == "nt":
                    # This Unix simulation must bypass Git Bash's path conversion.
                    self.env["MSYS2_ARG_CONV_EXCL"] = "*"
                result, calls = self.run_wrapper(
                    "--remote-download-toplevel",
                    "--",
                    "build",
                    "--config=clippy",
                    "--",
                    "//fake:target",
                    "-//fake:excluded",
                )
                self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
                self.assertEqual(
                    calls,
                    [
                        [
                            "--noexperimental_remote_repo_contents_cache",
                            "build",
                            "--config=clippy",
                            f"--config={config}",
                            "--remote_download_toplevel",
                            "--repo_contents_cache=job scoped cache",
                            "--",
                            "//fake:target",
                            "-//fake:excluded",
                        ]
                    ],
                )

    def test_keyless_unix_policy_preserves_later_options_and_run_payload(self) -> None:
        for runner_os, requested, resolved in (
            ("Linux", "ci-linux", "ci-bazel"),
            ("macOS", "ci-macos", "ci-macos"),
            ("Linux", "ci-v8", "ci-v8"),
        ):
            with self.subTest(config=requested):
                self.env.update(
                    RUNNER_OS=runner_os, GITHUB_ACTIONS="true", BAZEL_PROBE_FAIL="1"
                )
                payload = ["--config=ci-linux", "spaced program argument"]
                result, call = self.run_python_wrapper(
                    "run",
                    "--disk_cache=earlier cache",
                    f"--config={requested}",
                    "--disk_cache=later cache",
                    "--@rules_rust//rust/settings:extra_rustc_flag=-Cdebuginfo=1",
                    "//fake:tool",
                    "--",
                    *payload,
                )
                self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
                self.assertEqual(
                    call,
                    [
                        "--noexperimental_remote_repo_contents_cache",
                        "run",
                        "--disk_cache=earlier cache",
                        f"--config={resolved}",
                        "--disk_cache=later cache",
                        "--@rules_rust//rust/settings:extra_rustc_flag=-Cdebuginfo=1",
                        "//fake:tool",
                        "--repo_contents_cache=job scoped cache",
                        "--",
                        *payload,
                    ],
                )

    def test_keyless_unix_info_keeps_ci_but_queries_do_not_gain_build_flags(
        self,
    ) -> None:
        self.env.update(RUNNER_OS="Linux", GITHUB_ACTIONS="true")
        cquery_output = self.root / "policy-cquery.txt"
        cquery_output.write_text("//codex-rs/fake:library\n", encoding="utf-8")
        self.env["BAZEL_PROBE_CQUERY_FILE"] = str(cquery_output)
        expression = 'kind("rust_library rule", //codex-rs/...)'
        for command, args, expected in (
            ("info", ["bazel-testlogs"], ["--config=ci-bazel", "bazel-testlogs"]),
            ("query", [expression], [expression]),
            ("cquery", [expression], [expression]),
            ("aquery", [expression], [expression]),
            ("version", [], []),
            ("clean", [], []),
        ):
            with self.subTest(command=command):
                result, call = self.run_python_wrapper(
                    command, "--config=ci-linux", *args
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(
                    call,
                    [
                        "--noexperimental_remote_repo_contents_cache",
                        command,
                        *expected,
                        "--repo_contents_cache=job scoped cache",
                    ],
                )

    def test_authenticated_unix_ci_keeps_original_remote_configuration(self) -> None:
        self.env.update(
            RUNNER_OS="Linux",
            GITHUB_ACTIONS="true",
            BUILDBUDDY_API_KEY="test-only-token",
            BAZEL_PROBE_FAIL="1",
        )
        for config in ("ci-linux", "ci-macos", "ci-v8"):
            with self.subTest(config=config):
                result, call = self.run_python_wrapper(
                    "build", f"--config={config}", "--", "//fake:target"
                )
                self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
                self.assertEqual(
                    call,
                    [
                        "--noexperimental_remote_repo_contents_cache",
                        "build",
                        "--config=buildbuddy-generic-rbe",
                        "--remote_header=x-buildbuddy-api-key=test-only-token",
                        f"--config={config}",
                        "--repo_contents_cache=job scoped cache",
                        "--",
                        "//fake:target",
                    ],
                )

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

    def test_macos_ci_serializes_bazel_9_cache_uploads_without_waivers(self) -> None:
        # The current common policy also covers keyless jobs and other platforms.
        bazelrc = (SCRIPTS.parent.parent / ".bazelrc").read_text(encoding="utf-8")
        configs = [
            line
            for line in bazelrc.splitlines()
            if line and not line.lstrip().startswith("#")
        ]
        self.assertIn("common --remote_cache_async=false", configs)
        async_options = [
            option
            for line in configs
            for option in shlex.split(line, comments=True)
            if option == "--remote_cache_async"
            or option.startswith("--remote_cache_async=")
            or option == "--noremote_cache_async"
        ]
        self.assertEqual(async_options, ["--remote_cache_async=false"])
        self.assertIn(
            "common:ci-macos --strategy=TestRunner=darwin-sandbox,local", configs
        )
        self.assertIn("common:ci-macos --config=ci-bazel", configs)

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

    def test_windows_argument_lint_keeps_bootstrap_native_with_or_without_cache_key(
        self,
    ) -> None:
        self.env["BAZEL_PROBE_QUERY_CRLF"] = "1"
        for key in ("", "test-only-token"):
            with self.subTest(authenticated=bool(key)):
                self.env["BUILDBUDDY_API_KEY"] = key
                self.log.unlink(missing_ok=True)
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
                self.assertIn("--platforms=//:windows_x86_64_msvc", build)
                self.assertNotIn("--platforms=//:local_windows", build)
                self.assertNotIn("--config=ci-windows-cross", build)
                self.assertNotIn("--config=buildbuddy-generic-rbe", build)
                self.assertIn(
                    "--extra_toolchains=//:local_windows_msvc_cc_toolchain", build
                )
                self.assertIn(
                    f"--action_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}",
                    build,
                )
                self.assertIn("--skip_incompatible_explicit_targets", build)
                self.assertEqual(
                    build[build.index("--") + 1 :], ["//codex-rs/fake:library"]
                )
                if key:
                    self.assertIn("--config=buildbuddy-generic", build)

    def test_windows_argument_lint_preserves_explicit_target_platform(self) -> None:
        for platform_args in (
            ["--platforms=//:custom-target"],
            ["--platforms", "//:custom-target"],
        ):
            with self.subTest(platform_args=platform_args):
                self.log.unlink(missing_ok=True)
                result = self.run_argument_lint(*platform_args)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                build = json.loads(
                    self.log.read_text(encoding="utf-8").splitlines()[-1]
                )
                for arg in platform_args:
                    self.assertIn(arg, build)
                self.assertNotIn("--platforms=//:windows_x86_64_msvc", build)
                self.assertIn("--host_platform=//:local_windows_msvc", build)

    def run_argument_lint(self, *extra_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                self.bash,
                str(SCRIPTS / "run-argument-comment-lint-bazel.sh"),
                "--config=argument-comment-lint",
                "--platforms=//:local_windows",
                *extra_args,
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
        query, cached, local = calls
        self.assertIn("query", query)
        self.assertIn("--config=buildbuddy-generic-native", cached)
        for args in (cached, local):
            for flag in (
                "build",
                "--config=argument-comment-lint",
                "--config=ci-windows",
                "--keep_going",
                "--build_metadata=COMMIT_SHA=fixed",
                "--skip_incompatible_explicit_targets",
                "--host_platform=//:local_windows_msvc",
                "--platforms=//:windows_x86_64_msvc",
                "--extra_toolchains=//:local_windows_msvc_cc_toolchain",
                "--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0",
            ):
                self.assertIn(flag, args)
            self.assertEqual(args[args.index("--") + 1 :], targets)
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
            self.assertIn(
                f"--action_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}", args
            )
            self.assertIn(
                f"--host_action_env=PATH={self.env['CODEX_BAZEL_WINDOWS_PATH']}", args
            )
            for flag in (
                "--config=buildbuddy-generic-rbe",
                "--config=ci-windows-cross",
                "--host_platform=//:rbe",
                "--platforms=//:windows_x86_64_gnullvm",
                "--shell_executable=/bin/bash",
                "--action_env=PATH=/usr/bin:/bin",
                "--host_action_env=PATH=/usr/bin:/bin",
            ):
                self.assertNotIn(flag, args)
        self.assertFalse(
            any(
                arg.startswith(("--config=buildbuddy-", "--remote_header="))
                for arg in local
            )
        )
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
        for options in (
            ("--platforms=//:custom-target",),
            ("--platforms", "//:custom-target"),
            ("--platforms=//:windows_x86_64_msvc",),
            ("--platforms", "//:windows_x86_64_msvc"),
            ("--config=remote",),
            ("--remote_executor=grpcs://example.invalid",),
            ("--bazelrc=explicit.bazelrc",),
            ("--spawn_strategy=remote",),
        ):
            with self.subTest(options=options):
                self.log.unlink(missing_ok=True)
                self.configure_private_lint(CAPABILITY_UNAVAILABLE)
                result = self.run_argument_lint(*options)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                calls = self.lint_calls()
                self.assertEqual(len(calls), 2)
                for option in options:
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
        self.assertIn("--config=buildbuddy-generic-native", calls[-1])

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

        result, _ = self.run_wrapper(
            "--print-failed-test-logs", "--", "test", "--", "//fake:timed-out"
        )

        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn("Bazel test log tail for //fake:timed-out", result.stdout)
        self.assertIn("timeout diagnostic from the test", result.stdout)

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

    def test_failure_archives_all_selected_shards_and_attempts_without_truncation(
        self,
    ) -> None:
        output = self.root / "execution logs with spaces"
        self.env.update(
            BAZEL_PROBE_FAIL="1",
            CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR=str(output),
        )
        payloads = {
            "fake/target/test.log": b"actual failing test diagnostic\n",
            "fake/target/shard_1_of_2/test.log": bytes(range(256)) * 4097,
            "fake/target/shard_1_of_2/test.xml": b'<testsuite failures="1"/>\n',
            "fake/target/shard_1_of_2/test_attempts/attempt_1.log": b"first attempt\x00\xff\n",
            "fake/target/shard_1_of_2/test_attempts/attempt_1.xml": b'<testsuite errors="1"/>\n',
            "fake/target/shard_2_of_2/test.log": b"second shard\n",
            "fake/target/shard_2_of_2/test.xml": b'<testsuite failures="0"/>\n',
            "other/target/test.log": b"other selected target\n",
        }
        for relative, data in {
            **payloads,
            "fake/target/test.outputs/test.log": b"unrelated test output",
            "unselected/target/test.log": b"not a selected failed target",
        }.items():
            path = self.testlogs / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        result, calls = self.run_wrapper(
            "--print-failed-test-logs",
            "--",
            "test",
            "--",
            "//fake:target",
            "//other:target",
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertEqual(len(calls), 2, calls)
        self.assertEqual(
            calls[0][calls[0].index("--") + 1 :],
            ["//fake:target", "//other:target"],
            result.stdout + result.stderr,
        )
        self.assertIn("actual failing test diagnostic", result.stdout)
        self.assertNotIn("collection was incomplete", result.stderr)
        manifests = list(output.glob("failed-test-logs/invocation-*/manifest.json"))
        self.assertEqual(len(manifests), 1)
        manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
        self.assertEqual(
            manifest["selected_targets"],
            ["//fake:target", "//other:target"],
            result.stdout + result.stderr,
        )
        self.assertEqual(manifest["errors"], [])
        self.assertTrue(manifest["complete_for_selected_targets"])
        commit, tree = subprocess.check_output(
            ["git", "rev-parse", "HEAD", "HEAD^{tree}"], text=True
        ).splitlines()
        self.assertEqual(
            (manifest["source"]["commit"], manifest["source"]["tree"]), (commit, tree)
        )
        actual = {}
        for record in manifest["files"]:
            copied = manifests[0].parent / record["archive_relative_path"]
            data = copied.read_bytes()
            self.assertEqual(record["bytes"], len(data))
            self.assertEqual(record["sha256"], hashlib.sha256(data).hexdigest())
            expected_target = (
                "//other:target"
                if record["testlogs_relative_path"].startswith("other/")
                else "//fake:target"
            )
            self.assertEqual(record["target"], expected_target)
            actual[record["testlogs_relative_path"]] = data
        self.assertEqual(actual, payloads)
        self.assertGreater(
            len(actual["fake/target/shard_1_of_2/test.log"]), 1024 * 1024
        )

    def test_collector_accepts_root_link_but_refuses_traversal_and_external_links(
        self,
    ) -> None:
        outside = self.root / "outside testlogs"
        (outside / "target").mkdir(parents=True)
        (outside / "test.log").write_bytes(b"must not archive external data")
        (outside / "target" / "test.log").write_bytes(
            b"must not archive external target"
        )
        alias = self.root / "testlogs alias"
        for link, destination in (
            (alias, self.testlogs),
            (self.testlogs / "fake" / "target" / "escaped", outside),
            (self.testlogs / "escape", outside),
        ):
            try:
                link.symlink_to(destination, target_is_directory=True)
            except OSError:
                if os.name != "nt":
                    raise
                subprocess.run(
                    ["cmd", "/d", "/c", "mklink", "/J", str(link), str(destination)],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
        output = self.root / "collected logs"
        targets = [
            "//fake:target",
            "//fake:../../outside",
            "//escape:target",
            "//missing:target",
        ]
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "collect_bazel_failed_test_logs.py"),
                "--testlogs-dir",
                str(alias),
                "--output-dir",
                str(output),
            ],
            input="\n".join(targets) + "\n",
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        manifests = list(output.glob("failed-test-logs/invocation-*/manifest.json"))
        self.assertEqual(len(manifests), 1)
        manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
        self.assertFalse(manifest["complete_for_selected_targets"])
        self.assertEqual(manifest["selected_targets"], targets)
        self.assertEqual(
            [record["testlogs_relative_path"] for record in manifest["files"]],
            ["fake/target/test.log"],
        )
        self.assertEqual(
            {record["target"] for record in manifest["errors"]}, set(targets)
        )
        self.assertTrue(
            any(
                "escapes the testlogs root" in record["error"]
                for record in manifest["errors"]
            )
        )
        archived = [
            path.read_bytes()
            for path in manifests[0].parent.rglob("*")
            if path.is_file() and path.name != "manifest.json"
        ]
        self.assertEqual(archived, [b"actual failing test diagnostic\n"])

    def test_collector_failure_keeps_original_bazel_status_and_tail(self) -> None:
        output = self.root / "not a directory"
        output.write_text("force archive creation to fail", encoding="utf-8")
        self.env.update(
            BAZEL_PROBE_FAIL="1",
            CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR=str(output),
        )
        result, calls = self.run_wrapper(
            "--print-failed-test-logs", "--", "test", "--", "//fake:target"
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertEqual(len(calls), 2, calls)
        self.assertIn("actual failing test diagnostic", result.stdout)
        self.assertIn(
            "collection was incomplete; preserving Bazel exit status", result.stderr
        )

    def test_success_does_not_collect_failed_test_logs(self) -> None:
        output = self.root / "successful execution logs"
        self.env["CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR"] = str(output)
        result, calls = self.run_wrapper(
            "--print-failed-test-logs", "--", "test", "--", "//fake:target"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls), 1, calls)
        self.assertFalse((output / "failed-test-logs").exists())

    def test_success_retains_reported_targets_and_preserves_status_scope(self) -> None:
        output = self.root / "selected evidence with spaces"
        summary = self.root / "summary.txt"
        summary.write_bytes(
            b"\x1b[32m//codex-rs/tui:tui-unit-tests PASSED in 1.0s\x1b[0m\r\n"
            b"//codex-rs/ext/queue:queue-queue_service-test (cached) PASSED in 2.0s\r\n"
            b"//codex-rs/app-server:app-server-all-test FLAKY, failed in 1 out of 2 in 3.0s\r\n"
            b"//codex-rs/app-server:app-server-unit-tests SKIPPED\r\n"
            b"//unselected:target PASSED in 4.0s\r\n"
        )
        self.env.update(
            CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR=str(output),
            BAZEL_PROBE_SUMMARY_FILE=str(summary),
        )
        payloads = {
            "codex-rs/tui/tui-unit-tests/shard_1_of_2/test.log": bytes(range(256))
            * 4097,
            "codex-rs/tui/tui-unit-tests/shard_1_of_2/test.xml": b'<testsuite tests="1"/>\n',
            "codex-rs/tui/tui-unit-tests/shard_2_of_2/test.log": b"second shard\n",
            "codex-rs/ext/queue/queue-queue_service-test/test.log": b"cached record\n",
            "codex-rs/app-server/app-server-all-test/test.log": b"final attempt\n",
            "codex-rs/app-server/app-server-all-test/test_attempts/attempt_1.log": b"original failure\x00\xff\n",
            "codex-rs/app-server/app-server-all-test/test_attempts/attempt_1.xml": b'<testsuite failures="1"/>\n',
        }
        for relative, data in {
            **payloads,
            "codex-rs/app-server/app-server-unit-tests/test.log": b"stale skipped record",
            "codex-rs/app-server/app-server-all-wine-exec-test/test.log": b"stale unreported record",
            "codex-rs/tui/tui-unit-tests/test.outputs/test.log": b"unrelated output",
            "unselected/target/test.log": b"unselected record",
        }.items():
            path = self.testlogs / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        targets = [
            "//codex-rs/tui:tui-unit-tests",
            "//codex-rs/ext/queue:queue-queue_service-test",
            "//codex-rs/app-server:app-server-all-test",
            "//codex-rs/app-server:app-server-unit-tests",
        ]
        result, calls = self.run_wrapper(
            "--print-failed-test-logs",
            "--",
            "test",
            "--test_filter",
            "original::case",
            "--test_tag_filters=-manual",
            "--test_timeout=30",
            "--flaky_test_attempts=1",
            "--nocache_test_results",
            "--",
            *targets,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls), 2, calls)
        self.assertEqual(calls[0][calls[0].index("--") + 1 :], targets)
        self.assertIn("--test_timeout=30", calls[0])
        self.assertIn("--flaky_test_attempts=1", calls[0])
        self.assertNotIn("--test_filter", calls[1])
        self.assertFalse((output / "failed-test-logs").exists())
        manifests = list(
            output.glob("selected-target-test-logs/invocation-*/manifest.json")
        )
        self.assertEqual(len(manifests), 1)
        manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "bazel_selected_target_logs_v1")
        self.assertEqual(manifest["selected_targets"], targets[:3])
        self.assertTrue(manifest["complete_for_selected_targets"])
        self.assertFalse(manifest["complete_case_inventory"])
        self.assertEqual(manifest["errors"], [])
        reports = manifest["retention"]["targets"]
        self.assertFalse(reports[targets[0]]["cached_marker"])
        self.assertTrue(reports[targets[1]]["cached_marker"])
        self.assertEqual(reports[targets[2]]["status"], "FLAKY")
        self.assertEqual(reports[targets[3]]["status"], "SKIPPED")
        self.assertEqual(
            reports["//codex-rs/app-server:app-server-all-wine-exec-test"]["status"],
            "NOT_REPORTED",
        )
        flags = manifest["retention"]["wrapper_requested_selection_flags"]
        self.assertEqual(
            flags[:6],
            [
                "--test_filter",
                "original::case",
                "--test_tag_filters=-manual",
                "--test_timeout=30",
                "--flaky_test_attempts=1",
                "--nocache_test_results",
            ],
        )
        commit, tree = subprocess.check_output(
            ["git", "rev-parse", "HEAD", "HEAD^{tree}"], text=True
        ).splitlines()
        self.assertEqual(
            (manifest["source"]["commit"], manifest["source"]["tree"]), (commit, tree)
        )
        actual = {}
        for record in manifest["files"]:
            data = (manifests[0].parent / record["archive_relative_path"]).read_bytes()
            self.assertEqual(record["bytes"], len(data))
            self.assertEqual(record["sha256"], hashlib.sha256(data).hexdigest())
            self.assertGreater(record["source_mtime_ns"], 0)
            actual[record["testlogs_relative_path"]] = data
        self.assertEqual(actual, payloads)

    def test_missing_selected_logs_preserve_success_and_failure_status(self) -> None:
        summary = self.root / "summary.txt"
        summary.write_bytes(b"//codex-rs/tui:tui-unit-tests PASSED in 1.0s\n")
        for original_status in (0, 37):
            with self.subTest(original_status=original_status):
                output = self.root / f"missing selected logs {original_status}"
                self.log.unlink(missing_ok=True)
                self.env.update(
                    CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR=str(output),
                    BAZEL_PROBE_SUMMARY_FILE=str(summary),
                    BAZEL_PROBE_FAIL="1" if original_status else "0",
                )
                result, calls = self.run_wrapper(
                    "--print-failed-test-logs",
                    "--",
                    "test",
                    "--",
                    "//fake:target",
                    "//codex-rs/tui:tui-unit-tests",
                )
                self.assertEqual(
                    result.returncode, original_status, result.stdout + result.stderr
                )
                self.assertEqual(len(calls), 2, calls)
                self.assertIn(
                    "Selected-target-log collection was incomplete; preserving Bazel exit status",
                    result.stderr,
                )
                manifests = list(
                    output.glob("selected-target-test-logs/invocation-*/manifest.json")
                )
                self.assertEqual(len(manifests), 1)
                manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
                self.assertFalse(manifest["complete_for_selected_targets"])
                self.assertEqual(manifest["files"], [])
                self.assertEqual(
                    manifest["selected_targets"], ["//codex-rs/tui:tui-unit-tests"]
                )
                self.assertTrue(manifest["errors"])
                self.assertEqual(
                    len(
                        list(output.glob("failed-test-logs/invocation-*/manifest.json"))
                    ),
                    1 if original_status else 0,
                )
                if original_status:
                    self.assertIn("actual failing test diagnostic", result.stdout)

    def test_conflicting_selected_summaries_do_not_read_existing_logs(self) -> None:
        output = self.root / "conflicting summaries"
        summary = self.root / "summary.txt"
        summary.write_bytes(
            b"//codex-rs/tui:tui-unit-tests PASSED in 1.0s\n"
            b"//codex-rs/tui:tui-unit-tests SKIPPED\n"
        )
        stale = self.testlogs / "codex-rs/tui/tui-unit-tests/test.log"
        stale.parent.mkdir(parents=True)
        stale.write_bytes(b"must not turn an ambiguous report into a case receipt")
        self.env.update(
            CODEX_BAZEL_EXECUTION_LOG_COMPACT_DIR=str(output),
            BAZEL_PROBE_SUMMARY_FILE=str(summary),
        )
        result, calls = self.run_wrapper(
            "--print-failed-test-logs",
            "--",
            "test",
            "--",
            "//codex-rs/tui:tui-unit-tests",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls), 2, calls)
        manifests = list(
            output.glob("selected-target-test-logs/invocation-*/manifest.json")
        )
        self.assertEqual(len(manifests), 1)
        manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
        self.assertFalse(manifest["complete_for_selected_targets"])
        self.assertEqual(manifest["selected_targets"], [])
        self.assertEqual(manifest["files"], [])
        self.assertEqual(
            manifest["retention"]["targets"]["//codex-rs/tui:tui-unit-tests"]["status"],
            "AMBIGUOUS",
        )

    def test_authenticated_linux_explicit_target_follows_ci_default(self) -> None:
        self.env["RUNNER_OS"] = "Linux"
        # Preserve Bazel labels when this Linux fixture runs under Git Bash.
        self.env["MSYS2_ARG_CONV_EXCL"] = "//"
        self.env["BUILDBUDDY_API_KEY"] = "test-only-token"
        for platform in (
            "//:local_linux",
            "@rules_rs//rs/platforms:x86_64-unknown-linux-musl",
        ):
            for flags in ((f"--platforms={platform}",), ("--platforms", platform)):
                with self.subTest(platform=platform, flags=flags):
                    result, calls = self.run_wrapper(
                        "--", "test", *flags, "--", "//fake:target"
                    )
                    self.assertEqual(
                        result.returncode, 0, result.stdout + result.stderr
                    )
                    args = calls[-1]
                    indices = [
                        index
                        for index, value in enumerate(args)
                        if value == "--platforms" or value.startswith("--platforms=")
                    ]
                    self.assertGreater(indices[-1], args.index("--config=ci-linux"))
                    self.assertEqual(
                        tuple(args[indices[-1] : indices[-1] + len(flags)]), flags
                    )
                    self.assertEqual(args[args.index("--") + 1 :], ["//fake:target"])

    def test_keyless_linux_preserves_explicit_target_and_gnu_host_default(self) -> None:
        self.env["RUNNER_OS"] = "Linux"
        # Preserve Bazel labels when this Linux fixture runs under Git Bash.
        self.env["MSYS2_ARG_CONV_EXCL"] = "//"
        for platform in (
            "//:local_linux",
            "@rules_rs//rs/platforms:x86_64-unknown-linux-musl",
        ):
            for flags in ((f"--platforms={platform}",), ("--platforms", platform)):
                with self.subTest(platform=platform, flags=flags):
                    result, calls = self.run_wrapper(
                        "--", "test", *flags, "--", "//fake:target"
                    )
                    self.assertEqual(
                        result.returncode, 0, result.stdout + result.stderr
                    )
                    args = calls[-1]
                    indices = [
                        index
                        for index, value in enumerate(args)
                        if value == "--platforms" or value.startswith("--platforms=")
                    ]
                    self.assertEqual(
                        tuple(args[indices[-1] : indices[-1] + len(flags)]), flags
                    )
                    self.assertNotIn("--config=ci-linux", args)
                    self.assertFalse(
                        any(value.startswith("--host_platform=") for value in args)
                    )
                    self.assertEqual(args[args.index("--") + 1 :], ["//fake:target"])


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


    def test_private_native_action_cache_honors_general_cache_default(self) -> None:
        self.env.update(
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY="TrillionniumFoundation/hepta-private-ci",
            BAZEL_DISK_CACHE="caller general cache",
            BAZEL_NATIVE_DISK_CACHE="restored native cache",
            MSYS2_ARG_CONV_EXCL="//",
        )
        for runner in ("Linux", "macOS"):
            for keyed in (False, True):
                with self.subTest(runner=runner, keyed=keyed):
                    self.log.unlink(missing_ok=True)
                    self.env["RUNNER_OS"] = runner
                    self.env.pop("BUILDBUDDY_API_KEY", None)
                    if keyed:
                        self.env["BUILDBUDDY_API_KEY"] = "recording-probe-key"
                    result, calls = self.run_wrapper(
                        "--", "test", "--", "//fake:target"
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(len(calls), 1)
                    args = calls[0]
                    cache_args = [
                        arg for arg in args if arg.startswith("--disk_cache=")
                    ]
                    self.assertEqual(cache_args, ["--disk_cache=caller general cache"])
                    self.assertLess(args.index(cache_args[0]), args.index("--"))
                    self.assertEqual(args[args.index("--") + 1 :], ["//fake:target"])

    def test_private_native_cache_defaults_preserve_explicit_cache_choice(self) -> None:
        self.env.update(
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY="TrillionniumFoundation/hepta-private-ci",
            BAZEL_DISK_CACHE="caller general cache",
            BAZEL_NATIVE_DISK_CACHE="restored native cache",
            MSYS2_ARG_CONV_EXCL="//",
        )
        for runner in ("Linux", "macOS"):
            for keyed in (False, True):
                for choice in (
                    ["--disk_cache="],
                    ["--disk_cache=caller explicit cache"],
                    ["--disk_cache", "caller explicit cache"],
                ):
                    with self.subTest(runner=runner, keyed=keyed, choice=choice):
                        self.log.unlink(missing_ok=True)
                        self.env["RUNNER_OS"] = runner
                        self.env.pop("BUILDBUDDY_API_KEY", None)
                        if keyed:
                            self.env["BUILDBUDDY_API_KEY"] = "recording-probe-key"
                        result, calls = self.run_wrapper(
                            "--", "test", *choice, "--", "//fake:target"
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(len(calls), 1)
                        args = calls[0]
                        self.assertNotIn("--disk_cache=caller general cache", args)
                        self.assertNotIn("--disk_cache=restored native cache", args)
                        start = args.index(choice[0])
                        self.assertEqual(args[start : start + len(choice)], choice)
                        self.assertLess(start, args.index("--"))
                        self.assertEqual(
                            args[args.index("--") + 1 :], ["//fake:target"]
                        )


if __name__ == "__main__":
    unittest.main()
