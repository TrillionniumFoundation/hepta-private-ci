#!/usr/bin/env python3

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import run_bazel_with_buildbuddy


class RunBazelWithBuildBuddyTest(unittest.TestCase):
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

    def test_keyless_invocation_keeps_local_ci_configuration(self) -> None:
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
            ["build", "--config=ci-bazel", "--", "//codex-rs/cli:codex"],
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

        self.assertIn("--host_platform=//:windows_x86_64_msvc", result)
        self.assertIn("--extra_execution_platforms=//:windows_x86_64_msvc", result)
        self.assertIn("--extra_toolchains=//:local_windows_msvc_cc_toolchain", result)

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
        self.assertNotIn("--host_platform=//:windows_x86_64_msvc", result)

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

        self.assertNotIn("--extra_execution_platforms=//:windows_x86_64_msvc", result)
        self.assertNotIn("--host_platform=//:windows_x86_64_msvc", result)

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

    def test_native_test_runner_strategies_keep_availability_and_exact_arguments(
        self,
    ) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BUILDBUDDY_API_KEY": "test-only-token",
        }
        for strategy in ("TestRunner=local", "TestRunner=sandboxed"):
            for options in ([f"--strategy={strategy}"], ["--strategy", strategy]):
                with self.subTest(strategy=strategy, options=options):
                    args = [
                        "test",
                        "--config=ci-linux-native",
                        *options,
                        "--nocache_test_results",
                        "--",
                        "//codex-rs/core:core-all-test",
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
                    self.assertEqual(
                        run_bazel_with_buildbuddy.remote_config(
                            ["test", "--config=ci-linux", *options], env
                        ),
                        "buildbuddy-generic-rbe",
                    )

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
            ["--strategy", "TestRunner=remote"],
            ["--strategy=TestRunner=dynamic"],
            ["--strategy=TestRunner=local,remote"],
            ["--strategy=CppCompile=local"],
            ["--strategy=TestRunner="],
            ["--strategy="],
            ["--strategy"],
            ["--strategy", "--"],
            ["--strategy=TestRunner=local", "--strategy=TestRunner=remote"],
            ["--strategy=TestRunner=remote", "--strategy=TestRunner=sandboxed"],
            ["--strategy=TestRunner=local", "--remote_executor=grpcs://caller.example"],
            ["--strategy=TestRunner=local", "--config=custom"],
            ["--strategy_regexp=.*=local"],
            ["--genrule_strategy=local"],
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

    def test_buildbuddy_wrapper_is_executable_on_posix(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX executable mode is not represented by Windows ACLs")
        script = Path(run_bazel_with_buildbuddy.__file__)
        self.assertTrue(os.access(script, os.X_OK), f"{script} must be executable")

    def test_private_native_v8_preserves_every_linux_pair_and_keyless_arguments(
        self,
    ) -> None:
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "TrillionniumFoundation/hepta-private-ci",
            "RUNNER_OS": "Linux",
            "BUILDBUDDY_API_KEY": "test-only-token",
            "CODEX_BAZEL_BIN": "test-bazel",
        }
        for platform, target, cpu in (
            ("linux_amd64", "x86_64-unknown-linux-gnu", "x64"),
            ("linux_arm64", "aarch64-unknown-linux-gnu", "arm64"),
            ("linux_amd64_musl", "x86_64-unknown-linux-musl", "x64"),
            ("linux_arm64_musl", "aarch64-unknown-linux-musl", "arm64"),
        ):
            for sandbox in (False, True):
                with self.subTest(target=target, sandbox=sandbox):
                    kind = "sandbox_release_pair" if sandbox else "release_pair"
                    suffix = target.replace("-", "_")
                    args = [
                        "--noexperimental_remote_repo_contents_cache",
                        "build",
                        f"--platforms=@llvm//platforms:{platform}",
                        "--config=rusty-v8-upstream-libcxx",
                        f"--config=v8-target-{cpu}",
                        f"//third_party/v8:rusty_v8_{kind}_{suffix}",
                        "--build_metadata=COMMIT_SHA=frozen-test-head",
                    ]
                    if not sandbox:
                        args.append("--config=v8-release-compat")
                    args.append("--config=ci-v8-native")
                    self.assertEqual(
                        run_bazel_with_buildbuddy.bazel_command(*args, env=env),
                        [
                            "test-bazel",
                            *args[:2],
                            "--config=buildbuddy-generic-native",
                            "--remote_header=x-buildbuddy-api-key=test-only-token",
                            *args[2:],
                        ],
                    )
                    self.assertEqual(
                        run_bazel_with_buildbuddy.bazel_command(
                            *args, env=env | {"BUILDBUDDY_API_KEY": ""}
                        ),
                        ["test-bazel", *args],
                    )


if __name__ == "__main__":
    unittest.main()
