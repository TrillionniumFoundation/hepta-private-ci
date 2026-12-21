"""Read-only identities and post-process seals; never loads models or SQLite."""
import hashlib
import json
import os
from pathlib import Path
import stat


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    data = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return sha(data)


def regular(path, domain):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 67_108_864:
        raise ValueError(f"bounded original regular file required: {path}")
    if path.resolve(strict=True) != path:
        raise ValueError(f"canonical original path required: {path}")
    data = path.read_bytes()
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_mode")
    if any(getattr(before, f) != getattr(after, f) for f in fields) or len(data) != after.st_size:
        raise ValueError(f"original changed while sealed: {path}")
    return dict(path=str(path), bytes=len(data), sha256=sha(data), domain=domain,
                mode=after.st_mode, dev=after.st_dev, ino=after.st_ino, modified_ns=after.st_mtime_ns), data


def walk(root, domain):
    if root.resolve(strict=True) != root or root.is_symlink() or not root.is_dir():
        raise ValueError(f"canonical retained directory required: {root}")
    rows, special = [], []
    for path in sorted(root.rglob("*")):
        kind = path.lstat().st_mode
        if stat.S_ISDIR(kind):
            continue
        if stat.S_ISSOCK(kind) and domain == "authbus-runtime":
            special.append(dict(path=str(path), kind="unix_socket"))
            continue
        row, _ = regular(path, domain)
        rows.append(row)
    return rows, special


def roots(root, export):
    return [(root / "good", "protected"), (root / "task-inputs", "protected"),
            (root / "activation-state", "protected"), (root / "activation-frontier", "protected"),
            (Path(export["artifact_root"]), "protected"), (Path(export["authbus_root"]), "authbus-runtime")]


def collect(root, export):
    rows, specials = [], []
    for directory, domain in roots(root, export):
        files, skipped = walk(directory, domain)
        rows.extend(files)
        specials.extend(skipped)
    for name in ["WARM_EXPORT.json", "FROZEN_PLAN.json"]:
        rows.append(regular(root / name, "protected")[0])
    if len(rows) != len({r["path"] for r in rows}) or not 1 <= len(rows) <= 4096:
        raise ValueError("complete disjoint bounded original file inventory required")
    return sorted(rows, key=lambda r:r["path"]), specials


def seal_warm(root, evidence, returncode):
    exported = (root / "WARM_EXPORT.json").read_bytes()
    export = json.loads(exported)
    result = json.loads((root / "WARM_RESULT.json").read_bytes())
    if returncode != 0 or result["pid"] != export["warm_pid"] or result["finite_gate"] != "PASS":
        raise ValueError("only an actual successful exited warm process can be sealed")
    rows, special = collect(root, export)
    snapshots, databases = [], []
    for index, row in enumerate(rows):
        path = Path(row["path"])
        observed, data = regular(path, row["domain"])
        if observed != row:
            raise ValueError("source changed before immutable evidence copy")
        target = evidence / "warm_inputs" / f"{index:04d}.bin"
        write(target, data)
        snapshots.append(dict(original_path=row["path"], snapshot=str(target), bytes=len(data), sha256=sha(data)))
        if row["domain"] == "authbus-runtime" and data.startswith(b"SQLite format 3\0"):
            databases.append(row["path"])
    seal = dict(schema="hepta.temporal-cold.warm-seal.v1", warm_pid=export["warm_pid"], warm_exit_code=returncode,
                export_sha256=sha(exported), files=rows)
    digest = write(root / "WARM_SEAL.json", seal)
    write(evidence / "WARM_SNAPSHOTS.json", dict(files=snapshots, transient_sockets=special))
    mutable = {str(Path(export["authbus_root"]) / "authbus-replay-checkpoint.json")}
    for database in databases:
        mutable.update(database + suffix for suffix in ("", "-wal", "-shm", "-journal"))
    plan = dict(schema="hepta.temporal-cold.declared-mutations.v1", warm_seal_sha256=digest,
                description="new signed task may update original AuthBus/cognitive SQLite files, sidecars and replay checkpoint",
                runtime_mutable_files=sorted(mutable), original_model_owner_content_changes_allowed=False,
                metadata_changes="record every observed mode, dev, inode and mtime change", new_outputs="explicit cold task/policy/refusal paths")
    write(evidence / "DECLARED_MUTATIONS.json", plan)
    return export, seal, digest, plan


def compare(root, export, seal, plan):
    rows, special = collect(root, export)
    before = {row["path"]:row for row in seal["files"]}
    after = {row["path"]:row for row in rows}
    changes, errors = [], []
    mutable = set(plan["runtime_mutable_files"])
    for name in sorted(before.keys() | after.keys()):
        old, new = before.get(name), after.get(name)
        if old == new:
            continue
        content_changed = old is None or new is None or any(old[k] != new[k] for k in ("bytes", "sha256"))
        allowed = not content_changed or name in mutable
        changes.append(dict(path=name, before=old, after=new, content_changed=content_changed,
                            classification="declared-new-task-runtime" if name in mutable else "original-protected-or-runtime-metadata",
                            allowed=allowed))
        if not allowed:
            errors.append(name)
    return dict(scope="all-original-files-after-process-exit", unchanged_content_protected=not errors,
                observed_changes=changes, unexpected_content_changes=errors, transient_sockets=special,
                actual_native_calls=0, sqlite_connections=0)
