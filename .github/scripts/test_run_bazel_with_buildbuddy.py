#!/usr/bin/env python3

import io
import json
import os
import shutil
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

import run_bazel_with_buildbuddy


class RunBazelWithBuildBuddyTest(unittest.TestCase):

    def test_native_windows_msvc_registers_abi_qualified_exec_platform(self) -> None:
        args = [
            "build",
            "--config=ci-windows",
            "--platforms=//:windows_x86_64_msvc",
            "--",
            "//codex-rs/cli:codex",
        ]

        result = run_bazel_with_buildbuddy.bazel_args_without_remote_execution(
            args, {"RUNNER_OS": "Windows"}
        )

        self.assertIn("--host_platform=//:local_windows_msvc", result)
        self.assertIn(
            "--extra_execution_platforms=//:windows_x86_64_msvc", result
        )
        self.assertIn(
            "--extra_toolchains=//:local_windows_msvc_cc_toolchain", result
        )

    def test_native_windows_msvc_preserves_explicit_host_platform(self) -> None:
        args = [
            "build",
            "--config=ci-windows",
            "--host_platform=//:caller_host",
            "--platforms=//:windows_x86_64_msvc",
            "--",
            "//codex-rs/cli:codex",
        ]

        result = run_bazel_with_buildbuddy.bazel_args_without_remote_execution(
            args, {"RUNNER_OS": "Windows"}
        )

        self.assertIn("--host_platform=//:caller_host", result)
        self.assertNotIn("--host_platform=//:local_windows_msvc", result)

    def test_native_windows_gnullvm_does_not_force_msvc_exec_platform(self) -> None:
        args = [
            "build",
            "--config=ci-windows",
            "--host_platform=//:local_windows",
            "--platforms=//:windows_x86_64_gnullvm",
            "--",
            "//codex-rs/cli:codex",
        ]

        result = run_bazel_with_buildbuddy.bazel_args_without_remote_execution(
            args, {"RUNNER_OS": "Windows"}
        )

        self.assertNotIn(
            "--extra_execution_platforms=//:windows_x86_64_msvc", result
        )
        self.assertNotIn("--host_platform=//:local_windows_msvc", result)

    def test_buildbuddy_wrapper_is_executable_on_posix(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX executable mode is not represented by Windows ACLs")
        script = Path(run_bazel_with_buildbuddy.__file__)
        self.assertTrue(os.access(script, os.X_OK), f"{script} must be executable")
    def test_raw_target_patterns_still_reject_embedded_and_trailing_line_breaks(
        self,
    ) -> None:
        for target in ["//bad\rtarget", "//bad\ntarget", "//bad:target\r"]:
            with self.subTest(target=target):
                with self.assertRaisesRegex(ValueError, "cannot contain line breaks"):
                    with run_bazel_with_buildbuddy.windows_target_patterns(
                        ["bazel", "build", "--", target], {"RUNNER_OS": "Windows"}
                    ):
                        self.fail("invalid target must not reach native Bazel")

    def test_explicit_pattern_file_is_not_replaced_or_deleted_by_transport(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            pattern_file = Path(directory) / "caller targets.txt"
            pattern_file.write_text("//caller:original\n", encoding="utf-8")
            args = [
                "bazel",
                "build",
                f"--target_pattern_file={pattern_file}",
                "--",
                "//caller:extra",
            ]
            with run_bazel_with_buildbuddy.windows_target_patterns(
                args, {"RUNNER_OS": "Windows"}
            ) as (command, owned):
                self.assertEqual(command, args)
                self.assertIsNone(owned)
            self.assertEqual(
                pattern_file.read_text(encoding="utf-8"), "//caller:original\n"
            )

    def github_env(
        self,
        temp_dir: str,
        *,
        repository: str = "openai/codex",
        fork: bool = False,
        event_name: str = "pull_request",
    ) -> dict[str, str]:
        event_path = Path(temp_dir) / "event.json"
        event_path.write_text(
            json.dumps({"pull_request": {"head": {"repo": {"fork": fork}}}}),
            encoding="utf-8",
        )
        return {
            "BUILDBUDDY_API_KEY": "token",
            "GITHUB_ACTIONS": "true",
            "GITHUB_EVENT_NAME": event_name,
            "GITHUB_EVENT_PATH": str(event_path),
            "GITHUB_REPOSITORY": repository,
        }

    def test_keyless_invocation_drops_remote_ci_configuration(self) -> None:
        self.assertIsNone(
            run_bazel_with_buildbuddy.remote_config(
                ["build", "--config=ci-linux", "//codex-rs/cli:codex"],
                {},
            )
        )
        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                ["build", "--config=ci-linux", "--", "//codex-rs/cli:codex"],
                {},
            ),
            ["build", "--", "//codex-rs/cli:codex"],
        )

    def test_program_arguments_after_separator_do_not_select_or_lose_rbe(self) -> None:
        args = ["run", "//codex-rs/cli:codex", "--", "--config=remote"]

        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_args_with_remote_config(args, {}),
            args,
        )
        self.assertEqual(
            run_bazel_with_buildbuddy.remote_config(
                args, {"BUILDBUDDY_API_KEY": "fork-token"}
            ),
            "buildbuddy-generic",
        )

    def test_upstream_push_selects_openai_rbe_before_target_separator(self) -> None:
        with TemporaryDirectory() as temp_dir:
            env = self.github_env(temp_dir, event_name="push")

            self.assertEqual(
                run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                    ["build", "--config=ci-linux", "--", "//codex-rs/cli:codex"],
                    env,
                ),
                [
                    "build",
                    "--config=buildbuddy-openai-rbe",
                    "--remote_header=x-buildbuddy-api-key=token",
                    "--config=ci-linux",
                    "--",
                    "//codex-rs/cli:codex",
                ],
            )

    def test_windows_cross_ci_configuration_follows_remote_configuration(self) -> None:
        env = {"BUILDBUDDY_API_KEY": "fork-token"}

        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                ["build", "--config=ci-windows-cross", "//codex-rs/cli:codex"],
                env,
            ),
            [
                "build",
                "--config=buildbuddy-generic-rbe",
                "--remote_header=x-buildbuddy-api-key=fork-token",
                "--config=ci-windows-cross",
                "//codex-rs/cli:codex",
            ],
        )

    def test_query_remote_configuration_is_inserted_before_expression(self) -> None:
        expression = 'kind("rust_library rule", //codex-rs/...)'
        env = {"BUILDBUDDY_API_KEY": "fork-token"}

        for command in ("query", "cquery", "aquery"):
            with self.subTest(command=command):
                self.assertEqual(
                    run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                        [
                            command,
                            "--config=ci-windows-cross",
                            "--output=label",
                            expression,
                        ],
                        env,
                    ),
                    [
                        command,
                        "--config=buildbuddy-generic-rbe",
                        "--remote_header=x-buildbuddy-api-key=fork-token",
                        "--config=ci-windows-cross",
                        "--output=label",
                        expression,
                    ],
                )

    def test_private_native_ci_selects_availability_profile_without_changing_payload(
        self,
    ) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BUILDBUDDY_API_KEY": "test-only-token",
        }
        args = [
            "--noexperimental_remote_repo_contents_cache",
            "run",
            "--config",
            "ci-linux-native",
            "--remote_download_toplevel",
            "//tool:main",
            "--",
            "--config=remote",
            "--remote_executor=grpcs://caller.example",
        ]
        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_args_with_remote_config(args, env),
            [
                *args[:2],
                "--config=buildbuddy-generic-native",
                "--remote_header=x-buildbuddy-api-key=test-only-token",
                *args[2:],
            ],
        )

    def test_private_native_v8_preserves_complete_artifact_configuration(self) -> None:
        environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "BUILDBUDDY_API_KEY": "test-only-token",
        }
        for runner, config, platform, target, cpu in (
            ("Linux", "ci-v8-native", "linux_amd64", "x86_64-unknown-linux-gnu", "x64"),
            (
                "Linux",
                "ci-v8-native",
                "linux_arm64",
                "aarch64-unknown-linux-gnu",
                "arm64",
            ),
            (
                "Linux",
                "ci-v8-native",
                "linux_amd64_musl",
                "x86_64-unknown-linux-musl",
                "x64",
            ),
            (
                "Linux",
                "ci-v8-native",
                "linux_arm64_musl",
                "aarch64-unknown-linux-musl",
                "arm64",
            ),
            ("macOS", "ci-macos-native", "macos_amd64", "x86_64-apple-darwin", "x64"),
            (
                "macOS",
                "ci-macos-native",
                "macos_arm64",
                "aarch64-apple-darwin",
                "arm64",
            ),
        ):
            for sandbox in (False, True):
                kind = "sandbox_release_pair" if sandbox else "release_pair"
                label = f"//third_party/v8:rusty_v8_{kind}_{target.replace('-', '_')}"
                for command in ("build", "cquery"):
                    with self.subTest(
                        runner=runner, target=target, sandbox=sandbox, command=command
                    ):
                        args = [
                            command,
                            f"--platforms=@llvm//platforms:{platform}",
                            "--config=rusty-v8-upstream-libcxx",
                            f"--config=v8-target-{cpu}",
                            f"--config={config}",
                            *([] if sandbox else ["--config=v8-release-compat"]),
                            label if command == "build" else f"set({label})",
                        ]
                        self.assertEqual(
                            run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                                args, environment | {"RUNNER_OS": runner}
                            ),
                            [
                                command,
                                "--config=buildbuddy-generic-native",
                                "--remote_header=x-buildbuddy-api-key=test-only-token",
                                *args[1:],
                            ],
                        )

    def test_private_native_v8_failure_is_propagated_without_wrapper_retry(
        self,
    ) -> None:
        environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BUILDBUDDY_API_KEY": "test-only-token",
            "BAZEL_NATIVE_DISK_CACHE": "/restored/native",
        }
        args = [
            "wrapper",
            "build",
            "--config=ci-v8-native",
            "--platforms=@llvm//platforms:linux_amd64_musl",
            "//third_party/v8:rusty_v8_release_pair_x86_64_unknown_linux_musl",
        ]
        with (
            mock.patch.object(sys, "argv", args),
            mock.patch.object(os, "environ", environment),
            mock.patch.object(
                run_bazel_with_buildbuddy, "run_with_generic_cache"
            ) as retry,
            mock.patch.object(os, "execvpe", side_effect=SystemExit(37)) as execute,
            mock.patch.object(
                subprocess, "run", return_value=SimpleNamespace(returncode=37)
            ) as native,
            mock.patch.object(sys, "stderr", io.StringIO()),
        ):
            with self.assertRaises(SystemExit) as result:
                run_bazel_with_buildbuddy.main()
        self.assertEqual(result.exception.code, 37)
        retry.assert_not_called()
        if os.name == "nt":
            native.assert_called_once()
            execute.assert_not_called()
            command = native.call_args.args[0]
        else:
            execute.assert_called_once()
            native.assert_not_called()
            command = execute.call_args.args[1]
        self.assertIn("--config=buildbuddy-generic-native", command)
        self.assertIn("--disk_cache=/restored/native", command)
        self.assertEqual(command[-4:-1], args[-3:])

    def test_v8_native_failures_do_not_enter_the_existing_macos_rbe_retry(self) -> None:
        bash = shutil.which("bash")
        self.assertIsNotNone(bash, "The checked-in CI shell requires bash")
        workflow = (
            Path(__file__).resolve().parents[2] / ".github/workflows/v8-canary.yml"
        ).read_text()
        step = workflow.split("      - name: Build Bazel V8 release pair\n", 1)[1]
        step = step.split("\n      - name:", 1)[0]
        shell = textwrap.dedent(step.split("        run: |\n", 1)[1])
        for config, status, expected_calls in (
            ("ci-macos-native", 0, 1),
            ("ci-macos-native", 1, 1),
            ("ci-macos-native", 37, 1),
            ("ci-macos", 37, 3),
        ):
            with self.subTest(config=config, status=status):
                with TemporaryDirectory(
                    prefix="ordinary v8 caller fixture "
                ) as directory:
                    root = Path(directory)
                    fake = root / ".github/scripts/run_bazel_with_buildbuddy.py"
                    fake.parent.mkdir(parents=True)
                    fake.write_text(
                        "#!/usr/bin/env bash\n"
                        "printf 'fixture-bazel-call:%s\\n' \"$*\"\n"
                        'exit "$FAKE_BAZEL_STATUS"\n',
                        newline="\n",
                    )
                    fake.chmod(0o700)
                    environment = os.environ | {
                        "RUNNER_OS": "macOS",
                        "TARGET": "aarch64-apple-darwin",
                        "PLATFORM": "macos_arm64",
                        "V8_CPU": "arm64",
                        "SANDBOX": "true",
                        "BAZEL_CONFIG": config,
                        "FAKE_BAZEL_STATUS": str(status),
                    }
                    result = subprocess.run(
                        [
                            bash,
                            "-c",
                            "git() { printf '%s\\n' fixture-commit; }\n" + shell,
                        ],
                        cwd=root,
                        env=environment,
                        check=False,
                        capture_output=True,
                        text=True,
                        timeout=20,
                    )
                    self.assertEqual(result.returncode, status, result.stderr)
                    calls = [
                        line
                        for line in result.stdout.splitlines()
                        if line.startswith("fixture-bazel-call:")
                    ]
                    self.assertEqual(len(calls), expected_calls, result.stdout)
                    if expected_calls == 1:
                        self.assertNotIn("shutdown", calls[0])
                    else:
                        self.assertIn("shutdown", calls[1])

    def test_native_linux_local_test_runner_preserves_availability_profile(
        self,
    ) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BUILDBUDDY_API_KEY": "test-only-token",
        }
        for strategy in ("TestRunner=local", "TestRunner=sandboxed"):
            for option in ([f"--strategy={strategy}"], ["--strategy", strategy]):
                with self.subTest(option=option):
                    args = [
                        "test",
                        "--config=ci-linux-native",
                        *option,
                        "--",
                        "//:test",
                    ]
                    self.assertEqual(
                        run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                            args, env
                        ),
                        [
                            args[0],
                            "--config=buildbuddy-generic-native",
                            "--remote_header=x-buildbuddy-api-key=test-only-token",
                            *args[1:],
                        ],
                    )
        for strategy in (
            "TestRunner=remote",
            "TestRunner=local,remote",
            "CppCompile=local",
            "",
        ):
            with self.subTest(strategy=strategy):
                self.assertEqual(
                    run_bazel_with_buildbuddy.remote_config(
                        ["test", "--config=ci-linux-native", f"--strategy={strategy}"],
                        env,
                    ),
                    "buildbuddy-generic",
                )

    def test_native_linux_test_runner_process_preserves_failures_and_complete_roster(
        self,
    ) -> None:
        # A real child exercises option selection, output and failure propagation.
        # The adapter substitutes only Bazel's executable with a Python fixture.
        driver = """
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(sys.argv[1]).parent))
import run_bazel_with_buildbuddy as wrapper
original = wrapper.bazel_command
fixture = sys.argv[2]
def command(*args, **kwargs):
    return [sys.executable, fixture, *original(*args, **kwargs)[1:]]
wrapper.bazel_command = command
sys.argv = ["wrapper", *sys.argv[3:]]
wrapper.main()
"""
        with TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / "bazel_fixture.py"
            fixture.write_text(
                "import json, os, pathlib, sys\n"
                "args = sys.argv[1:]\n"
                "for i, arg in enumerate(args):\n"
                "    if arg.startswith('--target_pattern_file='):\n"
                "        args[i:i+1] = ['--', *pathlib.Path(arg.split('=', 1)[1]).read_text().splitlines()]\n"
                "        break\n"
                "with pathlib.Path(os.environ['FIXTURE_CALLS']).open('a') as log:\n"
                "    log.write(json.dumps(args) + '\\n')\n"
                "print('native fixture stdout', flush=True)\n"
                "status = int(os.environ['FIXTURE_STATUS'])\n"
                "if status: print('FAIL: //fixture:required', file=sys.stderr)\n"
                "raise SystemExit(status)\n",
                encoding="utf-8",
            )
            for strategy in ("TestRunner=local", "TestRunner=sandboxed"):
                for status in (0, 37):
                    with self.subTest(strategy=strategy, status=status):
                        calls = root / "calls.jsonl"
                        calls.unlink(missing_ok=True)
                        env = os.environ | {
                            "GITHUB_ACTIONS": "true",
                            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
                            "RUNNER_OS": "Linux",
                            "BUILDBUDDY_API_KEY": "test-only-token",
                            "BAZEL_OUTPUT_USER_ROOT": "",
                            "BAZEL_REPO_CONTENTS_CACHE": "",
                            "BAZEL_REPOSITORY_CACHE": "",
                            "FIXTURE_CALLS": str(calls),
                            "FIXTURE_STATUS": str(status),
                        }
                        payload = [
                            "test",
                            "--config=ci-linux-native",
                            f"--strategy={strategy}",
                            "--nocache_test_results",
                            "--test_env=PATH",
                            "--",
                            "//fixture:first",
                            "//fixture:second",
                        ]
                        result = subprocess.run(
                            [
                                sys.executable,
                                "-c",
                                driver,
                                run_bazel_with_buildbuddy.__file__,
                                str(fixture),
                                *payload,
                            ],
                            env=env,
                            text=True,
                            capture_output=True,
                            timeout=20,
                            check=False,
                        )
                        self.assertEqual(result.returncode, status, result.stderr)
                        observed = [
                            json.loads(line) for line in calls.read_text().splitlines()
                        ]
                        self.assertEqual(len(observed), 1, observed)
                        self.assertEqual(
                            observed[0],
                            [
                                "--noexperimental_remote_repo_contents_cache",
                                "test",
                                "--config=buildbuddy-generic-native",
                                "--remote_header=x-buildbuddy-api-key=test-only-token",
                                *payload[1:],
                            ],
                        )
                        self.assertIn("native fixture stdout", result.stdout)
                        if status:
                            self.assertIn("FAIL: //fixture:required", result.stderr)

    def test_native_availability_profile_is_private_workflow_only(self) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BUILDBUDDY_API_KEY": "test-only-token",
        }
        for change in (
            {"GITHUB_ACTIONS": "false"},
            {"GITHUB_REPOSITORY": "contributor/codex"},
            {"RUNNER_OS": "other"},
        ):
            with self.subTest(change=change):
                self.assertEqual(
                    run_bazel_with_buildbuddy.remote_config(
                        ["build", "--config=ci-linux-native"], env | change
                    ),
                    "buildbuddy-generic",
                )
        self.assertIsNone(
            run_bazel_with_buildbuddy.remote_config(
                ["build", "--config=ci-linux-native"],
                env | {"BUILDBUDDY_API_KEY": ""},
            )
        )

    def test_native_availability_profile_preserves_caller_remote_policy(self) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BUILDBUDDY_API_KEY": "test-only-token",
        }
        for options in (
            ["--config=remote"],
            ["--config=custom"],
            ["--config", "ci-linux"],
            ["--bazelrc=caller.bazelrc"],
            ["--remote_executor=grpcs://caller.example"],
            ["--remote_cache", "grpcs://caller.example"],
            ["--bes_upload_mode=wait_for_upload_complete"],
            ["--noremote_local_fallback"],
            ["--experimental_remote_require_cached"],
            ["--strategy=TestRunner=remote"],
            ["--spawn_strategy", "remote"],
        ):
            with self.subTest(options=options):
                self.assertEqual(
                    run_bazel_with_buildbuddy.remote_config(
                        ["build", *options, "//tool:main"], env
                    ),
                    "buildbuddy-generic",
                )
        for config in ("ci-linux", "ci-macos", "ci-v8", "ci-windows-cross"):
            with self.subTest(config=config):
                self.assertEqual(
                    run_bazel_with_buildbuddy.remote_config(
                        ["test", f"--config={config}", "//tool:tests"], env
                    ),
                    "buildbuddy-generic-rbe",
                )

    def test_same_repository_pull_request_selects_openai_host(self) -> None:
        with TemporaryDirectory() as temp_dir:
            self.assertEqual(
                run_bazel_with_buildbuddy.remote_config(
                    ["build", "--config=ci-v8"], self.github_env(temp_dir)
                ),
                "buildbuddy-openai-rbe",
            )

    def test_fork_pull_request_cannot_select_openai_host(self) -> None:
        with TemporaryDirectory() as temp_dir:
            env = self.github_env(temp_dir, fork=True)

            self.assertEqual(
                run_bazel_with_buildbuddy.remote_config(
                    ["build", "--config=ci-v8"], env
                ),
                "buildbuddy-generic-rbe",
            )

    def test_run_in_fork_repository_cannot_select_openai_host(self) -> None:
        with TemporaryDirectory() as temp_dir:
            env = self.github_env(temp_dir, repository="contributor/codex")

            self.assertEqual(
                run_bazel_with_buildbuddy.remote_config(
                    ["build", "--config=ci-v8"], env
                ),
                "buildbuddy-generic-rbe",
            )

    def test_pull_request_without_readable_event_payload_fails_closed(self) -> None:
        for event_path in (None, "missing-event.json"):
            env = {
                "BUILDBUDDY_API_KEY": "token",
                "GITHUB_ACTIONS": "true",
                "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_REPOSITORY": "openai/codex",
            }
            if event_path is not None:
                env["GITHUB_EVENT_PATH"] = event_path

            with self.subTest(event_path=event_path):
                self.assertEqual(
                    run_bazel_with_buildbuddy.remote_config(["build"], env),
                    "buildbuddy-generic",
                )

    def test_bazel_command_uses_configured_binary_locally(self) -> None:
        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_command(
                "info",
                "execution_root",
                env={"CODEX_BAZEL_BIN": "fake-bazel"},
            ),
            ["fake-bazel", "info", "execution_root"],
        )

    def test_bazel_command_normalizes_github_actions_startup_options(self) -> None:
        env = {
            "BAZEL_OUTPUT_USER_ROOT": "/tmp/bazel-output",
            "GITHUB_ACTIONS": "true",
        }

        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_command("build", "//codex-rs/...", env=env),
            [
                "bazel",
                "--output_user_root=/tmp/bazel-output",
                "--noexperimental_remote_repo_contents_cache",
                "build",
                "//codex-rs/...",
            ],
        )
        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_command(
                "--experimental_remote_repo_contents_cache",
                "build",
                "//codex-rs/...",
                env=env,
            ),
            [
                "bazel",
                "--output_user_root=/tmp/bazel-output",
                "--experimental_remote_repo_contents_cache",
                "build",
                "//codex-rs/...",
            ],
        )

    def test_bazel_command_uses_configured_local_caches(self) -> None:
        env = {
            "BAZEL_REPO_CONTENTS_CACHE": "/tmp/bazel-repo-contents",
            "BAZEL_REPOSITORY_CACHE": "/tmp/bazel-repository",
        }

        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_command(
                "build",
                "--config=local",
                "//codex-rs/...",
                env=env,
            ),
            [
                "bazel",
                "build",
                "--config=local",
                "//codex-rs/...",
                "--repo_contents_cache=/tmp/bazel-repo-contents",
                "--repository_cache=/tmp/bazel-repository",
            ],
        )

    def test_bazel_command_adds_local_caches_before_separator(self) -> None:
        self.assertEqual(
            run_bazel_with_buildbuddy.bazel_command(
                "build",
                "//codex-rs/...",
                "--",
                "--program-arg",
                env={"BAZEL_REPOSITORY_CACHE": "/tmp/bazel-repository"},
            ),
            [
                "bazel",
                "build",
                "//codex-rs/...",
                "--repository_cache=/tmp/bazel-repository",
                "--",
                "--program-arg",
            ],
        )

    def test_generic_mapping_outage_discards_partial_targets_for_local_retry(
        self,
    ) -> None:
        provider = " please contact support at https://buildbuddy.io/contact"
        outage = (
            "ERROR: Error computing the main repository mapping: "
            "RemoteExecutionCapabilitiesException: io.grpc.StatusRuntimeException: UNAVAILABLE:"
            + provider
        )
        for diagnostic, status, expected in (
            (outage, 1, True),
            (
                "ERROR: error loading package under directory '': "
                "no such package '@@rules_platform+//platform_data': "
                "RemoteExecutionCapabilitiesException: io.grpc.StatusRuntimeException: UNAVAILABLE:"
                + provider,
                1,
                True,
            ),
            (
                "ERROR: @llvm//config:experimental_stub_libgcc_s :: Error loading option "
                "@llvm//config:experimental_stub_libgcc_s: "
                "RemoteExecutionCapabilitiesException: io.grpc.StatusRuntimeException: UNAVAILABLE:"
                + provider,
                1,
                True,
            ),
            (
                "ERROR: D:/o/external/rules_rs++crate+crates/BUILD.bazel:6457:6:"
                " no such package '@@rules_rs++crate+crates__tonic-prost-0.14.3//': "
                "RemoteExecutionCapabilitiesException: io.grpc.StatusRuntimeException: UNAVAILABLE:"
                + provider,
                1,
                True,
            ),
            (
                "ERROR: bazel/rules/BUILD.bazel:10:25: Testing //bazel/rules:example failed: "
                "Failed to query remote execution capabilities: UNAVAILABLE:"
                + provider,
                1,
                True,
            ),
            (outage + "\nFAIL: //codex-rs:real_source_test", 1, False),
            (outage + "\nTIMEOUT: //codex-rs:real_source_test", 1, False),
            (outage + "\nerror[E0308]: mismatched types", 1, False),
            (outage.removesuffix(provider), 1, False),
            ("error: test returned UNAVAILABLE", 1, False),
            (
                "ERROR: Compilation failed: RemoteExecutionCapabilitiesException: "
                "io.grpc.StatusRuntimeException: UNAVAILABLE:" + provider,
                1,
                False,
            ),
            (outage, 0, False),
        ):
            with self.subTest(diagnostic=diagnostic, status=status):
                source = (
                    f"import sys; print('//:first'); "
                    f"print({diagnostic!r}, file=sys.stderr); sys.exit({status})"
                )
                output = io.BytesIO()
                with (
                    mock.patch.object(sys, "stdout", SimpleNamespace(buffer=output)),
                    mock.patch.object(sys, "stderr", io.StringIO()),
                ):
                    result = run_bazel_with_buildbuddy.run_with_generic_cache(
                        [sys.executable, "-c", source], os.environ
                    )
                self.assertEqual(result, (status, expected))
                self.assertEqual(
                    output.getvalue().splitlines(), [] if expected else [b"//:first"]
                )

    def test_source_failure_on_either_stream_prevents_generic_cache_fallback(
        self,
    ) -> None:
        outage = (
            "ERROR: Error computing the main repository mapping: "
            "RemoteExecutionCapabilitiesException: io.grpc.StatusRuntimeException: "
            "UNAVAILABLE: please contact support at https://buildbuddy.io/contact"
        )
        for diagnostic in (
            "FAIL: //codex-rs:real_source_test",
            "TIMEOUT: //codex-rs:real_source_test",
            "error[E0308]: mismatched types",
            "error: linking with rust-lld failed",
            "//codex-rs:real_source_test                 FAILED in 0.1s",
            "//codex-rs:real_source_test                 TIMEOUT in 60.0s",
            "//codex-rs:real_source_test        (cached) FAILED in 0.1s",
        ):
            for stream in ("stdout", "stderr"):
                with self.subTest(diagnostic=diagnostic, stream=stream):
                    source = (
                        "import sys; print('//:partial'); "
                        f"print({diagnostic!r}, file=sys.{stream}); "
                        f"print({outage!r}, file=sys.stderr); sys.exit(1)"
                    )
                    output = io.BytesIO()
                    with (
                        mock.patch.object(
                            sys, "stdout", SimpleNamespace(buffer=output)
                        ),
                        mock.patch.object(sys, "stderr", io.StringIO()),
                    ):
                        result = run_bazel_with_buildbuddy.run_with_generic_cache(
                            [sys.executable, "-c", source], os.environ
                        )
                    self.assertEqual(result, (1, False))
                    expected = ["//:partial"]
                    if stream == "stdout":
                        expected.append(diagnostic)
                    self.assertEqual(output.getvalue().decode().splitlines(), expected)

    def test_generic_outage_retries_complete_native_windows_build_without_key(
        self,
    ) -> None:
        args = [
            "wrapper",
            "test",
            "--config=ci-windows",
            "--platforms=//:windows_x86_64_msvc",
            "--",
            "//first:target",
            "//second:target",
        ]
        environment = {"RUNNER_OS": "Windows", "BUILDBUDDY_API_KEY": "fake-key"}

        def run_native(command, *, env, check):
            self.assertNotIn("BUILDBUDDY_API_KEY", env)
            self.assertFalse(check)
            self.assertIn("--platforms=//:windows_x86_64_msvc", command)
            self.assertIn(
                "--extra_toolchains=//:local_windows_msvc_cc_toolchain", command
            )
            self.assertFalse(any("buildbuddy" in argument for argument in command))
            name = next(
                part.split("=", 1)[1]
                for part in command
                if part.startswith("--target_pattern_file=")
            )
            self.assertEqual(Path(name).read_text().splitlines(), args[-2:])
            return SimpleNamespace(returncode=37)

        with (
            mock.patch.object(sys, "argv", args),
            mock.patch.object(os, "environ", environment),
            mock.patch.object(
                run_bazel_with_buildbuddy,
                "run_with_generic_cache",
                return_value=(1, True),
            ) as remote,
            mock.patch.object(subprocess, "run", side_effect=run_native) as native,
            mock.patch.object(sys, "stderr", io.StringIO()),
        ):
            with self.assertRaises(SystemExit) as result:
                run_bazel_with_buildbuddy.main()
        self.assertEqual(result.exception.code, 37)
        remote.assert_called_once()
        native.assert_called_once()

    def test_generic_cache_fallback_does_not_change_explicit_remote_options(
        self,
    ) -> None:
        environment = {"BUILDBUDDY_API_KEY": "fake-key"}
        for option in (
            "--remote_executor=grpcs://custom.example",
            "--remote_cache=grpcs://custom.example",
            "--config=buildbuddy-openai",
            "--config=remote",
            "--config=ci-linux",
        ):
            with (
                self.subTest(option=option),
                mock.patch.object(
                    sys, "argv", ["wrapper", "build", option, "//:example"]
                ),
                mock.patch.object(os, "environ", environment),
                mock.patch.object(
                    run_bazel_with_buildbuddy, "run_with_generic_cache"
                ) as retry,
                mock.patch.object(os, "execvpe") as execute,
                mock.patch.object(
                    subprocess, "run", return_value=SimpleNamespace(returncode=0)
                ) as run_native,
                mock.patch.object(sys, "stderr", io.StringIO()),
            ):
                if os.name == "nt":
                    with self.assertRaises(SystemExit) as result:
                        run_bazel_with_buildbuddy.main()
                    self.assertEqual(result.exception.code, 0)
                    command = run_native.call_args.args[0]
                    execute.assert_not_called()
                else:
                    run_bazel_with_buildbuddy.main()
                    command = execute.call_args.args[1]
                    run_native.assert_not_called()
                retry.assert_not_called()
                self.assertIn(option, command)

    def test_main_preserves_spaced_argument_and_child_exit_status(self) -> None:
        spaced_arg = (
            r"--test_env=PATH=C:\Program Files\PowerShell\7;C:\Program Files\Git\bin"
        )
        child_code = (
            f"import sys; sys.exit(37 if sys.argv[1] == {spaced_arg!r} else 91)"
        )
        env = os.environ.copy()
        env["CODEX_BAZEL_BIN"] = sys.executable
        env.pop("BAZEL_OUTPUT_USER_ROOT", None)
        env.pop("BUILDBUDDY_API_KEY", None)
        env.pop("GITHUB_ACTIONS", None)

        result = subprocess.run(
            [
                sys.executable,
                str(Path(run_bazel_with_buildbuddy.__file__)),
                "-c",
                child_code,
                spaced_arg,
            ],
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 37, result.stderr)

    def test_native_disk_cache_follows_ci_config_and_preserves_remote_policy(
        self,
    ) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BUILDBUDDY_API_KEY": "test-token",
            "BAZEL_DISK_CACHE": "/tmp/owned build cache",
        }
        command = run_bazel_with_buildbuddy.bazel_command(
            "build",
            "--config=ci-linux-native",
            "--config=argument-comment-lint",
            "--",
            "//codex-rs/...",
            env=env,
        )
        self.assertIn("--config=buildbuddy-generic-native", command)
        self.assertIn("--remote_header=x-buildbuddy-api-key=test-token", command)
        cache_arg = "--disk_cache=/tmp/owned build cache"
        self.assertGreater(
            command.index(cache_arg), command.index("--config=ci-linux-native")
        )
        self.assertLess(command.index(cache_arg), command.index("--"))
        self.assertEqual(command[command.index("--") + 1 :], ["//codex-rs/..."])

    def test_caller_disk_cache_settings_override_environment_default(self) -> None:
        for settings in (
            ["--disk_cache="],
            ["--disk_cache", ""],
            ["--disk_cache", "/caller cache"],
        ):
            with self.subTest(settings=settings):
                command = run_bazel_with_buildbuddy.bazel_command(
                    "build",
                    *settings,
                    "--",
                    "//codex-rs/...",
                    env={"BAZEL_DISK_CACHE": "/tmp/default-cache"},
                )
                self.assertEqual(
                    command, ["bazel", "build", *settings, "--", "//codex-rs/..."]
                )

    def test_private_native_disk_cache_precedes_program_arguments(self) -> None:
        for runner_os in ("Linux", "macOS"):
            for command in ("build", "test", "run", "coverage"):
                for api_key in ("", "fixture-key"):
                    with self.subTest(
                        runner_os=runner_os, command=command, keyed=bool(api_key)
                    ):
                        env = {
                            "GITHUB_ACTIONS": "true",
                            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
                            "RUNNER_OS": runner_os,
                            "BAZEL_NATIVE_DISK_CACHE": "/cache/native actions",
                            "BUILDBUDDY_API_KEY": api_key,
                        }
                        args = [
                            command,
                            "--config=ci-v8-native",
                            "//fixture:target",
                            "--",
                            "--disk_cache=/program/argument",
                            "--nodisk_cache",
                        ]
                        actual = (
                            run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                                args, env
                            )
                        )
                        separator = actual.index("--")
                        self.assertEqual(actual[separator:], args[-3:])
                        self.assertEqual(
                            [
                                arg
                                for arg in actual[:separator]
                                if arg.startswith("--disk_cache=")
                            ],
                            ["--disk_cache=/cache/native actions"],
                        )
                        self.assertIn("--config=ci-v8-native", actual[:separator])

    def test_private_native_disk_cache_preserves_explicit_caller_policy(self) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BAZEL_NATIVE_DISK_CACHE": "/restored/native",
        }
        for options in (
            ["--disk_cache=/caller/cache"],
            ["--disk_cache", "/caller/cache"],
            ["--disk_cache="],
            ["--disk_cache", ""],
            ["--nodisk_cache"],
        ):
            with self.subTest(options=options):
                args = ["build", "--config=ci-linux-native", *options, "//fixture:t"]
                actual = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                    args, env
                )
                self.assertEqual(actual, args)

    def test_native_disk_cache_requires_private_unix_action_execution(self) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BAZEL_NATIVE_DISK_CACHE": "/restored/native",
        }
        cases = [
            (["build", "--config=ci-linux-native"], {"GITHUB_ACTIONS": ""}),
            (
                ["build", "--config=ci-linux-native"],
                {"GITHUB_REPOSITORY": "openai/codex"},
            ),
            (["build", "--config=ci-windows"], {"RUNNER_OS": "Windows"}),
            (["build", "--config=ci-linux-native"], {"BAZEL_NATIVE_DISK_CACHE": ""}),
            (["build", "--config=caller-custom"], {}),
            (["build", "--config=remote"], {}),
            (
                [
                    "build",
                    "--config=ci-linux-native",
                    "--remote_executor=grpc://caller",
                ],
                {},
            ),
            *(
                ([command, "--config=ci-linux-native"], {})
                for command in ("query", "cquery", "aquery", "info", "shutdown")
            ),
        ]
        for args, overrides in cases:
            with self.subTest(args=args, overrides=overrides):
                actual = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                    args, env | overrides
                )
                self.assertFalse(
                    any(arg.startswith("--disk_cache=") for arg in actual), actual
                )

    def test_two_disk_cache_environments_preserve_generic_and_explicit_policy(self):
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BAZEL_DISK_CACHE": "/general/cache",
            "BAZEL_NATIVE_DISK_CACHE": "/native/fallback",
        }
        for options, expected in (
            ([], ["--disk_cache=/general/cache"]),
            (["--nodisk_cache"], ["--nodisk_cache"]),
            (["--disk_cache", "/caller/cache"], ["--disk_cache", "/caller/cache"]),
        ):
            with self.subTest(options=options):
                args = ["build", "--config=ci-linux-native", *options, "--", "//fixture:t"]
                self.assertEqual(
                    run_bazel_with_buildbuddy.bazel_args_with_remote_config(args, env),
                    ["build", "--config=ci-linux-native", *expected, "--", "//fixture:t"],
                )


if __name__ == "__main__":
    unittest.main()
