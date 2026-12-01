"""Exact four-edge Chrono source inverse; not a Cargo/Bazel or behavior result."""
import hashlib
import json
from pathlib import Path

from .dependencies import _identity, _read

HISTORY = Path(__file__).with_name("chrono_four_edge_source_history_20261201.json")
HISTORY_BLOB = "2f83a5974e6b545bcb48023148002baac8fe52ff"
ROOTS = ("codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "MODULE.bazel.lock")
PACKAGES = frozenset(("codex-app-server-transport", "codex-cloud-tasks-mock-client",
                      "codex-goal-extension", "codex-hepta-memory-extension"))


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def history():
    data, binding = _read(HISTORY)
    if git_blob(data) != HISTORY_BLOB:
        raise RuntimeError("Chrono four-edge transition history changed")
    value = json.loads(data)
    if value["schema"] != "codex.hia.chrono-four-edge-transition.v1":
        raise RuntimeError("unknown Chrono four-edge transition schema")
    return value, binding


def exact_replace(data, after, before):
    if data.count(after) != 1:
        raise RuntimeError("Chrono four-edge inverse requires exactly one hunk")
    return data.replace(after, before, 1)


def project(actual, h):
    """Only the complete pinned physical successor can recover the predecessor."""
    if set(actual) != set(h["current"]) or {p: git_blob(b) for p, b in actual.items()} != h["current"]:
        raise RuntimeError("unreviewed or mixed Chrono four-edge source set")
    if set(h["old"]) != set(actual) or set(h["source_hunks"]) != set(actual) - set(ROOTS):
        raise RuntimeError("Chrono four-edge transition inventory changed")
    changes = h["lock_blocks"]
    if len(changes) != 4 or {c["name"] for c in changes} != PACKAGES:
        raise RuntimeError("Chrono four-edge package inventory changed")
    restored = dict(actual)
    blocks = restored[ROOTS[1]].split(b"\n[[package]]\n")
    for change in changes:
        after, before = change["after"].encode(), change["before"].encode()
        marker = f'name = "{change["name"]}"\n'.encode()
        if (not before.startswith(marker) or not after.startswith(marker)
                or before.count(b'\n "chrono",') != 1
                or before.replace(b'\n "chrono",', b'', 1) != after
                or blocks.count(after) != 1):
            raise RuntimeError("Chrono four-edge inverse requires one complete package")
        blocks[blocks.index(after)] = before
    restored[ROOTS[1]] = b"\n[[package]]\n".join(blocks)
    for path, hunks in h["source_hunks"].items():
        for hunk in reversed(hunks):
            restored[path] = exact_replace(restored[path], hunk["after"].encode(), hunk["before"].encode())
    if {p: git_blob(b) for p, b in restored.items()} != h["old"]:
        raise RuntimeError("Chrono four-edge inverse did not recover exact predecessor")
    return restored


def matches_pair(actual):
    h, _ = history()
    return set(actual) == set(ROOTS[:2]) and all(git_blob(actual[p]) == h["current"][p] for p in ROOTS[:2])


def capture(repo):
    h, hb = history()
    files = {p: _read(Path(repo) / p) for p in h["current"]}
    restored = project({p: row[0] for p, row in files.items()}, h)
    result = {"restored": restored, "report": {
        "schema": "codex.hia.chrono-four-edge-source-projection.v1",
        "actual": {p: row[1] for p, row in files.items()},
        "restored": {p: _identity(b) for p, b in restored.items()},
        "history": hb, "helper": _read(__file__)[1], "package_inverses": 4,
        "source_files_inverted": len(h["source_hunks"]),
        "dependency_graph_equivalence_claimed": False, "whole_qualified": False}}
    verify(result)
    return result


def verify(result):
    report = result["report"]
    for binding in [*report["actual"].values(), report["history"], report["helper"]]:
        if _read(binding["path"])[1] != binding:
            raise RuntimeError("captured Chrono four-edge source identity changed: " + binding["path"])
