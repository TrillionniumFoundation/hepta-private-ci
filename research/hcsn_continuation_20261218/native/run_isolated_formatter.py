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


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    sys.dont_write_bytecode = True
    payload = json.load(sys.stdin)
    recipes = {"justfile", "scripts/format.py", "scripts/just-shell.py"}
    assert set(payload["recipes"]) == recipes
    for name in payload["sources"]:
        assert name.startswith("research/hcsn_continuation_20261218/")
        assert name.endswith(".py") and ".." not in Path(name).parts
    just = shutil.which("just")
    if just is None:
        raise RuntimeError("Configured worker has no just executable")
    record = {
        "schema": "hcsn.scoped.just-fmt.v1",
        "started_unix_ns": time.time_ns(),
        "recipe_ref": payload["recipe_ref"],
        "git_snapshot_is_full_checkout": False,
        "source_snapshot_scope": "Supplied continuation Python files",
        "source_worktree_mutated": False,
        "commands": [],
    }
    temporary = tempfile.mkdtemp(prefix="hcsn-r18-just-fmt-")
    root = Path(temporary) / "snapshot"
    root.mkdir()
    (root / "codex-rs").mkdir()

    def run(argv, cwd=root, require=True):
        result = subprocess.run(
            argv, cwd=cwd, capture_output=True, text=True, timeout=120,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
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
        record["input_files"] = identities
        record["input_bytes_unchanged"] = all(
            sha((root / name).read_bytes()) == item["sha256"]
            for name, item in identities.items()
        )
        record["required_just_fmt_executed"] = True
        record["format_command_succeeded"] = record["just_fmt"]["exit_code"] == 0
        record["research_python_selected"] = bool(groups)
        record["full_tree_format_check"] = False
        record["finished_unix_ns"] = time.time_ns()
    finally:
        shutil.rmtree(temporary)
        record["owned_temporary_root_removed"] = not Path(temporary).exists()
    print(json.dumps(record, ensure_ascii=False))
    return 0 if record["format_command_succeeded"] and record["input_bytes_unchanged"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
