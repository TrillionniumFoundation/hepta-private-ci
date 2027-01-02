#!/usr/bin/env python3

import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from collections.abc import Mapping
from collections.abc import Sequence
from pathlib import Path
from tempfile import NamedTemporaryFile
from tempfile import TemporaryFile


OPENAI_REPOSITORY = "openai/codex"
# Remote configurations select cache/BES/download endpoints. Their -rbe forms
# also select the matching remote executor endpoint.
GENERIC_REMOTE_CONFIG = "buildbuddy-generic"
OPENAI_REMOTE_CONFIG = "buildbuddy-openai"
PRIVATE_CI_REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
PRIVATE_NATIVE_REMOTE_CONFIG = "buildbuddy-generic-native"
# Only these checked-in configurations preserve native execution. An unknown
# caller configuration keeps the original strict remote policy.
NATIVE_CI_CONFIGS = {
    "ci",
    "ci-bazel",
    "ci-linux-native",
    "ci-v8-native",
    "ci-macos-native",
    "ci-v8-native",
    "ci-windows",
    "clippy",
    "argument-comment-lint",
    "v8-release-compat",
    "v8-target-x64",
    "v8-target-arm64",
    "v8-native-mksnapshot",
    "rusty-v8-upstream-libcxx",
}
# These CI configurations require remote build execution. The wrapper supplies
# an RBE configuration, which also includes the common `remote` settings.
REMOTE_EXECUTION_CONFIGS = {
    "--config=ci-linux",
    "--config=ci-macos",
    "--config=ci-v8",
    "--config=ci-windows-cross",
}
# A keyless Windows cross build must reconstruct the local half of the split
# declared by `ci-windows-cross`: MSVC executes host-loaded actions while the
# target remains GNU LLVM. The custom test toolchain is required because Bazel
# otherwise insists that a test's execution and target platforms are equal.
LOCAL_WINDOWS_MSVC_EXEC_PLATFORM = "//:windows_x86_64_msvc"
LOCAL_WINDOWS_MSVC_CC_TOOLCHAIN = "//:local_windows_msvc_cc_toolchain"
LOCAL_WINDOWS_GNULLVM_TEST_TOOLCHAIN = "//:windows_gnullvm_tests_on_msvc_host_toolchain"
# Honor either explicit setting so the wrapper never overrides the caller's
# choice when it supplies the CI default below.
REMOTE_REPO_CONTENTS_CACHE_STARTUP_OPTIONS = {
    "--experimental_remote_repo_contents_cache",
    "--noexperimental_remote_repo_contents_cache",
}


def startup_args(args: Sequence[str], env: Mapping[str, str]) -> list[str]:
    """Return shared startup options that are missing from a Bazel invocation.

    Bazel startup options must precede the command, and changing them restarts
    the server and discards its analysis cache. GitHub Actions invokes Bazel
    through several helpers, so normalize their startup options here while
    preserving any explicit choice made by the caller.
    """
    command_idx = next(
        (idx for idx, arg in enumerate(args) if not arg.startswith("-")),
        len(args),
    )
    configured_startup_args = args[:command_idx]
    injected_args = []

    output_user_root = env.get("BAZEL_OUTPUT_USER_ROOT")
    if output_user_root and not any(
        arg.startswith("--output_user_root=") for arg in configured_startup_args
    ):
        injected_args.append(f"--output_user_root={output_user_root}")

    if env.get("GITHUB_ACTIONS") == "true" and not any(
        arg in REMOTE_REPO_CONTENTS_CACHE_STARTUP_OPTIONS
        for arg in configured_startup_args
    ):
        # Work around Bazel 9 overlay materialization failures seen in CI. This
        # disables only the startup-level repo contents cache; keyed runs still
        # use BuildBuddy.
        injected_args.append("--noexperimental_remote_repo_contents_cache")

    return injected_args


# Only authenticated workflow runs executing trusted upstream code may use the
# OpenAI BuildBuddy host. A pull request event without proof that its head is
# in the upstream repository fails closed to the generic host.
def is_trusted_upstream_run(env: Mapping[str, str]) -> bool:
    # `GITHUB_REPOSITORY` is easy to set locally. Requiring GitHub's workflow
    # marker prevents a local command from opting itself into the OpenAI host.
    if (
        env.get("GITHUB_ACTIONS") != "true"
        or env.get("GITHUB_REPOSITORY") != OPENAI_REPOSITORY
    ):
        return False
    # Non-PR workflow runs in `openai/codex` execute upstream refs, so they are
    # trusted. Fork code reaches these workflows only through pull requests.
    if env.get("GITHUB_EVENT_NAME") != "pull_request":
        return True

    event_path = env.get("GITHUB_EVENT_PATH")
    if not event_path:
        return False
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False

    try:
        return event["pull_request"]["head"]["repo"]["fork"] is False
    except (KeyError, TypeError):
        return False


def uses_openai_host(env: Mapping[str, str]) -> bool:
    return bool(env.get("BUILDBUDDY_API_KEY")) and is_trusted_upstream_run(env)


def uses_remote_execution(args: Sequence[str]) -> bool:
    try:
        separator_idx = args.index("--")
    except ValueError:
        separator_idx = len(args)
    return any(arg in REMOTE_EXECUTION_CONFIGS for arg in args[:separator_idx])


def is_private_managed_invocation(
    args: Sequence[str], env: Mapping[str, str], *, allowed_configs: set[str]
) -> bool:
    """Keep availability defaults out of caller-owned remote policies."""
    if (
        env.get("GITHUB_ACTIONS") != "true"
        or env.get("GITHUB_REPOSITORY") != PRIVATE_CI_REPOSITORY
        or env.get("RUNNER_OS") not in {"Linux", "macOS", "Windows"}
    ):
        return False

    prefix = args[: args.index("--")] if "--" in args else args
    for idx, arg in enumerate(prefix):
        option, separator, value = arg.partition("=")
        if option == "--config":
            if not separator:
                if idx + 1 == len(prefix):
                    return False
                value = prefix[idx + 1]
            if value not in allowed_configs:
                return False
        if option == "--strategy":
            strategy = (
                value
                if separator
                else (prefix[idx + 1] if idx + 1 < len(prefix) else "")
            )
            # These two checked-in Linux steps keep TestRunner on the host.
            # They still need the native cache-only availability profile.
            if env.get("RUNNER_OS") == "Linux" and strategy in {
                "TestRunner=local",
                "TestRunner=sandboxed",
            }:
                continue
            return False
        if option in {
            "--bazelrc",
            "--strategy_regexp",
            "--spawn_strategy",
            "--genrule_strategy",
        }:
            return False
        if option.startswith(
            (
                "--remote_",
                "--noremote_",
                "--experimental_remote_",
                "--noexperimental_remote_",
                "--incompatible_remote_",
                "--noincompatible_remote_",
                "--bes_",
                "--nobes_",
            )
        ) and option not in {
            "--experimental_remote_repo_contents_cache",
            "--noexperimental_remote_repo_contents_cache",
            "--remote_download_outputs",
            "--remote_download_minimal",
            "--remote_download_toplevel",
            "--remote_download_all",
        }:
            return False
    return True


def remote_config(args: Sequence[str], env: Mapping[str, str]) -> str | None:
    if not env.get("BUILDBUDDY_API_KEY"):
        return None

    config = OPENAI_REMOTE_CONFIG if uses_openai_host(env) else GENERIC_REMOTE_CONFIG
    if uses_remote_execution(args):
        config += "-rbe"
    elif config == GENERIC_REMOTE_CONFIG and is_private_managed_invocation(
        args, env, allowed_configs=NATIVE_CI_CONFIGS
    ):
        config = PRIVATE_NATIVE_REMOTE_CONFIG
    return config


def option_contains_value(args: Sequence[str], option: str, value: str) -> bool:
    """Return whether a repeatable Bazel option already contains `value`."""
    for idx, arg in enumerate(args):
        encoded: str | None = None
        if arg == option and idx + 1 < len(args):
            encoded = args[idx + 1]
        elif arg.startswith(f"{option}="):
            encoded = arg.split("=", 1)[1]
        if encoded is not None and value in encoded.split(","):
            return True
    return False


def bazel_args_without_remote_execution(
    args: Sequence[str], env: Mapping[str, str]
) -> list[str]:
    """Remove credentialed RBE configs and select a coherent local Windows ABI.

    The pinned hermetic LLVM toolchain builds GNU Windows target C/C++ inputs,
    while native MSVC Rust targets and host-loaded proc macros must consume
    archives produced by the installed MSVC compiler. A keyless cross request
    therefore pairs an MSVC host/exec platform with a gnullvm target. A native
    MSVC request keeps its MSVC target and receives the same ABI-scoped local
    C/C++ toolchain. Explicit platform choices and arguments after ``--``
    remain owned by the caller.
    """
    try:
        separator_idx = args.index("--")
    except ValueError:
        separator_idx = len(args)

    prefix = list(args[:separator_idx])
    requested_windows_cross = "--config=ci-windows-cross" in prefix
    requested_native_windows_msvc = option_contains_value(
        prefix, "--platforms", "//:windows_x86_64_msvc"
    )
    # ci-macos contains only the common CI flags and local TestRunner policy;
    # authenticated endpoints come from the separately injected BuildBuddy
    # configs. Keep that base on macOS even when no API key is available.
    local_configs = {"--config=ci-macos"} if env.get("RUNNER_OS") == "macOS" else set()
    prefix = [
        arg
        for arg in prefix
        if arg not in REMOTE_EXECUTION_CONFIGS or arg in local_configs
    ]
    suffix = list(args[separator_idx:])
    if env.get("RUNNER_OS") != "Windows":
        return [*prefix, *suffix]

    command_idx = next(
        (idx for idx, arg in enumerate(prefix) if not arg.startswith("-")),
        None,
    )
    # Queries and administrative commands do not configure build actions.
    # Do not inject CI build options or runtime skip filters into those calls.
    if command_idx is None or prefix[command_idx] not in {
        "build",
        "test",
        "run",
        "coverage",
        "cquery",
        "aquery",
        "info",
    }:
        return [*prefix, *suffix]

    injected_args: list[str] = []
    if "--config=ci-windows" not in prefix and (
        requested_windows_cross
        or not any(arg.startswith("--config=") for arg in prefix)
    ):
        injected_args.append("--config=ci-windows")
    if requested_windows_cross:
        for option, platform in (
            ("--host_platform", "//:local_windows_msvc"),
            ("--platforms", "//:windows_x86_64_gnullvm"),
        ):
            if not any(arg == option or arg.startswith(f"{option}=") for arg in prefix):
                injected_args.append(f"{option}={platform}")
        for option, value in (
            ("--extra_execution_platforms", LOCAL_WINDOWS_MSVC_EXEC_PLATFORM),
            ("--extra_toolchains", LOCAL_WINDOWS_GNULLVM_TEST_TOOLCHAIN),
        ):
            if not option_contains_value(prefix, option, value):
                injected_args.append(f"{option}={value}")

    if (
        requested_native_windows_msvc
        and not requested_windows_cross
        and not uses_remote_execution(args)
        and not any(
            arg == "--remote_executor" or arg.startswith("--remote_executor=")
            for arg in prefix
        )
    ):
        # A local MSVC target needs a matching host and an ABI-qualified
        # execution platform. Explicit remote execution remains caller-owned.
        if not any(
            arg == "--host_platform" or arg.startswith("--host_platform=")
            for arg in prefix
        ):
            injected_args.append("--host_platform=//:local_windows_msvc")
        if not option_contains_value(
            prefix, "--extra_execution_platforms", LOCAL_WINDOWS_MSVC_EXEC_PLATFORM
        ):
            injected_args.append(
                f"--extra_execution_platforms={LOCAL_WINDOWS_MSVC_EXEC_PLATFORM}"
            )

    if requested_windows_cross or requested_native_windows_msvc:
        # Keep native archives on the same ABI as the Rust action that links
        # them. Without this bounded override, globally registered hermetic
        # LLVM can produce MinGW objects for an MSVC Rust target.
        for option, value in (
            ("--extra_toolchains", LOCAL_WINDOWS_MSVC_CC_TOOLCHAIN),
            ("--repo_env", "BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=0"),
        ):
            if not option_contains_value(prefix, option, value):
                injected_args.append(f"{option}={value}")

    # Put defaults before caller options so a CI config cannot override an
    # explicit per-job cache path (or other later command-line setting).
    # Later --extra_toolchains also take precedence over the fallback compiler.
    return [
        *prefix[: command_idx + 1],
        *injected_args,
        *prefix[command_idx + 1 :],
        *suffix,
    ]


def bazel_args_with_remote_config(
    args: Sequence[str], env: Mapping[str, str]
) -> list[str]:
    command_idx = next(
        (idx for idx, arg in enumerate(args) if not arg.startswith("-")),
        None,
    )
    if command_idx is None:
        raise ValueError("expected a Bazel command")

    config = remote_config(args, env)
    if config is None:
        configured_args = bazel_args_without_remote_execution(args, env)
    else:
        configuration_args = args[: args.index("--")] if "--" in args else args
        if (
            env.get("RUNNER_OS") == "Windows"
            and not uses_remote_execution(args)
            and not any(
                option_contains_value(configuration_args, "--config", name)
                for name in (
                    *(
                        option.removeprefix("--config=")
                        for option in REMOTE_EXECUTION_CONFIGS
                    ),
                    "remote",
                    f"{GENERIC_REMOTE_CONFIG}-rbe",
                    f"{OPENAI_REMOTE_CONFIG}-rbe",
                )
            )
            and not any(
                arg == "--remote_executor" or arg.startswith("--remote_executor=")
                for arg in configuration_args
            )
            and option_contains_value(
                configuration_args, "--platforms", "//:windows_x86_64_msvc"
            )
        ):
            # Authentication selects cache/BES endpoints, not the native ABI.
            # Cache-only MSVC builds need the same existing local C/C++ toolchain
            # as keyless builds; credentialed RBE configurations stay unchanged.
            args = bazel_args_without_remote_execution(args, env)
        # `remote_config()` returns a configuration only when this key is present.
        api_key = env["BUILDBUDDY_API_KEY"]
        remote_args = [
            f"--config={config}",
            f"--remote_header=x-buildbuddy-api-key={api_key}",
        ]
        if config == f"{GENERIC_REMOTE_CONFIG}-rbe" and is_private_managed_invocation(
            args,
            env,
            allowed_configs=NATIVE_CI_CONFIGS
            | {option.removeprefix("--config=") for option in REMOTE_EXECUTION_CONFIGS},
        ):
            # Repository downloads can use their original URLs and checksums
            # when BuildBuddy's downloader/capabilities endpoint is unavailable.
            # Keep the selected remote executor, action cache, BES and exit status.
            remote_args.append("--experimental_remote_downloader_local_fallback")

        # Insert immediately after the Bazel command. This keeps wrapper-added
        # options out of positional payloads and lets later CI configs override
        # shared RBE defaults such as the Windows cross-compilation exec platforms.
        configured_args = [
            *args[: command_idx + 1],
            *remote_args,
            *args[command_idx + 1 :],
        ]

    try:
        separator_idx = configured_args.index("--")
    except ValueError:
        separator_idx = len(configured_args)

    cache_args = [
        f"{option_prefix}{env[env_name]}"
        for env_name, option_prefix in (
            ("BAZEL_REPO_CONTENTS_CACHE", "--repo_contents_cache="),
            ("BAZEL_REPOSITORY_CACHE", "--repository_cache="),
            ("BAZEL_DISK_CACHE", "--disk_cache="),
        )
        if env.get(env_name)
        and not (
            env_name == "BAZEL_DISK_CACHE"
            and "--nodisk_cache" in configured_args[:separator_idx]
        )
        and not any(
            arg == option_prefix.removesuffix("=") or arg.startswith(option_prefix)
            for arg in configured_args[:separator_idx]
        )
    ]
    native_disk_cache = env.get("BAZEL_NATIVE_DISK_CACHE")
    if (
        native_disk_cache
        and args[command_idx] in {"build", "test", "run", "coverage"}
        and env.get("RUNNER_OS") in {"Linux", "macOS"}
        and is_private_managed_invocation(args, env, allowed_configs=NATIVE_CI_CONFIGS)
        and not any(
            arg.split("=", 1)[0] in {"--disk_cache", "--nodisk_cache"}
            for arg in [*configured_args[:separator_idx], *cache_args]
        )
    ):
        # Keep caller cache options, explicit opt-outs, and general defaults
        # ahead of this private native action-cache fallback.
        cache_args.append(f"--disk_cache={native_disk_cache}")

    return [
        *configured_args[:separator_idx],
        *cache_args,
        *configured_args[separator_idx:],
    ]


def bazel_command(*args: str, env: Mapping[str, str] | None = None) -> list[str]:
    env = os.environ if env is None else env
    bazel = env.get("CODEX_BAZEL_BIN", "bazel")
    return [bazel, *startup_args(args, env), *bazel_args_with_remote_config(args, env)]


def invocation_args(args: Sequence[str]) -> list[str]:
    """Decode the shell's lossless transport before resolving Bazel options."""
    if not args or args[0] != "--wrapper-args-file":
        return list(args)
    if len(args) != 2:
        raise ValueError("expected exactly one wrapper argument file")
    encoded = Path(args[1]).read_bytes()
    if not encoded.endswith(b"\0"):
        raise ValueError("wrapper argument file is missing its final delimiter")
    return [arg.decode("utf-8") for arg in encoded[:-1].split(b"\0")]


@contextmanager
def windows_target_patterns(args: Sequence[str], env: Mapping[str, str]):
    """Keep a complete target roster out of the native Bazel command line."""
    command = next((arg for arg in args[1:] if not arg.startswith("-")), None)
    if (
        (os.name != "nt" and env.get("RUNNER_OS") != "Windows")
        or command not in {"build", "test", "coverage"}
        or "--" not in args
    ):
        yield list(args), None
        return
    separator = args.index("--")
    if any(
        arg == "--target_pattern_file" or arg.startswith("--target_pattern_file=")
        for arg in args[:separator]
    ):
        # A caller's pattern file owns its selection semantics. Let Bazel
        # validate combinations with positional patterns instead of replacing
        # that file with a wrapper-generated roster.
        yield list(args), None
        return
    targets = args[separator + 1 :]
    if not targets:
        yield list(args), None
        return
    if any("\n" in target or "\r" in target for target in targets):
        raise ValueError("Bazel target patterns cannot contain line breaks")
    # Bazel reads one UTF-8 pattern per line, including exclusion patterns.
    # Keep the file until the real child retires, even when it reports failure.
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", delete=False
    ) as output:
        path = Path(output.name)
        output.writelines(f"{target}\n" for target in targets)
    try:
        yield [*args[:separator], f"--target_pattern_file={path}"], path
    finally:
        path.unlink()


def is_source_failure(line: str) -> bool:
    return line.startswith(("FAIL:", "TIMEOUT:", "error[", "error:")) or bool(
        re.match(r"^//\S+\s+(?:\(cached\)\s+)?(?:FAILED|TIMEOUT)\b", line)
    )


def run_with_generic_cache(
    command: Sequence[str], env: Mapping[str, str]
) -> tuple[int, bool]:
    """Identify a generic cache outage without retrying a failed source test."""
    unavailable = False
    source_failed = False
    # A failed query can emit a partial target list. Only the chosen attempt may
    # put its stdout into the caller's query/shard pipeline.
    with TemporaryFile() as output:
        with subprocess.Popen(
            command,
            env=env,
            stdout=output,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
        ) as process:
            assert process.stderr is not None
            for line in process.stderr:
                print(line, file=sys.stderr, end="", flush=True)
                if is_source_failure(line):
                    source_failed = True
                if (
                    line.startswith("ERROR:")
                    and "https://buildbuddy.io/contact" in line
                    and (
                        (
                            "RemoteExecutionCapabilitiesException:" in line
                            and "StatusRuntimeException: UNAVAILABLE:" in line
                            and (
                                "Error computing the main repository mapping:" in line
                                or "Error loading option @" in line
                                or "no such package '@@" in line
                            )
                        )
                        or (
                            " failed: Failed to query remote execution capabilities: UNAVAILABLE:"
                            in line
                        )
                    )
                ):
                    unavailable = True
            status = process.wait()
        if status > 0 and unavailable and not source_failed:
            # Bazel test summaries and compiler diagnostics can also be on
            # stdout. Keep those failures terminal before discarding a partial
            # query result or trying the native command without the cache.
            output.seek(0)
            source_failed = any(
                is_source_failure(line.decode("utf-8", errors="replace"))
                for line in output
            )
        retry_local = status > 0 and unavailable and not source_failed
        if not retry_local:
            output.seek(0)
            shutil.copyfileobj(output, sys.stdout.buffer)
        return status, retry_local


def main() -> None:
    args = invocation_args(sys.argv[1:])
    env = os.environ
    config = remote_config(args, env)
    command_name = next((arg for arg in args if not arg.startswith("-")), None)
    if config is None:
        print(
            "BuildBuddy key unavailable; using local Bazel configuration.",
            file=sys.stderr,
        )
    else:
        host_description = "OpenAI tenant" if uses_openai_host(env) else "generic"
        print(
            f"Using {host_description} BuildBuddy configuration: {config}.",
            file=sys.stderr,
        )

    prefix = args[: args.index("--")] if "--" in args else args
    explicit_remote = any(
        arg.split("=", 1)[0]
        in {
            "--remote_executor",
            "--remote_cache",
            "--experimental_remote_downloader",
            "--bes_backend",
            "--remote_header",
        }
        for arg in prefix
    ) or any(
        option_contains_value(prefix, "--config", name)
        for name in (
            "remote",
            "buildbuddy-generic-rbe",
            "buildbuddy-openai",
            "buildbuddy-openai-rbe",
        )
    )
    if (
        config == GENERIC_REMOTE_CONFIG
        and not explicit_remote
        and command_name
        in {
            "build",
            "test",
            "coverage",
            "query",
            "cquery",
            "aquery",
        }
    ):
        with windows_target_patterns(bazel_command(*args, env=env), env) as (
            command,
            _,
        ):
            status, retry_local = run_with_generic_cache(command, env)
        if not retry_local:
            raise SystemExit(status)
        # Only our generic cache-only requests can fail over. Preserve the
        # complete roster, local execution policies and target ABI.
        print(
            "Generic BuildBuddy is unavailable; retrying native Bazel without its cache or downloader.",
            file=sys.stderr,
            flush=True,
        )
        env = env.copy()
        env.pop("BUILDBUDDY_API_KEY", None)

    with windows_target_patterns(bazel_command(*args, env=env), env) as (
        command,
        target_file,
    ):
        if os.name == "nt" or target_file is not None:
            # Wait for the real child so its pattern file stays available and
            # its failure status reaches CI without CRT exec argument splitting.
            result = subprocess.run(command, env=env, check=False)
            raise SystemExit(result.returncode)

        os.execvpe(command[0], command, env)


if __name__ == "__main__":
    main()
