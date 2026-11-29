"""Exact Bazel test-resource transition, preserving all previous source pins."""
import hashlib
from pathlib import Path

from .dependencies import _read
from . import exec_server_fixture_source_history as previous

DEPENDENCY = previous.DEPENDENCY
ORIGINAL_TREE = previous.ORIGINAL_TREE
PREVIOUS_TREE = "2c20219dcf707f8e04d458fd399d6bec8ae20215"
CURRENT_TREE = "1cf644232746877c005df86f726be59cd2e76b0f"
LEAF_COUNT = 144
LEAF = "BUILD.bazel"
BEFORE = "edd3380811608c669440f20c0083b01fe60874a7"
AFTER = "4a2bcf5b3436f807f06da565ceb4d752ad5d7281"


def reverse_resource_tree(producer, relative, expected, actual, listing):
    from . import identity

    if (relative, expected, actual) != (DEPENDENCY, ORIGINAL_TREE, CURRENT_TREE):
        raise RuntimeError("unreviewed test resource dependency projection")
    if previous.CURRENT_TREE != PREVIOUS_TREE or not listing.endswith(b"\0"):
        raise RuntimeError("preceding resource pin or complete listing changed")
    entries = {}
    for row in listing[:-1].split(b"\0"):
        try:
            header, path = row.split(b"\t", 1)
            mode, kind, blob = header.decode("ascii").split(" ")
            name = path.decode("utf-8")
        except (UnicodeError, ValueError) as error:
            raise RuntimeError("invalid test resource dependency leaf") from error
        if (kind != "blob" or mode not in {"100644", "100755"} or len(blob) != 40
                or any(c not in "0123456789abcdef" for c in blob) or name in entries
                or any(part in {"", ".", ".."} for part in name.split("/"))
                or any(c in name for c in "\t\r\n\\")):
            raise RuntimeError("invalid or duplicate test resource dependency leaf")
        entries[name] = (mode, blob)
    if len(entries) != LEAF_COUNT or identity._dependency_tree_digest(entries) != CURRENT_TREE:
        raise RuntimeError("complete current test resource dependency tree changed")
    if entries.get(LEAF) != ("100644", AFTER):
        raise RuntimeError("reviewed test resource leaf changed")
    data, binding = _read(Path(producer) / DEPENDENCY / LEAF)
    if binding["mode"] & 0o111 or hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != AFTER:
        raise RuntimeError("physical test resource source differs from its Git leaf")
    projected = dict(entries)
    projected[LEAF] = ("100644", BEFORE)
    if identity._dependency_tree_digest(projected) != PREVIOUS_TREE:
        raise RuntimeError("test resource inverse did not recover the complete preceding tree")
    previous_listing = b"".join(
        mode.encode() + b" blob " + blob.encode() + b"\t" + name.encode() + b"\0"
        for name, (mode, blob) in sorted(projected.items()))
    previous_proof = previous.reverse_fixture_tree(
        producer, relative, expected, PREVIOUS_TREE, previous_listing)
    if _read(Path(producer) / DEPENDENCY / LEAF)[1] != binding:
        raise RuntimeError("captured test resource source identity changed")
    _, helper = _read(Path(__file__))
    return {"schema": "codex.hia.path-dependency-test-resource-projection.v1",
            "dependency": relative, "actual_tree": actual, "actual_leaf_count": len(entries),
            "intermediate_tree": PREVIOUS_TREE, "original_tree": expected,
            "actual_changed_files": {LEAF: binding}, "helper": helper,
            "changed_source_leaves": 1, "previous_projection": previous_proof,
            "platform_behavior_equivalence_claimed": False}
