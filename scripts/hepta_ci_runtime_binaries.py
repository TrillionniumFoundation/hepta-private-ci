"""Build cross-package test executables without selecting their owners' tests."""

import hashlib
import json
import shutil
import stat
import subprocess
import sys
from pathlib import Path

# These edges are runtime calls, not Cargo dependencies. Keep them explicit:
# core/tests/{common,suite}, app-server/tests/suite/v2, rmcp-client's remote
# transport support, tui/tests/suite, and the native Agentd/infer-worker tests.
# Arg0 unit tests also need their normal-main executable, not a libtest harness.
REQUIREMENTS = {
    "codex-core": (
        "codex",
        "codex-code-mode-host",
        "test_stdio_server",
        "test_streamable_http_server",
    ),
    "codex-app-server": ("codex", "codex-code-mode-host", "test_stdio_server"),
    "codex-arg0": ("test_arg0_preflight",),
    "codex-rmcp-client": ("codex",),
    "codex-tui": ("codex",),
    "codex-hepta-infer-worker-host": ("codex",),
    # The Agentd library also launches its own normal consent binary.
    # A library-only nextest invocation does not build that target.
    "codex-hepta-agentd": (
        "codex",
        "hepta-infer-worker",
        "hepta-joint-propose",
        "hepta-paired-consent",
    ),
    "codex-hepta-neuron": ("hepta-joint-propose",),
}
OWNERS = {
    "codex": ("codex-cli", "cli"),
    "codex-code-mode-host": ("codex-code-mode-host", "code-mode-host"),
    "test_arg0_preflight": ("codex-arg0", "arg0"),
    "hepta-infer-worker": ("codex-hepta-infer-worker-host", "hepta-infer-worker-host"),
    "hepta-joint-propose": ("codex-hepta-infer-worker-host", "hepta-infer-worker-host"),
    "hepta-paired-consent": ("codex-hepta-agentd", "hepta-agentd"),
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


def build_commands(plan, *, target=None, profile=None):
    options = []
    if target is not None:
        options.extend(["--target", target])
    if profile is not None:
        options.extend(["--profile", profile])
    return [
        [
            "cargo",
            "build",
            "--locked",
            *options,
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


def build_binaries(workspace, plan, record_output=None, *, target=None, profile=None):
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
        zip(plan, build_commands(plan, target=target, profile=profile), strict=True)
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
        if name == "codex" and any(
            package in packages
            for package in ("codex-hepta-infer-worker-host", "codex-hepta-agentd")
        ):
            environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = str(path)
    return environment


JOINT_HELPER_NAME = "hepta-joint-propose"
JOINT_HELPER_SOURCES = (
    "codex-rs/hepta-infer-worker-host/src/bin/hepta-joint-propose.rs",
    "codex-rs/hepta-neuron/src/cell_joint_generation_tests.rs",
    "codex-rs/hepta-neuron/tests/support/joint_synthetic.rs",
)


def _joint_source_binding(workspace, target, profile):
    root = workspace.resolve().parent
    subprocess.run(
        ["git", "diff", "--no-ext-diff", "--quiet", "HEAD", "--"],
        cwd=root,
        check=True,
    )
    return {
        "schema": "hepta.joint-helper-ci.v1",
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip(),
        "target_triple": target,
        "cargo_profile": profile,
        "source_files": {
            path: file_digest(root / path) for path in JOINT_HELPER_SOURCES
        },
    }


def stage_joint_helper(workspace, helper_dir, *, target, profile):
    """Carry the real normal-main helper alongside the nextest archive."""
    workspace = workspace.resolve()
    source = _joint_source_binding(workspace, target, profile)
    (artifact,) = build_binaries(
        workspace,
        binary_plan(["codex-hepta-neuron"]),
        target=target,
        profile=profile,
    )
    executable = Path(artifact["path"])
    if executable.name != JOINT_HELPER_NAME:
        raise ValueError("Joint compiler artifact has the wrong executable name")
    helper_dir = helper_dir.resolve()
    helper_dir.mkdir(parents=True, exist_ok=True)
    staged = helper_dir / JOINT_HELPER_NAME
    if staged.is_symlink():
        raise ValueError("Joint staging destination is a symlink")
    shutil.copy2(executable, staged)
    if file_digest(staged) != artifact["sha256"]:
        raise ValueError("Joint executable changed while staging")
    if _joint_source_binding(workspace, target, profile) != source:
        raise ValueError("Joint source changed while building")
    binding = {
        **source,
        "binary_file": JOINT_HELPER_NAME,
        "binary_sha256": artifact["sha256"],
        "compiler_artifact": artifact,
    }
    (helper_dir / "joint-binding.json").write_text(
        json.dumps(binding, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return binding


def joint_helper_environment(workspace, helper_dir, *, target, profile):
    """Validate a downloaded helper and bind all metadata spellings it consumes."""
    source = _joint_source_binding(workspace, target, profile)
    helper_dir = helper_dir.resolve()
    binding = json.loads((helper_dir / "joint-binding.json").read_text("utf-8"))
    for key, expected in source.items():
        if binding.get(key) != expected:
            raise ValueError(f"Joint helper binding does not match {key}")
    if binding.get("binary_file") != JOINT_HELPER_NAME:
        raise ValueError("Joint helper binding has the wrong binary file")
    artifact = binding.get("compiler_artifact", {})
    if (
        artifact.get("package") != "codex-hepta-infer-worker-host"
        or artifact.get("target") != JOINT_HELPER_NAME
        or artifact.get("sha256") != binding.get("binary_sha256")
    ):
        raise ValueError("Joint helper binding has the wrong compiler artifact")
    executable = helper_dir / JOINT_HELPER_NAME
    if executable.is_symlink() or not executable.is_file():
        raise ValueError("Joint helper must be a regular staged executable")
    if file_digest(executable) != binding.get("binary_sha256"):
        raise ValueError("Joint executable changed after staging")
    path = str(executable.resolve(strict=True))
    if "\n" in path or "\r" in path:
        raise ValueError("Joint executable path cannot be an environment record")
    # Artifact downloads may discard mode bits; restore execution only after
    # the complete staged bytes and their source binding have been checked.
    executable.chmod(executable.stat().st_mode | stat.S_IXUSR)
    return {
        f"{prefix}_BIN_EXE_{name}": path
        for prefix in ("CARGO", "NEXTEST")
        for name in (JOINT_HELPER_NAME, JOINT_HELPER_NAME.replace("-", "_"))
    }
