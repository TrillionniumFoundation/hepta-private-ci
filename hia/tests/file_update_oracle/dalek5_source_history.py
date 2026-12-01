"""Exact Dalek 5.1 successor projection, not behavioral or full admission."""
import hashlib
import json
from pathlib import Path
from .dependencies import _read, _identity

HISTORY = Path(__file__).with_name("dalek5_source_history_20261129.json")
# Bind the exact transition file by Git blob identity as well as its physical read.
HISTORY_BLOB = "542e2afd66941a18e9b35ec2ecf31d4aab091a6b"

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def history():
    data, binding = _read(HISTORY)
    if git_blob(data) != HISTORY_BLOB:
        raise RuntimeError("Dalek transition history changed")
    value = json.loads(data)
    if value["schema"] != "codex.hia.dalek5-source-transition.v1":
        raise RuntimeError("unknown Dalek transition schema")
    return value, binding

def exact_replace(data, after, before):
    after, before = after.encode(), before.encode()
    if data.count(after) != 1:
        raise RuntimeError("Dalek inverse requires exactly one match")
    return data.replace(after, before, 1)

def project(actual, h):
    if set(actual) != set(h["paths"]) or {p: git_blob(b) for p,b in actual.items()} != h["current"]:
        raise RuntimeError("unreviewed or mixed Dalek source triple")
    manifest, lock, bazel = h["paths"]
    result = dict(actual)
    result[manifest] = exact_replace(result[manifest], h["manifest_added"], "")
    blocks = result[lock].split(b"\n[[package]]\n")
    for change in h["lock_blocks"]:
        after = change["after"].encode()
        if blocks.count(after) != 1:
            raise RuntimeError("Dalek inverse requires one complete package")
        blocks[blocks.index(after)] = change["before"].encode()
    result[lock] = b"\n[[package]]\n".join(blocks)
    change = h["bazel_line"]
    result[bazel] = exact_replace(result[bazel], change["after"], change["before"])
    if {p: git_blob(b) for p,b in result.items()} != h["old"]:
        raise RuntimeError("Dalek inverse did not recover exact predecessor triple")
    return result

def matches_pair(actual):
    """Recognize only the complete exact successor manifest and Cargo lock."""
    h, _ = history()
    pair = h["paths"][:2]
    if set(actual) == set(pair) and all(git_blob(actual[p]) == h["current"][p] for p in pair):
        return True
    from . import chrono_four_edge_source_history as chrono_four
    return chrono_four.matches_pair(actual)

def bazel_matches(data, binding, expected, projection):
    """Only the admitted successor can project the regenerated physical Bazel lock."""
    if _identity(data) == expected:
        return projection is None
    if projection is None:
        return False
    return (binding == projection["actual"]["MODULE.bazel.lock"]
            and projection["restored"]["MODULE.bazel.lock"] == expected)

def capture(repo):
    h, hb = history()
    files = {p: _read(Path(repo) / p) for p in h["paths"]}
    actual = {p: row[0] for p,row in files.items()}
    from . import chrono_four_edge_source_history as chrono_four
    successor = None
    if chrono_four.matches_pair({p: actual[p] for p in h["paths"][:2]}):
        successor = chrono_four.capture(repo)
        if any(successor["report"]["actual"][p] != files[p][1] for p in h["paths"]):
            raise RuntimeError("Dalek source changed during Chrono four-edge capture")
        projected = {p: successor["restored"][p] for p in h["paths"]}
    else:
        projected = actual
    restored = project(projected, h)
    result = {"restored": restored, "report": {
        "schema": "codex.hia.dalek5-source-projection.v1",
        "actual": {p: row[1] for p,row in files.items()},
        "restored": {p: _identity(b) for p,b in restored.items()},
        "history": hb, "helper": _read(__file__)[1],
        "package_inverses": 4, "manifest_inverses": 1, "bazel_inverses": 1,
        "dependency_graph_equivalence_claimed": False,
        "whole_qualified": False}}
    if successor is not None:
        result["report"]["chrono_four_edge_source_history"] = successor["report"]
    verify(result)
    return result

def verify(result):
    report = result["report"]
    for binding in [*report["actual"].values(), report["history"], report["helper"]]:
        if _read(binding["path"])[1] != binding:
            raise RuntimeError("captured Dalek source identity changed: " + binding["path"])
    if "chrono_four_edge_source_history" in report:
        from . import chrono_four_edge_source_history as chrono_four
        chrono_four.verify({"report": report["chrono_four_edge_source_history"]})
