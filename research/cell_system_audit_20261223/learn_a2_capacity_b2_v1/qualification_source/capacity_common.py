"""Bounded B2 qualification I/O and exact parent/new-source lineage. No import effects."""
import hashlib
import json
import os
import pathlib
import resource
import stat
import time

CAP = 512 * 1024 * 1024
OLD_CAP = 128 * 1024 * 1024
QUAL_CAP = 4 * 1024 * 1024 * 1024
BUDGET_NS = 180_000_000_000
OLD_SOURCE = "460ca447d95612183d20856a9cc3cdbf535243f692a26c6ceb354ac149b6925d"
NEW_SOURCE = "636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1"
OLD_BINARY = "f447a5078ee05e42913efdf10d8a500a5528b035a84e3c5ab8953106eb34bf3e"
OLD_QUAL = "660c74f40c422d3d75dcbe6a9eab03925880da22fdcbb72e919e3e3f8a58f6ad"
CORE_SHA = "a0235c57aae45bb69aa18f39b6da9b116cd72c6e0354da1aca935c40dc6e84e7"
HEAD = "555b6055d7ff17abf1e503821dd95f9839213511"
BASE = pathlib.Path("/home/alex/work")
OLD_ROOT = BASE / "cell-fcf2-learn-a2-static-v9-20261223"
NEW_ROOT = BASE / "cell-fcf2-learn-a2-capacity-b2-static-20261223-v1"
OLD_EVIDENCE = BASE / "cell-fcf2-learn-a2-validation-v9-20261223"
NEW_EVIDENCE = BASE / "cell-fcf2-learn-a2-capacity-b2-validation-20261223-v1"
HERE = pathlib.Path(__file__).resolve().parent
CORE = HERE / "core-b2"
CONTRACT_PATH = "source/codex-rs/hepta-agentd/examples/learn_r1_a2/contract.rs"
REPLACEMENT = {"from": "pub const MAX_OUTPUT: u64 = 128 * 1024 * 1024;",
               "to": "pub const MAX_OUTPUT: u64 = 512 * 1024 * 1024;"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_path(path):
    path = pathlib.Path(path)
    require(path.is_absolute() and ".." not in path.parts, "absolute normalized original path")
    for part in (path, *path.parents):
        require(not part.is_symlink(), "no symlink component")
    return path


def read(path, limit=1024 * 1024):
    path = checked_path(path)
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= limit, "bounded original regular file")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k)
            for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")),
            "stable original file read")
    return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, limit=1024 * 1024):
    raw = read(path, limit)
    return {"path": str(checked_path(path)), "bytes": len(raw), "sha256": sha(raw)}


def load(path):
    return json.loads(read(path))


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir(path):
    path = checked_path(path)
    path.mkdir(mode=0o700)
    sync_dir(path)
    sync_dir(path.parent)


def write(path, value):
    raw = value if isinstance(value, bytes) else (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= 1024 * 1024, "bounded qualification JSON")
    path = checked_path(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def guard_tree(root, manifest_name, expected):
    raw = read(root / manifest_name)
    require(sha(raw) == expected, "exact source manifest")
    manifest = json.loads(raw)
    names = set()
    for item in manifest["files"]:
        name = pathlib.PurePosixPath(item["path"])
        require(not name.is_absolute() and ".." not in name.parts and str(name) not in names,
                "bounded distinct manifest members")
        names.add(str(name))
        data = read(root / str(name), 32 * 1024 * 1024)
        require(len(data) == item["bytes"] and sha(data) == item["sha256"],
                "exact source member " + str(name))
    return manifest


def qualification_guard():
    raw = read(HERE / "QUALIFICATION_MANIFEST_B2.json")
    value = json.loads(raw)
    require(value["candidate_source_manifest_sha256"] == NEW_SOURCE
            and value["core_manifest_sha256"] == CORE_SHA, "qualification/source binding")
    for item in value["files"]:
        require(pin(HERE / item["path"]) == {
            "path": str(HERE / item["path"]), "bytes": item["bytes"], "sha256": item["sha256"]},
            "exact qualification source")
    return sha(raw)


def lineage(new_binary):
    old = guard_tree(OLD_ROOT, "EXECUTION_SOURCE_MANIFEST_V9.json", OLD_SOURCE)
    new = guard_tree(NEW_ROOT, "EXECUTION_SOURCE_MANIFEST_B2.json", NEW_SOURCE)
    require(old["product_head"] == new["product_head"] == HEAD
            and old["product_tree"] == new["product_tree"], "same published product source")
    old_rust = {r["path"]: r for r in old["files"] if r["path"].startswith("source/")}
    new_rust = {r["path"]: r for r in new["files"] if r["path"].startswith("source/")}
    require(old_rust.keys() == new_rust.keys() and len(old_rust) == 18, "same eighteen Rust files")
    changed = [n for n in sorted(old_rust) if old_rust[n]["sha256"] != new_rust[n]["sha256"]]
    require(changed == [CONTRACT_PATH], "one changed Rust capacity constant")
    before, after = read(OLD_ROOT / CONTRACT_PATH), read(NEW_ROOT / CONTRACT_PATH)
    source, target = REPLACEMENT["from"].encode(), REPLACEMENT["to"].encode()
    require(before.count(source) == 1 and before.replace(source, target) == after,
            "literal single capacity replacement, no numeric/control change")
    reference = load(OLD_ROOT / "REFERENCE_PINS_V6.json")
    require(read(OLD_ROOT / "REFERENCE_PINS_V6.json") == read(NEW_ROOT / "REFERENCE_PINS_V6.json")
            and len(reference["files"]) == 58, "same 58 actual product references")
    parent_pin = pin(OLD_EVIDENCE / "QUALIFICATION_WRAPPER_RESULT_V9.json")
    require(parent_pin["sha256"] == OLD_QUAL, "unaltered original V9 30/133 result")
    parent = load(parent_pin["path"])
    require(parent["status"] == "PASS" and parent["original_child"]["returncode"] == 0
            and parent["original_terminal_deadline_gate"]["status"] == "PASS"
            and parent["source_manifest_sha256"] == OLD_SOURCE
            and parent["binary_sha256"] == OLD_BINARY
            and parent["original_result"]["phase_checks_completed"] == 30
            and parent["original_result"]["confirmed_reader_calls_from_original_checked_artifacts"] == 133,
            "original qualification stays old parent, not a new execution")
    old_binary = pin(OLD_EVIDENCE / "binary/learn_r1_a2", 256 * 1024 * 1024)
    require(old_binary["bytes"] == 73264664 and old_binary["sha256"] == OLD_BINARY,
            "retained actual old executable")
    actual = pin(new_binary["path"], 256 * 1024 * 1024)
    require(actual == {k: new_binary[k] for k in ("path", "bytes", "sha256")},
            "actual new executable from one successful build")
    return {
        "status": "PASS", "parent_source_manifest_sha256": OLD_SOURCE,
        "parent_binary_sha256": OLD_BINARY, "candidate_source_manifest_sha256": NEW_SOURCE,
        "candidate_binary_sha256": actual["sha256"], "changed_rust_paths": changed,
        "unchanged_rust_files": 17, "unchanged_product_reference_files": 58,
        "literal_replacement": REPLACEMENT, "parent_qualification": parent_pin,
        "old_binary": old_binary, "new_binary": actual,
        "unchanged_entry_limit": 131072,
        "entry_limit_qualification_reexecuted": False,
    }


def tree_size(root):
    total, entries = 0, 0
    for current, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            path = pathlib.Path(current) / name
            require(not path.is_symlink(), "no output symlink")
            entries += 1
            require(entries <= 131072, "bounded qualification evidence entries")
        for name in files:
            observed = (pathlib.Path(current) / name).lstat()
            require(stat.S_ISREG(observed.st_mode) and observed.st_nlink == 1,
                    "regular independent qualification files")
            total += observed.st_size
    return total


def cgroup_limits():
    row = next(r for r in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if r.startswith("0::"))
    group = pathlib.Path("/sys/fs/cgroup") / row[3:].lstrip("/")
    memory = (group / "memory.max").read_text().strip()
    quota, period = (group / "cpu.max").read_text().split()
    require(memory != "max" and 0 < int(memory) <= 2 * 1024**3
            and quota != "max" and 0 < int(quota) <= int(period),
            "inherited 2GiB and at-most-one-CPU group")
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    require(soft == resource.RLIM_INFINITY or soft >= CAP + 1,
            "inherited FSIZE must already permit the fixed cap+1 sparse fixture")
    return {"cgroup": str(group), "memory_max_bytes": int(memory),
            "cpu_max": [int(quota), int(period)], "rlimit_fsize": [soft, hard],
            "rlimit_fsize_changed": False}


def sparse(root, name, size):
    directory = root / name
    mkdir(directory)
    path = directory / "ARTIFICIAL_SPARSE_PADDING.bin"
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        os.ftruncate(fd, size)
        os.fsync(fd)
        row = os.fstat(fd)
    finally:
        os.close(fd)
    sync_dir(directory)
    require(row.st_size == size and row.st_nlink == 1, "actual fixed sparse logical size")
    return {"path": str(path), "unit_root": str(directory), "logical_bytes": row.st_size,
            "allocated_blocks_512": row.st_blocks, "inode": row.st_ino, "device": row.st_dev,
            "mtime_ns": row.st_mtime_ns, "ctime_ns": row.st_ctime_ns,
            "content_read_or_hash": False, "artificial_only": True}


def unchanged_sparse(original):
    path = checked_path(original["path"])
    now = path.lstat()
    require(stat.S_ISREG(now.st_mode) and now.st_nlink == 1 and
            all(getattr(now, a) == original[b] for a, b in (
                ("st_size", "logical_bytes"), ("st_blocks", "allocated_blocks_512"),
                ("st_ino", "inode"), ("st_dev", "device"), ("st_mtime_ns", "mtime_ns"),
                ("st_ctime_ns", "ctime_ns"))), "sparse fixture retained unchanged")
