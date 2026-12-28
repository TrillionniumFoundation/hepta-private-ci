"""Run the unchanged native-selfhost producer from declared Bazel inputs.

This launcher supplies private source copies and fixed action tools. It does
not replace the original Git, bootstrap, ELF, archive, or Cargo admission.
"""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import stat
import subprocess
import sys
import tempfile

SCHEMA = "codex.hia.bazel-native-action-inputs.v1"
ROLES = {"python", "git", "ld", "objcopy", "ar", "as"}
TRANSITION = "caller-supplied-transition-v1"
TOOL_SCHEMA = "codex.hia.bazel-caller-tool-identities.v1"


def relative_path(value):
    if not isinstance(value, str) or not value:
        raise ValueError("declared input path must be a nonempty string")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != value:
        raise ValueError("declared input path must be canonical and relative")
    if value == ".":
        raise ValueError("declared input must name a file")
    return path


def file_identity(path):
    raw = path.read_bytes()
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "mode": stat.S_IMODE(path.stat().st_mode),
    }


def validate_plan(plan):
    if not isinstance(plan, dict) or set(plan) != {
        "schema", "hia", "hepta", "tools", "output", "report", "native_subdirectory",
        "registration_mode", "tool_identity_manifest", "tool_inputs"
    } or plan["schema"] != SCHEMA or plan["native_subdirectory"] != "native":
        raise ValueError("unknown native action input schema")
    if plan["registration_mode"] != TRANSITION:
        raise ValueError("native action requires an explicit caller-supplied registration")
    relative_path(plan["tool_identity_manifest"])
    inputs = plan["tool_inputs"]
    if not isinstance(inputs, list) or not inputs or not all(isinstance(path, str) for path in inputs):
        raise ValueError("complete declared tool and runtime files are required")
    if len(inputs) != len(set(inputs)):
        raise ValueError("duplicate declared tool/runtime file")
    for path in inputs:
        relative_path(path)
    if plan["tool_identity_manifest"] in inputs:
        raise ValueError("tool identities cannot contain their own manifest")
    for group in ("hia", "hepta"):
        if not isinstance(plan[group], list) or not plan[group]:
            raise ValueError("native source input group must not be empty")
        seen = set()
        for row in plan[group]:
            if not isinstance(row, dict) or set(row) != {"source", "relative"}:
                raise ValueError("invalid declared source row")
            relative_path(row["source"])
            relative_path(row["relative"])
            if row["relative"] in seen:
                raise ValueError("duplicate declared source destination")
            seen.add(row["relative"])
        required = {"build.py", "toolchain.json"} if group == "hia" else {".git/HEAD", ".git/index"}
        if not required <= seen:
            raise ValueError("declared source group is missing its real driver/lock or Git metadata")
    if not isinstance(plan["tools"], dict) or set(plan["tools"]) != ROLES:
        raise ValueError("complete declared native tool inventory is required")
    for role, path in plan["tools"].items():
        relative = relative_path(path)
        if role != "python" and relative.name != role:
            raise ValueError("native tool basename differs from the original command")
    if not set(plan["tools"].values()) <= set(inputs):
        raise ValueError("an executable is missing from declared tool inputs")
    relative_path(plan["output"])
    relative_path(plan["report"])
    if plan["output"] == plan["report"]:
        raise ValueError("native directory and action report must be distinct outputs")


def validate_tool_identities(exec_root, plan):
    manifest_path = exec_root / plan["tool_identity_manifest"]
    manifest = json.loads(manifest_path.read_bytes())
    if not isinstance(manifest, dict) or set(manifest) != {"schema", "registration_mode", "roles", "files"}:
        raise ValueError("unknown caller tool identity schema")
    if manifest["schema"] != TOOL_SCHEMA or manifest["registration_mode"] != TRANSITION:
        raise ValueError("tool identities do not describe this transitional registration")
    if manifest["roles"] != plan["tools"]:
        raise ValueError("tool identity roles differ from the declared executables")
    files = manifest["files"]
    if not isinstance(files, dict) or set(files) != set(plan["tool_inputs"]):
        raise ValueError("tool identities must cover exactly all declared runtime files")
    captured = {plan["tool_identity_manifest"]: file_identity(manifest_path)}
    for path in plan["tool_inputs"]:
        expected = files[path]
        if not isinstance(expected, dict) or set(expected) != {"bytes", "sha256", "mode"}:
            raise ValueError("invalid declared tool file identity")
        digest = expected["sha256"]
        if (type(expected["bytes"]) is not int or expected["bytes"] < 0
                or type(expected["mode"]) is not int or not 0 <= expected["mode"] <= 0o7777
                or not isinstance(digest, str) or len(digest) != 64
                or any(char not in "0123456789abcdef" for char in digest)):
            raise ValueError("invalid tool identity size, digest or mode")
        source = exec_root / path
        if not source.is_file() or file_identity(source) != expected:
            raise ValueError("declared tool or runtime file differs from its fixed identity")
        captured[path] = expected
    return captured


def declared_command_directory(work, tools):
    directory = work / "declared-tools"
    directory.mkdir()
    for role in sorted(ROLES - {"python"}):
        (directory / role).symlink_to(tools[role])
    return directory


def copy_sources(exec_root, rows, destination):
    destination.mkdir(parents=True, exist_ok=False)
    captured = {}
    for row in rows:
        source = exec_root / row["source"]
        if not source.is_file():
            raise ValueError("declared source is not a file")
        target = destination / row["relative"]
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = source.read_bytes()
        mode = stat.S_IMODE(source.stat().st_mode)
        with target.open("xb") as stream:
            stream.write(raw)
        target.chmod(mode)
        captured[row["source"]] = file_identity(source)
        if file_identity(target) != captured[row["source"]]:
            raise ValueError("private source copy differs from declared input")
    return captured


def verify_inputs(exec_root, captured):
    for path, expected in captured.items():
        if file_identity(exec_root / path) != expected:
            raise ValueError("declared action input changed during production")


def main():
    if len(sys.argv) != 2:
        raise ValueError("one declared action plan is required")
    exec_root = Path.cwd()
    plan_bytes = Path(sys.argv[1]).read_bytes()
    plan = json.loads(plan_bytes)
    validate_plan(plan)
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        raise ValueError("native action execution requires Linux x86-64")
    output, report = exec_root / plan["output"], exec_root / plan["report"]
    if report.exists() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise ValueError("native action report must be absent and its declared directory empty")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir(exist_ok=True)
    report.parent.mkdir(parents=True, exist_ok=True)
    native_output = output / plan["native_subdirectory"]
    tools = {role: exec_root / path for role, path in plan["tools"].items()}
    for path in tools.values():
        if not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError("declared native tool is not executable")
    if Path(sys.executable).resolve() != tools["python"].resolve():
        raise ValueError("launcher interpreter differs from the declared Python tool")
    captured = validate_tool_identities(exec_root, plan)
    record = {
        "schema": "codex.hia.bazel-native-action.v1",
        "status": "failed",
        "registration_mode": TRANSITION,
        "hermetic_tool_acquisition": False,
        "host_exit": False,
        "tool_identity_manifest": {"path": plan["tool_identity_manifest"],
                                   **captured[plan["tool_identity_manifest"]]},
        "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
        "tools": {role: {"path": path, **captured[path]} for role, path in plan["tools"].items()},
        "command_started": False,
        "all_sources_copied": False,
        "independent_behavioral_qualification": False,
    }
    failure = None
    try:
        with tempfile.TemporaryDirectory(prefix=".hia-source-", dir=output.parent) as temporary:
            work = Path(temporary)
            tool_bin = declared_command_directory(work, tools)
            hia = work / "source" / "hia"
            hepta = work / "hepta"
            captured.update(copy_sources(exec_root, plan["hia"], hia))
            captured.update(copy_sources(exec_root, plan["hepta"], hepta))
            record["all_sources_copied"] = True
            temporary_files = work / "tmp"
            temporary_files.mkdir()
            # This is an explicit new action environment, not an ambient
            # environment snapshot or a change to any existing test runner.
            environment = {
                "PATH": str(tool_bin),
                "GIT_EXEC_PATH": str(tool_bin),
                "TMPDIR": str(temporary_files),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "PYTHONNOUSERSITE": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            record["command_resolution"] = {
                "PATH": str(tool_bin), "GIT_EXEC_PATH": str(tool_bin),
                "aliases": {role: str(tools[role]) for role in sorted(ROLES - {"python"})},
                "ambient_PATH_read": False,
            }
            command = [str(tools["python"]), str(hia / "build.py"),
                       "--hepta-root", str(hepta), "--output", str(native_output)]
            record["command_started"] = True
            # The original driver owns every bootstrap/native subprocess and
            # its existing limits. No seed-only mode, retry, or substitute is used.
            subprocess.run(command, cwd=work, env=environment, check=True)
            build_report = json.loads((native_output / "build.json").read_bytes())
            if build_report.get("status") != "built" or build_report.get("build_mode") != "native-selfhost":
                raise ValueError("original producer did not finish a native-selfhost build")
            record.update(status="built",
                          build_report=file_identity(native_output / "build.json"))
    except BaseException as error:
        record["error"] = f"{type(error).__name__}: {error}"
        failure = error
    finally:
        try:
            verify_inputs(exec_root, captured)
            record["captured_inputs_unchanged"] = True
        except BaseException as error:
            record["status"] = "failed"
            record["postcheck_error"] = f"{type(error).__name__}: {error}"
            if failure is None:
                failure = error
        record["captured_inputs"] = captured
        with report.open("x") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if failure is not None:
        raise failure


if __name__ == "__main__":
    main()
