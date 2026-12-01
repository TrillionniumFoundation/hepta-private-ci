"""Exact forward/resume source transition, preserving the original resource history."""
import hashlib
from pathlib import Path

from .dependencies import _read
from . import exec_server_fixture_build_source_history as previous

DEPENDENCY = previous.DEPENDENCY
ORIGINAL_TREE = previous.ORIGINAL_TREE
PREVIOUS_TREE = "1cf644232746877c005df86f726be59cd2e76b0f"
CURRENT_TREE = "81d1c7238c61c919dde4c75a340c68701598cd30"
LEAF_COUNT = 144
LEAVES = {
    "src/forward.rs": (
        "09ccc5d586fbe05e582dbbed24d39907671cb579",
        "846781de13f920abf1420c7cd165988b469c737c"),
    "src/forward_tests.rs": (
        "a6740ca882b84c6bac2a47b1ee8ef8fc647a6229",
        "438c40109baa583058b8411f494df6bce00f08a0"),
    "tests/common/exec_server.rs": (
        "ea4f5b166cac271930382ef158edd5ac7db66253",
        "74481bb5708dd070bd0435f5a59bba19a6498441"),
    "tests/forward.rs": (
        "02c272bdaef11e8106769444bdc75adb3af33cc7",
        "da7728a76baa137c71ff890cdbda835d7b265073"),
    "tests/process.rs": (
        "60045e8b3318cf9cbd0eba5b29247c00c0a907b9",
        "6b101a9b3c8adf928e2d27f0bdd77a1ce2ada030"),
}


def reverse_forward_tree(producer, relative, expected, actual, listing):
    from . import identity

    if (relative, expected, actual) != (DEPENDENCY, ORIGINAL_TREE, CURRENT_TREE):
        raise RuntimeError("unreviewed forward/resume source projection")
    if previous.CURRENT_TREE != PREVIOUS_TREE or not listing.endswith(b"\0"):
        raise RuntimeError("preceding resource pin or complete listing changed")
    entries = {}
    for row in listing[:-1].split(b"\0"):
        try:
            header, path = row.split(b"\t", 1)
            mode, kind, blob = header.decode("ascii").split(" ")
            name = path.decode("utf-8")
        except (UnicodeError, ValueError) as error:
            raise RuntimeError("invalid forward/resume dependency leaf") from error
        if (kind != "blob" or mode not in {"100644", "100755"} or len(blob) != 40
                or any(c not in "0123456789abcdef" for c in blob) or name in entries
                or any(part in {"", ".", ".."} for part in name.split("/"))
                or any(c in name for c in "\t\r\n\\")):
            raise RuntimeError("invalid or duplicate forward/resume dependency leaf")
        entries[name] = (mode, blob)
    if len(entries) != LEAF_COUNT or identity._dependency_tree_digest(entries) != CURRENT_TREE:
        raise RuntimeError("complete current forward/resume dependency tree changed")
    projected, captured = dict(entries), {}
    for name, (before, after) in LEAVES.items():
        if entries.get(name) != ("100644", after):
            raise RuntimeError("reviewed forward/resume leaf changed: " + name)
        data, binding = _read(Path(producer) / DEPENDENCY / name)
        if (binding["mode"] & 0o111
                or hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != after):
            raise RuntimeError("physical forward/resume source differs: " + name)
        captured[name] = binding
        projected[name] = ("100644", before)
    if identity._dependency_tree_digest(projected) != PREVIOUS_TREE:
        raise RuntimeError("forward/resume inverse did not recover preceding tree")
    previous_listing = b"".join(
        mode.encode() + b" blob " + blob.encode() + b"\t" + name.encode() + b"\0"
        for name, (mode, blob) in sorted(projected.items()))
    previous_proof = previous.reverse_resource_tree(
        producer, relative, expected, PREVIOUS_TREE, previous_listing)
    for name, binding in captured.items():
        if _read(Path(producer) / DEPENDENCY / name)[1] != binding:
            raise RuntimeError("captured forward/resume source identity changed: " + name)
    _, helper = _read(Path(__file__))
    return ({"schema": "codex.hia.path-dependency-forward-resume-projection.v1",
             "dependency": relative, "actual_tree": actual, "actual_leaf_count": len(entries),
             "intermediate_tree": PREVIOUS_TREE, "original_tree": expected,
             "actual_changed_files": captured, "helper": helper,
             "changed_source_leaves": len(LEAVES), "previous_projection": previous_proof,
             "platform_behavior_equivalence_claimed": False}, previous_listing)
