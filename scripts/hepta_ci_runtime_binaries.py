"""Build cross-package test executables without selecting their owners' tests."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

# These edges are runtime calls, not Cargo dependencies. Keep them explicit:
# core/tests/{common,suite}, app-server/tests/suite/v2, rmcp-client's remote
# transport support, tui/tests/suite, Agentd process fixtures, infer-worker-host,
# and arg0 preflight.
REQUIREMENTS = {
    "codex-arg0": ("test_arg0_preflight",),
    "codex-core": (
        "codex",
        "codex-code-mode-host",
        "test_stdio_server",
        "test_streamable_http_server",
    ),
    "codex-app-server": ("codex", "codex-code-mode-host", "test_stdio_server"),
    "codex-rmcp-client": ("codex",),
    "codex-tui": ("codex",),
    "codex-hepta-agentd": (
        "codex",
        "codex-hepta-agentd",
        "hepta-authority-host",
        "hepta-dev-memory-owner",
        "hepta-infer-worker",
        "hepta-joint-propose",
    ),
    "codex-hepta-infer-worker-host": ("codex",),
}
OWNERS = {
    "test_arg0_preflight": ("codex-arg0", "arg0"),
    "codex": ("codex-cli", "cli"),
    "codex-code-mode-host": ("codex-code-mode-host", "code-mode-host"),
    "codex-hepta-agentd": ("codex-hepta-agentd", "hepta-agentd"),
    "hepta-authority-host": ("codex-hepta-agentd", "hepta-agentd"),
    "hepta-dev-memory-owner": ("codex-hepta-agentd", "hepta-agentd"),
    "hepta-infer-worker": ("codex-hepta-infer-worker-host", "hepta-infer-worker-host"),
    "hepta-joint-propose": ("codex-hepta-infer-worker-host", "hepta-infer-worker-host"),
    "test_stdio_server": ("codex-rmcp-client", "rmcp-client"),
    "test_streamable_http_server": ("codex-rmcp-client", "rmcp-client"),
}


def binary_plan(packages):
    grouped = {}
    for binary in sorted(
        {name for package in packages for name in REQUIREMENTS.get(package, ())}
    ):
        package, folder = OWNERS[binary]
        entry = grouped.setdefault(
            package,
            {"package": package, "manifest": f"{folder}/Cargo.toml", "binaries": []},
        )
        entry["binaries"].append(binary)
    return [grouped[name] for name in sorted(grouped)]


def build_commands(plan):
    return [
        [
            "cargo",
            "build",
            "--locked",
            "-p",
            entry["package"],
            *[arg for name in entry["binaries"] for arg in ("--bin", name)],
            "--message-format=json-render-diagnostics",
        ]
        for entry in plan
    ]


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_binaries(workspace, plan, record_output=None):
    metadata = subprocess.run(
        ["cargo", "metadata", "--no-deps", "--format-version=1", "--locked"],
        cwd=workspace,
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )
    if metadata.returncode:
        raise SystemExit(
            metadata.returncode
            if metadata.returncode >= 0
            else 128 - metadata.returncode
        )
    metadata = json.loads(metadata.stdout)
    target_directory = Path(metadata["target_directory"])
    if not target_directory.is_absolute():
        raise ValueError("Cargo metadata has no absolute target directory")
    target_directory = target_directory.resolve()
    packages = {package["name"]: package for package in metadata["packages"]}
    artifacts = []
    for index, (entry, command) in enumerate(
        zip(plan, build_commands(plan), strict=True)
    ):
        package = packages[entry["package"]]
        if (
            Path(package["manifest_path"]).resolve()
            != (workspace / entry["manifest"]).resolve()
        ):
            raise ValueError(
                f"runtime binary owner is outside the expected workspace manifest: {entry['package']}"
            )
        targets = {
            target["name"]: target
            for target in package["targets"]
            if "bin" in target["kind"] and target["name"] in entry["binaries"]
        }
        if set(targets) != set(entry["binaries"]):
            raise ValueError(
                f"runtime binary target is absent from Cargo metadata: {entry['package']}"
            )
        if record_output:
            output = record_output.resolve()
            output = output.with_name(output.name + f".runtime-build-{index}")
            command = [
                sys.executable,
                str(Path(__file__).with_name("hepta_ci_exec.py")),
                "--output",
                str(output),
                "--",
                *command,
            ]
        result = subprocess.run(
            command, cwd=workspace, stdout=subprocess.PIPE, text=True, check=False
        )
        print(result.stdout, end="", flush=True)
        if result.returncode:
            raise SystemExit(
                result.returncode if result.returncode >= 0 else 128 - result.returncode
            )
        found = {}
        for line in result.stdout.splitlines():
            try:
                artifact = json.loads(line)
            except ValueError:
                continue
            if (
                not isinstance(artifact, dict)
                or artifact.get("reason") != "compiler-artifact"
            ):
                continue
            target = artifact.get("target", {})
            name = target.get("name")
            if artifact.get("package_id") != package["id"] or name not in targets:
                continue
            if (
                target.get("kind") != targets[name]["kind"]
                or target.get("src_path") != targets[name]["src_path"]
                or artifact.get("profile", {}).get("test") is not False
            ):
                raise ValueError(
                    f"runtime compiler artifact has the wrong target: {name}"
                )
            executable = artifact.get("executable")
            if not isinstance(executable, str) or not Path(executable).is_absolute():
                raise ValueError(
                    f"runtime compiler artifact has no absolute executable: {name}"
                )
            path = Path(executable).resolve(strict=True)
            if not path.is_file() or not path.is_relative_to(target_directory):
                raise ValueError(
                    f"runtime executable is outside Cargo's target directory: {name}"
                )
            binding = {
                "package": entry["package"],
                "package_id": package["id"],
                "target": name,
                "source_path": target["src_path"],
                "path": str(path),
                "target_directory": str(target_directory),
                "sha256": file_digest(path),
            }
            if name in found and found[name] != binding:
                raise ValueError(f"runtime compiler artifacts are ambiguous: {name}")
            found[name] = binding
        if set(found) != set(entry["binaries"]):
            raise ValueError(
                f"build did not emit every required runtime executable: {entry['package']}"
            )
        artifacts.extend(found[name] for name in sorted(found))
    return artifacts


def test_environment(artifacts, packages, inherited):
    environment = dict(inherited)
    for artifact in artifacts:
        path = Path(artifact["path"])
        if path.resolve(strict=True) != path or not path.is_relative_to(
            Path(artifact["target_directory"])
        ):
            raise ValueError(
                f"runtime executable location changed after building: {artifact['target']}"
            )
        if file_digest(path) != artifact["sha256"]:
            raise ValueError(
                f"runtime executable changed after building: {artifact['target']}"
            )
        name = artifact["target"]
        for key in {name, name.replace("-", "_")}:
            environment[f"CARGO_BIN_EXE_{key}"] = str(path)
        if name == "codex" and (
            "codex-hepta-agentd" in packages
            or "codex-hepta-infer-worker-host" in packages
        ):
            environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = str(path)
    return environment
