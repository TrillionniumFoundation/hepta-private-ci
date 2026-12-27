"""Run the exact repository formatter in a temporary, scoped Git snapshot.

The stdin payload supplies pinned formatter bytes and a final Python-source
snapshot. Existing operator checkouts are never modified.
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    sys.dont_write_bytecode = True
    record = {
        "schema": "hcsn.scoped.just-fmt.v2",
        "started_unix_ns": time.time_ns(),
        "phase": "read_payload",
        "format_command_succeeded": False,
        "required_just_fmt_executed": False,
        "input_bytes_unchanged": None,
        "source_worktree_mutated": False,
        "commands": [],
        "failure": None,
        "cleanup_failure": None,
        "owned_temporary_root_created": False,
        "owned_temporary_root_removed": True,
    }
    temporary = None
    try:
        payload = json.load(sys.stdin)
        return execute(payload, record)
    except Exception as error:
        record["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
        return 1
    finally:
        record["finished_unix_ns"] = time.time_ns()
        temporary = record.pop("_temporary_root", None)
        rendered = json.dumps(record, ensure_ascii=False)
        if temporary is not None:
            rendered = rendered.replace(temporary, "<owned-temporary-root>")
        print(rendered)


def execute(payload, record):
    recipes = {"justfile", "scripts/format.py", "scripts/just-shell.py"}
    record["phase"] = "validate_payload"
    assert set(payload["recipes"]) == recipes
    for name in payload["sources"]:
        assert name.startswith("research/hcsn_continuation_20261218/")
        assert name.endswith(".py") and ".." not in Path(name).parts
    just = shutil.which("just")
    if just is None:
        raise RuntimeError("Configured worker has no just executable")
    record.update({
        "recipe_ref": payload["recipe_ref"],
        "git_snapshot_is_full_checkout": False,
        "source_snapshot_scope": "Supplied continuation Python files",
    })
    record["phase"] = "create_temporary_snapshot"
    temporary = tempfile.mkdtemp(prefix="hcsn-r18-just-fmt-")
    record["_temporary_root"] = temporary
    record["owned_temporary_root_created"] = True
    record["owned_temporary_root_removed"] = False

    def run(argv, cwd=None, require=True):
        if cwd is None:
            cwd = root
        record["phase"] = "subprocess"
        try:
            result = subprocess.run(
                argv, cwd=cwd, capture_output=True, text=True, timeout=120,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            stdout, stderr = getattr(error, "stdout", None), getattr(error, "stderr", None)
            record["commands"].append({
                "argv": argv, "completed": False,
                "cwd": "snapshot/codex-rs" if cwd == root / "codex-rs" else "snapshot",
                "exception": type(error).__name__,
                "stdout": stdout.decode(errors="replace") if isinstance(stdout, bytes) else stdout,
                "stderr": stderr.decode(errors="replace") if isinstance(stderr, bytes) else stderr,
            })
            raise
        row = {
            "argv": argv,
            "cwd": "snapshot/codex-rs" if cwd == root / "codex-rs" else "snapshot",
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
        record["commands"].append(row)
        if require and result.returncode:
            raise RuntimeError(f"Formatter command failed: {argv[0]}")
        return row

    try:
        root = Path(temporary) / "snapshot"
        root.mkdir()
        (root / "codex-rs").mkdir()
        record["phase"] = "verify_and_write_recipes"
        recipe_hashes = {}
        for name, item in payload["recipes"].items():
            data = item["content"].encode()
            assert sha(data) == item["sha256"]
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            recipe_hashes[name] = {
                "sha256": sha(data),
                "git_blob_sha1": item["git_blob_sha1"],
                "bytes": len(data),
            }
        record["recipe_identities"] = recipe_hashes
        run(["git", "init", "--quiet"])
        run(["git", "add", "--", *sorted(recipes)])
        run([
            "git", "-c", "user.name=HCSN formatter snapshot",
            "-c", "user.email=hcsn-formatter@invalid.example",
            "commit", "--quiet", "-m", "Pin exact formatter inputs",
        ])
        record["snapshot_base"] = run(["git", "rev-parse", "HEAD"])["stdout"].strip()
        identities = {}
        record["phase"] = "verify_and_write_sources"
        for name, item in payload["sources"].items():
            data = item["content"].encode()
            assert sha(data) == item["sha256"]
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            identities[name] = {"sha256": sha(data), "bytes": len(data)}
        run(["git", "add", "--", *sorted(payload["sources"])])
        changed = run(["git", "diff", "--name-only", "HEAD", "--"])["stdout"].splitlines()
        assert changed == sorted(payload["sources"])
        spec = importlib.util.spec_from_file_location(
            "hcsn_repository_formatter", root / "scripts/format.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        groups = module.scoped_formatter_groups(changed, check=False)
        record["selected_formatter_groups"] = [group.name for group in groups]
        record["selected_formatter_commands"] = [
            list(command.args) for group in groups for command in group.commands
        ]
        record["just_version"] = run(
            [just, "--version"], cwd=root / "codex-rs"
        )["stdout"].strip()
        record["just_fmt"] = run([just, "fmt"], cwd=root / "codex-rs", require=False)
        record["required_just_fmt_executed"] = True
        record["phase"] = "verify_post_format_bytes"
        record["input_files"] = identities
        record["input_bytes_unchanged"] = all(
            sha((root / name).read_bytes()) == item["sha256"]
            for name, item in identities.items()
        )
        record["format_command_succeeded"] = record["just_fmt"]["exit_code"] == 0
        record["research_python_selected"] = bool(groups)
        record["full_tree_format_check"] = False
        record["phase"] = "complete"
    finally:
        try:
            shutil.rmtree(temporary)
        except OSError as error:
            record["cleanup_failure"] = {"type": type(error).__name__, "message": str(error)}
        record["owned_temporary_root_removed"] = not Path(temporary).exists()
    return 0 if (record["format_command_succeeded"] and record["input_bytes_unchanged"]
                 and record["owned_temporary_root_removed"] and record["cleanup_failure"] is None) else 1


if __name__ == "__main__":
    raise SystemExit(main())
