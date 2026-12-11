#!/usr/bin/env python3

import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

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
            (
                "WARNING: Uploading BEP referenced local file: UNAVAILABLE:" + provider,
                1,
                True,
            ),
            (
                "WARNING: Uploading BEP referenced local file: UNAVAILABLE:"
                + provider
                + "\nFAIL: //codex-rs:real_source_test",
                1,
                False,
            ),
            ("WARNING: Uploading BEP referenced local file: UNAVAILABLE", 1, False),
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
        environment = {
            "RUNNER_OS": "Windows",
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": run_bazel_with_buildbuddy.PRIVATE_CI_REPOSITORY,
            "BUILDBUDDY_API_KEY": "fake-key",
        }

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
        self.assertIn(
            "--config=buildbuddy-generic-native", remote.call_args.args[0]
        )
        native.assert_called_once()

    def test_generic_cache_fallback_does_not_change_explicit_remote_options(
        self,
    ) -> None:
        environment = {"BUILDBUDDY_API_KEY": "fake-key"}
        for option in (
            "--remote_executor=grpcs://custom.example",
            "--remote_cache=grpcs://custom.example",
            "--config=buildbuddy-openai",
            "--config=buildbuddy-generic",
            "--config=buildbuddy-generic-native",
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


if __name__ == "__main__":
    unittest.main()
