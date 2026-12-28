"""Freeze source/build inputs and a complete review patch; execute no test/model."""
import argparse
import difflib
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[3]
BASE = "a73fdef1fe48b88b9affe115d74988acc121c34a"
DIRECTORY = "research/cell_federation/direct_pair_utility"
CHANGES = (
    "codex-rs/Cargo.lock",
    "codex-rs/hepta-intelligence-eval/Cargo.toml",
    "codex-rs/hepta-intelligence-eval/src/lib.rs",
    *(f"codex-rs/hepta-intelligence-eval/src/direct_pair_{name}.rs"
      for name in ("types", "codec", "verify", "memory_host")),
    "codex-rs/hepta-intelligence-eval/examples/test_direct_pair_bridge_v1.rs",
    *(f"codex-rs/hepta-intelligence-eval/examples/direct_pair_support/{name}.rs"
      for name in ("wire", "fixture", "factory", "execution", "report")),
    *(f"tools/cell_learning/direct_pair_{name}.py"
      for name in ("codec", "collect", "host", "prefix", "process", "state")),
    *(f"{DIRECTORY}/{name}" for name in (
        "arm_fixture_v1.py", "control_support_v1.py", "control_base_v1.py",
        "control_acceptance_v1.py", "control_durability_v1.py", "run_controls_v1.py",
        "freeze_sources_v1.py", "README.md", "VALIDATION_PROTOCOL_V1.md", "VALIDATION_PROTOCOL_V2.md",
        "SOURCE_REVIEW_ADDENDUM_V3.md", "CLEANUP_REPAIR_PROTOCOL_V4.md",
        "CLEANUP_SCOPE_ADDENDUM_V5.md",
        "RECOVERY_COST_PROTOCOL_V6.md", "run_recovery_cost_control_v6.py",
        "control_cleanup_v4.py", "run_cleanup_controls_v4.py",
        "CONTRACT_PROPOSAL_V1.md", "CONTROLS_PROPOSAL_V1.md", "IMPLEMENTATION_ADDENDUM_V1.md")),
    # This generated metadata may change only after its actual registered gate.
    "MODULE.bazel.lock",
)
EXTRA = (
    "AGENTS.md", "justfile", "MODULE.bazel", "MODULE.bazel.lock", ".bazelversion",
    ".bazelrc", "defs.bzl", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
    "codex-rs/rustfmt.toml", "codex-rs/rust-toolchain.toml",
    "tools/argument-comment-lint/Cargo.toml", "tools/argument-comment-lint/Cargo.lock",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as target:
        target.write(raw)
        target.flush()
        os.fsync(target.fileno())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def selected_roots():
    workspace_root = ROOT / "codex-rs"
    workspace = tomllib.loads((workspace_root / "Cargo.toml").read_text())
    shared = workspace["workspace"]["dependencies"]
    queue = [(workspace_root / "hepta-intelligence-eval", True)]
    included = set()
    while queue:
        directory, is_root = queue.pop()
        relative = directory.relative_to(ROOT).as_posix()
        if relative in included:
            continue
        included.add(relative)
        document = tomllib.loads((directory / "Cargo.toml").read_text())
        tables = [document]
        tables.extend(document.get("target", {}).values())
        for table in tables:
            for kind in ("dependencies", "build-dependencies", *(("dev-dependencies",) if is_root else ())):
                for alias, declaration in table.get(kind, {}).items():
                    if not isinstance(declaration, dict):
                        continue
                    base = directory
                    if declaration.get("workspace"):
                        declaration = shared[alias]
                        base = workspace_root
                    if isinstance(declaration, dict) and "path" in declaration:
                        dependency = (base / declaration["path"]).resolve()
                        dependency.relative_to(workspace_root)
                        queue.append((dependency, False))
    # Freeze all local patch bytes without executing or assessing their code.
    for table in workspace.get("patch", {}).values():
        for value in table.values():
            if isinstance(value, dict) and "path" in value:
                included.add((workspace_root / value["path"]).resolve().relative_to(ROOT).as_posix())
    included.update((DIRECTORY, "tools/cell_learning", "scripts", ".cargo",
                     "codex-rs/.cargo", "codex-rs/.config", "patches", "bazel",
                     "third_party/v8", "tools/argument-comment-lint"))
    return sorted(included)


def ignored(path):
    return any(part in ("target", "__pycache__", ".git", ".venv")
               or part.startswith(".hepta-lock-") for part in path.parts)


def source_names(roots):
    selected = set(EXTRA)
    for relative in roots:
        directory = ROOT / relative
        if not directory.is_dir():
            raise ValueError("original build/source directory unavailable: " + relative)
        for path in directory.rglob("*"):
            rel = path.relative_to(ROOT)
            if ignored(rel):
                continue
            if path.is_symlink() or path.is_file():
                selected.add(rel.as_posix())
    # Cargo resolves each original member manifest even in a scoped build.
    selected.update(path.relative_to(ROOT).as_posix()
                    for path in (ROOT / "codex-rs").rglob("Cargo.toml")
                    if not ignored(path.relative_to(ROOT)))
    return sorted(selected)


def base_objects():
    rows = {}
    for item in git("ls-tree", "-r", "-z", BASE).split(b"\0"):
        if not item:
            continue
        metadata, name = item.split(b"\t", 1)
        mode, kind, object_id = metadata.decode().split()
        if kind == "blob":
            rows[name.decode()] = (mode, object_id)
    return rows


def blob_id(raw):
    return sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def read_row(relative, original):
    path = ROOT / relative
    if path.is_symlink():
        target = os.readlink(path)
        raw = os.fsencode(target)
        value = {"path": relative, "kind": "symlink", "target": target}
    else:
        before = path.stat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("regular original single-link source required: " + relative)
        raw = path.read_bytes()
        after = path.stat()
        identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
        if identity(before) != identity(after):
            raise ValueError("source changed while read: " + relative)
        value = {"path": relative, "kind": "file", "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    base = original.get(relative)
    value.update({"base_git_mode": None if base is None else base[0],
                  "base_git_blob": None if base is None else base[1],
                  "actual_git_blob": blob_id(raw)})
    value["unchanged_original_blob"] = base is not None and base[1] == value["actual_git_blob"]
    if not value["unchanged_original_blob"] and relative not in CHANGES:
        raise ValueError("unreviewed source change outside declared scope: " + relative)
    return value, raw


def chunks(path, raw):
    rows, offset = [], 0
    while offset < len(raw):
        end = min(offset + 32768, len(raw))
        if end < len(raw):
            end = raw.rfind(b"\n", offset, end) + 1
            if end <= offset:
                raise ValueError("a review line exceeds the bounded UTF-8 chunk size")
        part = raw[offset:end]
        part.decode("utf-8")
        target = path.with_name(path.name + f".part-{len(rows) + 1:03d}")
        write(target, part)
        rows.append({"path": str(target), "offset": offset, "bytes": len(part), "sha256": sha256(part).hexdigest()})
        offset = end
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if git("rev-parse", "HEAD").decode().strip() != BASE or git("diff", "--cached", "--name-only").strip():
        raise ValueError("frozen original HEAD and unstaged source overlay required")
    output = args.output.absolute()
    if output.exists():
        raise ValueError("exclusive new source freeze directory required")
    output.mkdir(mode=0o700)
    status = git("status", "--porcelain=v1", "--untracked-files=all", "-z")
    write(output / "git-status.original.bin", status)
    ignored_tool_files = []
    for entry in status.split(b"\0"):
        if not entry:
            continue
        name = entry[3:].decode()
        if ignored(Path(name)):
            ignored_tool_files.append(name)
        elif name not in CHANGES:
            raise ValueError("undeclared worktree mutation: " + name)
    roots = selected_roots()
    names = source_names(roots)
    original, rows, changed, patch = base_objects(), [], [], bytearray()
    for name in names:
        row, raw = read_row(name, original)
        rows.append(row)
        if row["unchanged_original_blob"]:
            continue
        if row["kind"] != "file":
            raise ValueError("new symlink sources are outside this change")
        changed.append(row)
        write(output / "source-bytes" / name, raw)
        before = b"" if name not in original else git("cat-file", "blob", original[name][1])
        if name in original:
            write(output / "base-source-bytes" / name, before)
        delta = "".join(difflib.unified_diff(
            before.decode().splitlines(keepends=True), raw.decode().splitlines(keepends=True),
            fromfile="/dev/null" if not before else "a/" + name, tofile="b/" + name))
        patch.extend(delta.encode())
    for name in CHANGES:
        if name != "MODULE.bazel.lock" and name not in {row["path"] for row in changed}:
            raise ValueError("declared source file not captured as a change: " + name)
    ancestors = set()
    for row in changed:
        for parent in (ROOT / row["path"]).parents:
            if parent == ROOT:
                break
            candidate = parent / "AGENTS.md"
            if candidate.is_file():
                ancestors.add(candidate.relative_to(ROOT).as_posix())
    if ancestors:
        raise ValueError("additional scoped AGENTS must be reviewed before freeze: " + repr(sorted(ancestors)))
    inventory = {
        "schema": "hepta-direct-pair-source-freeze-v1", "repo": str(ROOT), "base_head": BASE,
        "base_tree": git("rev-parse", "HEAD^{tree}").decode().strip(), "tested_source_commit": None,
        "source_roots": roots, "source_files": rows, "changed_files": changed,
        "ignored_tool_lock_files": ignored_tool_files,
        "source_closure": "all local normal/build path dependencies including root dev dependencies; local patches; original workspace manifests; gate scripts/config",
        "external_packages": "original Cargo.lock versions/sources/checksums; no claim of a hermetic binary",
        "controls_executed": False, "production_reward_authorized": False,
    }
    raw = (json.dumps(inventory, indent=2, sort_keys=True) + "\n").encode()
    write(output / "SOURCE_INVENTORY.json", raw)
    write(output / "SOURCE_REVIEW.patch", bytes(patch))
    piece_rows = chunks(output / "SOURCE_REVIEW.patch", bytes(patch))
    inventory_pieces = chunks(output / "SOURCE_INVENTORY.json", raw)
    result = {
        "inventory_path": str(output / "SOURCE_INVENTORY.json"), "inventory_sha256": sha256(raw).hexdigest(),
        "source_files": len(rows), "source_roots": len(roots), "changed_paths": len(changed),
        "patch_path": str(output / "SOURCE_REVIEW.patch"), "patch_bytes": len(patch),
        "patch_sha256": sha256(patch).hexdigest(), "patch_parts": piece_rows,
        "inventory_parts": inventory_pieces, "base_head": BASE,
        "controls_executed": False, "tested_source_commit": None,
        "disk_free_bytes_at_freeze": shutil.disk_usage(ROOT).free,
        "production_reward_authorized": False,
    }
    write(output / "SOURCE_FREEZE_RECEIPT.json", (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
