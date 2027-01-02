"""Exact fixed-checkout and additive source-capsule admission; no Rust execution."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

MAX_FILE = 64 * 1024**2
MAX_SOURCE = 3 * 1024**3
MAX_ENTRIES = 250_000


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def read(path, cap=MAX_FILE):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded regular input")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "input changed while read")
    require(len(raw) == before.st_size and len(raw) <= cap, "input size")
    return raw


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def git(base, *arguments):
    return subprocess.check_output(["git", "-C", str(base), *arguments], timeout=60)


def canonical_path(base, relative):
    require(isinstance(relative, str) and relative and "\0" not in relative, "source path")
    parts = Path(relative).parts
    require(not Path(relative).is_absolute() and ".." not in parts and ".git" not in parts, "confined path")
    path = base / relative
    require(path.parent.resolve().is_relative_to(base), "source parent containment")
    return path


def file_row(base, relative):
    path = canonical_path(base, relative)
    state = path.lstat()
    if stat.S_ISLNK(state.st_mode):
        raw = os.readlink(path).encode()
        mode = "120000"
    else:
        raw = read(path)
        mode = "100755" if state.st_mode & 0o111 else "100644"
    return {"path": relative, "mode": mode, "bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw)}


def fixed_tree(base):
    rows = {}
    for record in git(base, "ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if not record:
            continue
        metadata, name = record.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        require(kind == "blob" and mode in ("100644", "100755", "120000"), "no unbound submodules")
        relative = name.decode()
        require(relative not in rows, "unique Git source path")
        rows[relative] = {"mode": mode, "git_blob": oid}
    require(0 < len(rows) <= MAX_ENTRIES, "source entry cap")
    return rows


def inventory(base, expected):
    rows, total = [], 0
    for relative in sorted(expected):
        row = file_row(base, relative)
        want = expected[relative]
        for key in ("mode", "git_blob", "bytes", "sha256"):
            if key in want:
                require(row[key] == want[key], "source mismatch: " + relative + ":" + key)
        total += row["bytes"]
        require(total <= MAX_SOURCE, "complete source byte cap")
        rows.append(row)
    # Ignored runtime outputs are outside the source identity. Every unignored
    # new source must be one of the explicitly frozen capsule additions.
    extras = git(base, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
    require(all(not name or name.decode() in expected for name in extras), "unexpected new source")
    return rows


def prepare(base, capsule_file, capsule_sha, output):
    require(base.is_dir() and base == base.resolve(), "canonical checkout")
    raw = read(capsule_file, 4 * 1024**2)
    require(sha(raw) == capsule_sha, "frozen capsule digest")
    capsule = strict_json(raw)
    require(capsule["schema"] == "hepta.gaussian.original-owner-failure.combined-source.r1",
            "original combined capsule schema")
    require(capsule["base_revision"] == "256a033050fbd04d9d1f5143819140c8757b4ec8",
            "fixed original baseline")
    require(git(base, "rev-parse", "HEAD").decode().strip() == capsule["base_revision"], "fixed commit")
    require(git(base, "rev-parse", "HEAD:codex-rs").decode().strip() ==
            "114778c92adf6716454e1096ef4db56bfb3f51b2", "fixed Rust tree")
    require(not git(base, "status", "--porcelain", "--untracked-files=normal"),
            "clean complete original checkout")
    original = fixed_tree(base)
    before = inventory(base, original)
    save(output / "SOURCE_BASELINE.json", before)
    save(output / "INPUT_SOURCE_CAPSULE.json", raw)
    expected = {row["path"]: row for row in before}
    parents = {}
    for row in capsule["before_files"]:
        relative = row["path"]
        require(relative not in parents, "unique full parent")
        data = row["content"].encode()
        require(len(data) == row["bytes"] and sha(data) == row["sha256"]
                and blob(data) == row["git_blob"], "full saved parent content")
        parents[relative] = {k: row[k] for k in ("bytes", "sha256", "git_blob")}
    require(len(parents) == 43, "exact 43 complete production parents")
    paths = []
    for row in capsule["files"]:
        relative = row["path"]
        require(relative.startswith(("codex-rs/", "hia/")) and relative not in paths,
                "unique exact 49 overlay scope")
        paths.append(relative)
        path = canonical_path(base, relative)
        predecessor = row["before"]
        if predecessor is None:
            require(relative not in original and relative not in parents
                    and not path.exists() and not path.is_symlink(), "new source absent")
        else:
            actual = file_row(base, relative)
            require(parents.get(relative) == predecessor
                    and all(actual[k] == v for k, v in predecessor.items()), "exact earliest full parent")
            require(actual["mode"] in ("100644", "100755"), "regular original overlay")
        data = row["content"].encode()
        candidate = row["candidate"]
        require(len(data) == candidate["bytes"] and sha(data) == candidate["sha256"]
                and blob(data) == candidate["git_blob"], "full candidate identity")
    require(len(paths) == 49 and paths == sorted(paths), "canonical exact 49 overlay")
    require(set(parents) == {r["path"] for r in capsule["files"] if r["before"] is not None},
            "complete before namespace")
    for row in capsule["files"]:
        path = canonical_path(base, row["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = expected[row["path"]]["mode"] if row["before"] is not None else "100644"
        with path.open("wb" if row["before"] else "xb") as stream:
            stream.write(row["content"].encode())
            stream.flush()
            os.fsync(stream.fileno())
        path.chmod(int(mode, 8) & 0o777)
        expected[row["path"]] = {"path": row["path"], "mode": mode, **row["candidate"]}
    after = inventory(base, expected)
    save(output / "SOURCE_EXPECTED.json", after)
    save(output / "SOURCE_BINDING.json", {
        "schema": "hepta.gaussian.owner.github-source-binding.v1", "capsule_sha256": sha(raw),
        "fixed_commit": capsule["base_revision"],
        "fixed_codex_tree": "114778c92adf6716454e1096ef4db56bfb3f51b2",
        "source_file_count": len(after), "initial_overlay_count": 49, "full_parent_count": 43,
        "source_bytes": sum(row["bytes"] for row in after),
        "all_unlisted_tracked_paths_preserved": True,
        "Rust_builds": 0, "tests": 0, "formal_B3_builds": 0,
    })
    return after
