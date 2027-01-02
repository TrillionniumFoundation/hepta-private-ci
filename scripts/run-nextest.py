#!/usr/bin/env python3
"""Avoid unrelated all-feature metadata downloads for scoped workspace tests.

Cargo still builds the requested targets and features. Dependency-graph filters,
workspace runs and reused builds retain nextest's normal metadata path.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

try:
    import tomllib
except ImportError:
    # The scripts package supports Python 3.10. Missing parsing support keeps
    # nextest's ordinary metadata path rather than adding a runtime dependency.
    tomllib = None


MAX_CONFIG_BYTES = 1024 * 1024


class GraphFreeFilter:
    """Recognize a bounded, graph-free subset of nextest's filterset grammar.

    This only selects a metadata strategy. Nextest still parses and evaluates
    the original expression. Unknown predicates, default-filter expansion and
    opaque syntax keep full metadata. Matcher contents are never predicates.
    """

    matchers = {"test", "package", "binary", "binary_id", "kind", "platform"}

    def __init__(self, expression):
        self.expression = expression
        self.offset = 0

    def skip_space(self):
        while (
            self.offset < len(self.expression)
            and self.expression[self.offset].isspace()
        ):
            self.offset += 1

    def token(self, token):
        self.skip_space()
        if not self.expression.startswith(token, self.offset):
            return False
        end = self.offset + len(token)
        if token.isalpha() and end < len(self.expression):
            if self.expression[end].isalnum() or self.expression[end] == "_":
                return False
        self.offset = end
        return True

    def expression_node(self, depth=0):
        if depth > 64 or not self.atom(depth):
            return False
        while any(
            self.token(operator) for operator in ("&", "|", "+", "-", "and", "or")
        ):
            if not self.atom(depth):
                return False
        return True

    def atom(self, depth):
        if self.token("!") or self.token("not"):
            return self.atom(depth + 1) if depth < 64 else False
        if self.token("("):
            return self.expression_node(depth + 1) and self.token(")")
        self.skip_space()
        start = self.offset
        while self.offset < len(self.expression) and (
            self.expression[self.offset].isalnum()
            or self.expression[self.offset] == "_"
        ):
            self.offset += 1
        name = self.expression[start : self.offset]
        if name not in self.matchers | {"all", "none"} or not self.token("("):
            return False
        if name in {"all", "none"}:
            return self.token(")")
        return self.matcher() and self.token(")")

    def matcher(self):
        self.skip_space()
        start = self.offset
        if self.offset < len(self.expression) and self.expression[self.offset] == "/":
            # Regex parentheses, commas and words such as deps are matcher data.
            self.offset += 1
            escaped = False
            while self.offset < len(self.expression):
                char = self.expression[self.offset]
                self.offset += 1
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == "/":
                    return self.offset > start + 2
            return False
        while self.offset < len(self.expression):
            char = self.expression[self.offset]
            if char == ")":
                return bool(self.expression[start : self.offset].strip().lstrip("=~#"))
            if char in "(,":
                return False
            self.offset += 1
            if char != "\\":
                continue
            if self.offset >= len(self.expression):
                return False
            escape = self.expression[self.offset]
            self.offset += 1
            if escape in "nrt\\/),":
                continue
            if escape != "u" or not self.expression.startswith("{", self.offset):
                return False
            end = self.expression.find("}", self.offset + 1)
            digits = self.expression[self.offset + 1 : end] if end >= 0 else ""
            if not re.fullmatch(r"[0-9a-fA-F]{1,6}", digits):
                return False
            scalar = int(digits, 16)
            if scalar > 0x10FFFF or 0xD800 <= scalar <= 0xDFFF:
                return False
            self.offset = end + 1
        return False

    def recognized(self):
        if not self.expression or len(self.expression) > 16384:
            return False
        if not self.expression_node():
            return False
        self.skip_space()
        return self.offset == len(self.expression)


def graph_free_filter(expression):
    return GraphFreeFilter(expression).recognized()


def filtersets(args):
    """Extract explicit -E forms without interpreting arguments after --."""
    expressions = []
    index = 0
    while index < len(args) and args[index] != "--":
        arg = args[index]
        if arg in {"-E", "--filterset"}:
            index += 1
            if index >= len(args) or args[index] == "--":
                return None
            expressions.append(args[index])
        elif arg.startswith("--filterset="):
            expressions.append(arg.split("=", 1)[1])
        elif arg.startswith("-E"):
            expressions.append(arg[2:].removeprefix("="))
        index += 1
    return expressions


def scoped_packages(args):
    packages = []
    for index, arg in enumerate(args):
        if arg == "--":
            break
        if arg in {"-p", "--package"}:
            if index + 1 >= len(args):
                return []
            packages.append(args[index + 1])
        elif arg.startswith("--package="):
            packages.append(arg.split("=", 1)[1])
        elif arg.startswith("-p") and not arg.startswith("--"):
            packages.append(arg[2:])
    return packages


def explicit_config_file(args):
    """Return one repository config selector, without consuming test args."""
    selected = None
    index = 0
    while index < len(args) and args[index] != "--":
        arg = args[index]
        if arg == "--config-file":
            index += 1
            if index == len(args):
                return False, None
            value = args[index]
        elif arg.startswith("--config-file="):
            value = arg.split("=", 1)[1]
        else:
            index += 1
            continue
        if selected is not None or not value or value.startswith("-"):
            return False, None
        selected = value
        index += 1
    return True, selected


def graph_free_config_document(document):
    """Admit a small known schema; nextest still owns all config semantics."""

    def table(value, fields):
        return (
            isinstance(value, dict)
            and value.keys() <= fields.keys()
            and all(fields[key](item) for key, item in value.items())
        )

    def text(value):
        return isinstance(value, str) and bool(value.strip())

    def nonnegative(value):
        return type(value) is int and value >= 0

    def positive(value):
        return type(value) is int and value > 0

    def expression(value):
        return isinstance(value, str) and graph_free_filter(value)

    def slow_timeout(value):
        return (
            table(value, {"period": text, "terminate-after": positive})
            and "period" in value
        )

    def overrides(value):
        fields = {
            "filter": expression,
            "platform": text,
            "test-group": text,
            "slow-timeout": slow_timeout,
            "retries": nonnegative,
            "threads-required": lambda value: (
                positive(value) or value == "num-test-threads"
            ),
        }
        return (
            isinstance(value, list)
            and len(value) <= 4096
            and all(table(item, fields) and "filter" in item for item in value)
        )

    def profiles(value):
        fields = {
            "inherits": text,
            "default-filter": expression,
            "slow-timeout": slow_timeout,
            "retries": nonnegative,
            "junit": lambda item: table(item, {"path": text}),
            "overrides": overrides,
        }
        return (
            isinstance(value, dict)
            and len(value) <= 256
            and all(text(name) and table(item, fields) for name, item in value.items())
        )

    def groups(value):
        return (
            isinstance(value, dict)
            and len(value) <= 1024
            and all(
                text(name)
                and table(item, {"max-threads": positive})
                and "max-threads" in item
                for name, item in value.items()
            )
        )

    return table(
        document,
        {
            "store": lambda item: table(item, {"dir": text}),
            "profile": profiles,
            "test-groups": groups,
        },
    )


def graph_free_config_file(path, *, required=False, user=False):
    if tomllib is None:
        return False
    try:
        with path.open("rb") as source:
            data = source.read(MAX_CONFIG_BYTES + 1)
        if len(data) > MAX_CONFIG_BYTES:
            return False
        document = tomllib.loads(data.decode("utf-8"))
    except FileNotFoundError:
        return not required
    except (OSError, UnicodeError, ValueError, RecursionError):
        return False
    # User settings are a separate schema, with experimental/UI/recording
    # behavior. Do not infer that an unexamined user layer is graph-free.
    return document == {} if user else graph_free_config_document(document)


def default_user_config_paths():
    paths = []
    try:
        if sys.platform == "win32":
            appdata = os.environ.get("APPDATA")
            if not appdata or not Path(appdata).is_absolute():
                return None
            paths.append(Path(appdata) / "nextest/config.toml")
        xdg = os.environ.get("XDG_CONFIG_HOME")
        if xdg is not None and (not xdg or not Path(xdg).is_absolute()):
            return None
        directory = Path(xdg) if xdg is not None else Path.home() / ".config"
        paths.append(directory / "nextest/config.toml")
    except (OSError, RuntimeError):
        return None
    return paths


def graph_free_configuration(args, cwd, workspace_root=None):
    valid, explicit = explicit_config_file(args)
    if not valid or tomllib is None:
        return False
    # An explicit user config remains an ordinary/full invocation, like the
    # existing --user-config-file and --tool-config-file options.
    if "NEXTEST_USER_CONFIG_FILE" in os.environ:
        return False
    user_paths = default_user_config_paths()
    if user_paths is None or not all(
        graph_free_config_file(path, user=True) for path in user_paths
    ):
        return False
    if explicit is not None:
        return graph_free_config_file(cwd / explicit, required=True)
    repo_config = Path(__file__).resolve().parents[1] / "codex-rs/.config/nextest.toml"
    configs = [cwd / ".config/nextest.toml", repo_config]
    if workspace_root is not None:
        configs.append(workspace_root / ".config/nextest.toml")
    return all(graph_free_config_file(path) for path in configs)


def use_scoped_metadata(args, cwd):
    if os.environ.get("HEPTA_NEXTTEST_FULL_METADATA") == "1":
        return False
    if not scoped_packages(args):
        return False
    expressions = filtersets(args)
    if expressions is None or not all(
        graph_free_filter(expression) for expression in expressions
    ):
        return False
    full_metadata_options = {
        "--workspace",
        "--all",
        "--all-features",
        "--exclude",
        "--cargo-metadata",
        "--binaries-metadata",
        "--archive-file",
        "--workspace-remap",
        "--tool-config-file",
        "--user-config-file",
        "--config",
        "-Z",
        "--help",
        "-h",
        "--unit-graph",
    }
    cargo_args = args[: args.index("--") if "--" in args else len(args)]
    for index, arg in enumerate(cargo_args):
        option = arg.split("=", 1)[0]
        if option in full_metadata_options or arg.startswith("-Z"):
            return False
        if arg == "--manifest-path" and (
            index + 1 == len(cargo_args) or cargo_args[index + 1].startswith("-")
        ):
            return False
    # Every profile/override is inspected even with --ignore-default-filter.
    # Parsed TOML prevents escaped graph predicates from evading the check.
    return graph_free_configuration(args, cwd)


# This std-only workspace target shares the original proposer source and Cargo
# profiles without introducing a Neuron -> worker -> Neuron dependency.
JOINT_HELPER_PACKAGE = "codex-hepta-joint-propose-helper"
JOINT_HELPER_BINARY = "hepta-joint-propose-qualification"
MAX_HELPER_METADATA_BYTES = 4 * 1024 * 1024


def native_helper_requested(args, cwd):
    workspace = (Path(__file__).resolve().parents[1] / "codex-rs").resolve()
    cargo_args = args[: args.index("--") if "--" in args else len(args)]
    if any(
        arg.split("=", 1)[0]
        in {"--help", "-h", "--version", "--archive-file", "--binaries-metadata"}
        for arg in cargo_args
    ):
        return False
    manifest = None
    targets = []
    excluded = []
    index = 0
    while index < len(cargo_args):
        arg = cargo_args[index]
        if arg in {"--manifest-path", "--target", "--exclude"}:
            index += 1
            if index == len(cargo_args) or cargo_args[index].startswith("-"):
                return False
            value = cargo_args[index]
        elif any(
            arg.startswith(option + "=")
            for option in ("--manifest-path", "--target", "--exclude")
        ):
            arg, value = arg.split("=", 1)
        else:
            index += 1
            continue
        if arg == "--manifest-path":
            manifest = (cwd / value).resolve()
        elif arg == "--target":
            targets.append(value)
        else:
            excluded.append(value)
        index += 1
    if manifest is not None:
        if not manifest.is_relative_to(workspace):
            return False
    elif not cwd.resolve().is_relative_to(workspace):
        return False
    if targets:
        # An explicit target JSON may describe Linux; Cargo decides its target.
        if all(
            "linux" not in target and not target.endswith(".json") for target in targets
        ):
            return False
    elif not sys.platform.startswith("linux"):
        return False
    packages = scoped_packages(args)
    if not packages and "codex-hepta-neuron" in excluded:
        return False
    # Exact unrelated packages cannot run Neuron's unit suite. Opaque package
    # IDs and globs conservatively build the helper; Cargo still selects tests.
    return not packages or any(
        package == "codex-hepta-neuron"
        or re.fullmatch(r"[A-Za-z0-9_-]+", package) is None
        for package in packages
    )


def native_helper_build_command(args, workspace):
    command = [
        "cargo",
        "build",
        "--manifest-path",
        str(workspace / "Cargo.toml"),
        "-p",
        JOINT_HELPER_PACKAGE,
        "--bin",
        JOINT_HELPER_BINARY,
        "--message-format=json-render-diagnostics",
    ]
    value_options = {
        "--jobs": "--jobs",
        "-j": "-j",
        "--target": "--target",
        "--target-dir": "--target-dir",
        "--cargo-profile": "--profile",
        "--config": "--config",
        "--color": "--color",
        "-Z": "-Z",
    }
    cargo_args = args[: args.index("--") if "--" in args else len(args)]
    profile_selected = False
    index = 0
    while index < len(cargo_args):
        arg = cargo_args[index]
        option, separator, value = arg.partition("=")
        if option in value_options:
            if not separator:
                index += 1
                if index == len(cargo_args):
                    raise ValueError(f"missing value for {arg}")
                value = cargo_args[index]
            command.extend([value_options[option], value])
            profile_selected |= option == "--cargo-profile"
        elif arg in {"--locked", "--offline", "--frozen", "--release"}:
            command.append(arg)
            profile_selected |= arg == "--release"
        elif arg.startswith("-j") and arg != "-j":
            command.extend(["-j", arg[2:]])
        elif arg.startswith("-Z") and arg != "-Z":
            command.append(arg)
        index += 1
    if not profile_selected:
        command.extend(["--profile", "test"])
    return command


def native_helper_executable(metadata, source):
    if len(metadata.encode("utf-8")) > MAX_HELPER_METADATA_BYTES:
        raise ValueError("helper compiler metadata exceeds its bounded size")
    artifacts = []
    finished = []
    for line in metadata.splitlines():
        if not line.strip():
            continue
        message = json.loads(line)
        if not isinstance(message, dict):
            raise ValueError("invalid helper compiler message")
        if message.get("reason") == "build-finished":
            finished.append(message.get("success") is True)
        if message.get("reason") != "compiler-artifact":
            continue
        target = message.get("target")
        if not isinstance(target, dict):
            raise ValueError("invalid helper artifact target")
        if target.get("name") != JOINT_HELPER_BINARY:
            continue
        source_path = target.get("src_path")
        profile = message.get("profile")
        if (
            target.get("kind") != ["bin"]
            or not isinstance(source_path, str)
            or not Path(source_path).is_absolute()
            or Path(source_path).resolve() != source.resolve()
            or not isinstance(profile, dict)
            or profile.get("test") is not False
        ):
            raise ValueError(
                "helper artifact does not identify the original binary source"
            )
        executable = message.get("executable")
        if not isinstance(executable, str):
            raise ValueError("helper compiler artifact has no executable")
        executable = Path(executable)
        if not executable.is_absolute() or not executable.is_file():
            raise ValueError(
                "helper compiler executable is not an existing absolute file"
            )
        artifacts.append(str(executable))
    if finished != [True] or len(artifacts) != 1:
        raise ValueError("expected one helper executable from a successful Cargo build")
    return artifacts[0]


def call_nextest(command, args):
    if not native_helper_requested(args, Path.cwd()):
        return subprocess.call(command)
    workspace = Path(__file__).resolve().parents[1] / "codex-rs"
    source = workspace / "hepta-infer-worker-host/src/bin/hepta-joint-propose.rs"
    try:
        build = native_helper_build_command(args, workspace)
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
            status = subprocess.call(build, stdout=output)
            if status:
                return status
            output.seek(0)
            metadata = output.read(MAX_HELPER_METADATA_BYTES + 1)
        executable = native_helper_executable(metadata, source)
    except (OSError, ValueError) as error:
        print(f"hepta-joint-propose build metadata: {error}", file=sys.stderr)
        return 1
    environment = os.environ.copy()
    for prefix in ("CARGO_BIN_EXE_", "NEXTEST_BIN_EXE_"):
        for binary in ("hepta-joint-propose", JOINT_HELPER_BINARY):
            for name in (binary, binary.replace("-", "_")):
                environment[prefix + name] = executable
    return subprocess.call(command, env=environment)


def run(args):
    command = ["cargo", "nextest", "run", "--no-fail-fast", *args]
    if not use_scoped_metadata(args, Path.cwd()):
        return call_nextest(command, args)
    metadata_command = ["cargo", "metadata", "--no-deps", "--format-version=1"]
    for index, arg in enumerate(args):
        if arg == "--":
            break
        if arg in {"--locked", "--offline", "--frozen"}:
            metadata_command.append(arg)
        elif arg == "--manifest-path" and index + 1 < len(args):
            metadata_command.extend([arg, args[index + 1]])
        elif arg.startswith("--manifest-path="):
            metadata_command.append(arg)
    with tempfile.TemporaryDirectory(prefix="hepta-nextest-") as directory:
        metadata_path = Path(directory) / "metadata.json"
        with metadata_path.open("wb") as output:
            status = subprocess.call(metadata_command, stdout=output)
        if status:
            return status
        metadata = json.loads(metadata_path.read_text())
        if not graph_free_configuration(
            args, Path.cwd(), Path(metadata["workspace_root"])
        ):
            return call_nextest(command, args)
        workspace_members = set(metadata["workspace_members"])
        names = {
            p["name"] for p in metadata["packages"] if p["id"] in workspace_members
        }
        # Cargo package IDs, globs and external dependencies retain Cargo's
        # ordinary selection semantics rather than approximating them here.
        if not all(package in names for package in scoped_packages(args)):
            return call_nextest(command, args)
        # Nextest derives its build manifest from the supplied metadata and
        # rejects combining --manifest-path with --cargo-metadata. Keep the
        # original arguments for fallback; remove only this resolved selector.
        build_args = []
        arguments = iter(args)
        for arg in arguments:
            if arg == "--":
                build_args.extend([arg, *arguments])
                break
            if arg == "--manifest-path":
                next(arguments)
            elif not arg.startswith("--manifest-path="):
                build_args.append(arg)
        command = ["cargo", "nextest", "run", "--no-fail-fast", *build_args]
        separator = command.index("--") if "--" in command else len(command)
        command[separator:separator] = ["--cargo-metadata", str(metadata_path)]
        return call_nextest(command, args)


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
