#!/usr/bin/env python3

import unittest

import run_bazel_with_buildbuddy


class NativeWindowsMsvcToolchainTest(unittest.TestCase):
    def test_authenticated_native_msvc_uses_local_abi_with_remote_cache(self) -> None:
        for remote_name, repository in (
            ("buildbuddy-generic-native", "TrillionniumFoundation/hepta-private-ci"),
            ("buildbuddy-openai", "openai/codex"),
        ):
            for command in (
                "build",
                "test",
                "run",
                "coverage",
                "cquery",
                "aquery",
                "info",
            ):
                with self.subTest(remote_name=remote_name, command=command):
                    args = [
                        command,
                        "--config=ci-windows",
                        "--host_platform=//:local_windows_msvc",
                        "--platforms=//:windows_x86_64_msvc",
                        "--",
                        "//fake:target",
                    ]
                    original_args = args.copy()
                    result = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                        args,
                        {
                            "RUNNER_OS": "Windows",
                            "GITHUB_ACTIONS": "true",
                            "GITHUB_REPOSITORY": repository,
                            "GITHUB_EVENT_NAME": "push",
                            "BUILDBUDDY_API_KEY": "test-token",
                        },
                    )
                    self.assertEqual(
                        result,
                        [
                            command,
                            f"--config={remote_name}",
                            "--remote_header=x-buildbuddy-api-key=test-token",
                            "--extra_execution_platforms=//:windows_x86_64_msvc",
                            "--extra_toolchains=//:local_windows_msvc_cc_toolchain",
                            "--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0",
                            *original_args[1:],
                        ],
                    )
                    self.assertEqual(args, original_args)

    def test_cache_only_native_msvc_registers_matching_cc_for_both_hosts(self) -> None:
        original = [
            "test",
            "--config=ci-windows",
            "--host_platform=//:local_windows_msvc",
            "--platforms=//:windows_x86_64_msvc",
            "--",
            "//fake:target",
        ]
        for trusted_upstream in (False, True):
            env = {"RUNNER_OS": "Windows", "BUILDBUDDY_API_KEY": "test-token"}
            host = "generic"
            if trusted_upstream:
                env.update(
                    GITHUB_ACTIONS="true",
                    GITHUB_REPOSITORY="openai/codex",
                    GITHUB_EVENT_NAME="push",
                )
                host = "openai"
            with self.subTest(host=host):
                args = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                    original, env
                )
                self.assertEqual(
                    args,
                    [
                        "test",
                        f"--config=buildbuddy-{host}",
                        "--remote_header=x-buildbuddy-api-key=test-token",
                        "--extra_execution_platforms=//:windows_x86_64_msvc",
                        "--extra_toolchains=//:local_windows_msvc_cc_toolchain",
                        "--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0",
                        *original[1:],
                    ],
                )

    def test_cache_only_native_msvc_preserves_explicit_compiler_precedence(
        self,
    ) -> None:
        env = {"RUNNER_OS": "Windows", "BUILDBUDDY_API_KEY": "test-token"}
        explicit = [
            "build",
            "--platforms",
            "//:windows_x86_64_msvc",
            "--extra_toolchains=//custom:compiler",
            "--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=1",
        ]
        args = run_bazel_with_buildbuddy.bazel_args_with_remote_config(explicit, env)
        self.assertEqual(args[-4:], explicit[-4:])
        self.assertLess(
            args.index("--extra_toolchains=//:local_windows_msvc_cc_toolchain"),
            args.index("--extra_toolchains=//custom:compiler"),
        )
        self.assertLess(
            args.index("--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0"),
            args.index("--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=1"),
        )
        matching = [
            "build",
            "--platforms=//:windows_x86_64_msvc",
            "--extra_toolchains",
            "//custom:compiler,//:local_windows_msvc_cc_toolchain",
            "--repo_env",
            "BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0",
        ]
        actual = run_bazel_with_buildbuddy.bazel_args_with_remote_config(matching, env)
        self.assertEqual(
            actual,
            [
                "build",
                "--config=buildbuddy-generic",
                "--remote_header=x-buildbuddy-api-key=test-token",
                "--config=ci-windows",
                "--host_platform=//:windows_x86_64_msvc",
                "--extra_execution_platforms=//:windows_x86_64_msvc",
                *matching[1:],
            ],
        )

    def test_cache_credentials_do_not_change_unrelated_action_compilers(self) -> None:
        for runner, original in [
            ("Linux", ["build", "--platforms=//:windows_x86_64_msvc"]),
            ("Windows", ["query", "--platforms=//:windows_x86_64_msvc"]),
            ("Windows", ["run", "--", "--platforms=//:windows_x86_64_msvc"]),
            ("Windows", ["build", "--platforms=//:windows_x86_64_gnullvm"]),
        ]:
            with self.subTest(runner=runner, original=original):
                actual = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                    original,
                    {"RUNNER_OS": runner, "BUILDBUDDY_API_KEY": "test-token"},
                )
                self.assertEqual(
                    actual,
                    [
                        original[0],
                        "--config=buildbuddy-generic",
                        "--remote_header=x-buildbuddy-api-key=test-token",
                        *original[1:],
                    ],
                )

    def test_native_msvc_keeps_target_and_injects_matching_cc_toolchain(self) -> None:
        args = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
            [
                "build",
                "--config=ci-windows",
                "--host_platform=//:local_windows_msvc",
                "--platforms=//:windows_x86_64_msvc",
                "--",
                "//fake:target",
            ],
            {"RUNNER_OS": "Windows"},
        )

        self.assertIn("--extra_toolchains=//:local_windows_msvc_cc_toolchain", args)
        self.assertIn("--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0", args)
        self.assertIn("--platforms=//:windows_x86_64_msvc", args)
        self.assertNotIn("--platforms=//:windows_x86_64_gnullvm", args)
        self.assertNotIn("--config=ci-windows-cross", args)
        self.assertEqual(args[args.index("--") + 1 :], ["//fake:target"])

    def test_native_msvc_does_not_duplicate_explicit_toolchain_flags(self) -> None:
        args = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
            [
                "build",
                "--host_platform=//:local_windows_msvc",
                "--platforms=//:windows_x86_64_msvc",
                "--extra_toolchains=//:local_windows_msvc_cc_toolchain",
                "--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0",
                "//fake:target",
            ],
            {"RUNNER_OS": "Windows"},
        )

        self.assertEqual(
            args.count("--extra_toolchains=//:local_windows_msvc_cc_toolchain"), 1
        )
        self.assertEqual(
            args.count("--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0"), 1
        )

    def test_cached_native_msvc_preserves_cache_and_matching_native_abi(self) -> None:
        requested = [
            "--output_user_root=build root",
            "test",
            "--config=ci-windows",
            "--host_platform=//:local_windows_msvc",
            "--platforms",
            "//:windows_x86_64_msvc",
            "--",
            "//fake:target with spaces",
        ]
        actual = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
            requested,
            {"RUNNER_OS": "Windows", "BUILDBUDDY_API_KEY": "test-placeholder"},
        )
        self.assertEqual(
            actual,
            [
                requested[0],
                "test",
                "--config=buildbuddy-generic",
                "--remote_header=x-buildbuddy-api-key=test-placeholder",
                "--extra_execution_platforms=//:windows_x86_64_msvc",
                "--extra_toolchains=//:local_windows_msvc_cc_toolchain",
                "--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0",
                *requested[2:],
            ],
        )

    def test_cached_native_abi_does_not_leak_into_rbe_or_target_payload(self) -> None:
        requests = [
            [
                "build",
                "--config=ci-windows-cross",
                "--platforms=//:windows_x86_64_msvc",
                "--",
                "//fake:target",
            ],
            [
                "build",
                "--config=buildbuddy-generic-rbe",
                "--platforms=//:windows_x86_64_msvc",
                "--",
                "//fake:target",
            ],
            [
                "build",
                "--config=buildbuddy-openai-rbe",
                "--platforms=//:windows_x86_64_msvc",
                "--",
                "//fake:target",
            ],
            [
                "build",
                "--config",
                "remote",
                "--platforms=//:windows_x86_64_msvc",
                "--",
                "//fake:target",
            ],
            [
                "build",
                "--remote_executor=grpcs://executor.example.invalid",
                "--platforms=//:windows_x86_64_msvc",
                "--",
                "//fake:target",
            ],
            [
                "build",
                "--remote_executor",
                "grpcs://executor.example.invalid",
                "--platforms=//:windows_x86_64_msvc",
                "--",
                "//fake:target",
            ],
            ["run", "//fake:tool", "--", "--platforms=//:windows_x86_64_msvc"],
        ]
        for config in ("ci-linux", "ci-macos", "ci-v8", "ci-windows-cross"):
            requests.append(
                [
                    "build",
                    "--config",
                    config,
                    "--platforms=//:windows_x86_64_msvc",
                    "--",
                    "//fake:target",
                ]
            )
        for requested in requests:
            with self.subTest(requested=requested):
                actual = run_bazel_with_buildbuddy.bazel_args_with_remote_config(
                    requested,
                    {"RUNNER_OS": "Windows", "BUILDBUDDY_API_KEY": "test-placeholder"},
                )
                config = (
                    "--config=buildbuddy-generic-rbe"
                    if "--config=ci-windows-cross" in requested
                    else "--config=buildbuddy-generic"
                )
                self.assertEqual(
                    actual,
                    [
                        requested[0],
                        config,
                        "--remote_header=x-buildbuddy-api-key=test-placeholder",
                        *requested[1:],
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
        self.assertNotIn("--host_platform=//:local_windows_msvc", result)


if __name__ == "__main__":
    unittest.main()
