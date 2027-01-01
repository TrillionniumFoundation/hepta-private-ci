#!/usr/bin/env python3
"""Admit the complete row parser before recovering its complete predecessor.

This source inverse is only for retained source controls. Runtime calls use the
current HIA implementation and never invoke this Python reference.
"""
import hashlib
import importlib.util
from pathlib import Path
import re
import sys

SOURCE_PATH = "hia/memory_projection_digest.hepta"
REFERENCE_PATH = "hia/memory_projection_digest_fast_row_reference.py"
MEMO_PATH = "hia/memory_projection_digest_memo.py"
SHA_PATH = "hia/control_candidate_digest.hepta"
CURRENT = {
    "bytes": 337514,
    "sha256": "787629a3eb7c7dfc7b46aeea7410e64604861fe7ba8e8d2925e594cdd885b8c4",
    "git_blob": "9dcd0dbb6992d90b96844cb23a1ee180da672675",
}
PREDECESSOR = {
    "bytes": 279457,
    "sha256": "1b63719c49a7fd7943c8505bc981f74f0566eaa31e15adffc4dd87196e0301ec",
    "git_blob": "d8c3da45d53a9c5ea851ac7926602e37ad8370b4",
}
REFERENCE_SHA256 = "97e5a7d51df648cea6d0e28bddfe7f572411b7510713efd5d2c2fd4252c81aa2"
MEMO_SHA256 = "d94e60c3391385087e583ed8d0b7a651283bc673a35535ce0fe49e4fc51bd01c"
SHA_SHA256 = "d754b276c6a541c67c9c65122093ad869d9e3aea85f1c0c0ae05b79711b7983b"
CHANGED_FUNCTIONS = ("projection_chunk", "projection_chunk_cached")
ADDED_FUNCTIONS = (
    "projection_fast_row_probe_1", "projection_fast_row_probe_2", "projection_fast_row_probe_3",
    "projection_fast_row_commit_1", "projection_fast_row_commit_2", "projection_fast_row_commit_3",
    "projection_fast_row_commit_1_cached", "projection_fast_row_commit_2_cached",
    "projection_fast_row_commit_3_cached",
)

def identity(raw):
    if type(raw) is not bytes:
        raise ValueError("source inverse requires exact bytes")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def exact(raw, expected):
    if identity(raw) != expected:
        raise ValueError("complete source differs from the fixed parser input")

def functions(raw):
    matches = list(re.finditer(rb"(?m)^fn ([A-Za-z0-9_]+)\(", raw))
    names = [match.group(1).decode() for match in matches]
    if len(names) != len(set(names)):
        raise ValueError("duplicate source function")
    result = {name: raw[match.start():matches[index + 1].start() if index + 1 < len(matches) else len(raw)]
              for index, (name, match) in enumerate(zip(names, matches, strict=True))}
    if not matches or any(not body.endswith(b"end\n") for body in result.values()):
        raise ValueError("incomplete source function")
    return result

def predecessor(root):
    if sys.flags.optimize:
        raise RuntimeError("source inverse requires active assertions")
    root = Path(root)
    for path, size, digest in (
        (REFERENCE_PATH, 35582, REFERENCE_SHA256),
        (MEMO_PATH, 29402, MEMO_SHA256),
        (SHA_PATH, 213943, SHA_SHA256),
    ):
        raw = (root / path).read_bytes()
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("predecessor dependency differs: " + path)
    path = root / REFERENCE_PATH
    spec = importlib.util.spec_from_file_location("projection_before_complete_row_source", path)
    if spec is None or spec.loader is None:
        raise ValueError("fixed reference author is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    before, _ = module.generate((root / SHA_PATH).read_bytes())
    exact(before, PREDECESSOR)
    return before

def recover(root, current):
    exact(current, CURRENT)
    before = predecessor(root)
    old = functions(before)
    new = functions(current)
    if len(old) != 36 or len(new) != 45:
        raise ValueError("unexpected complete source population")
    if set(new) != set(old) | set(ADDED_FUNCTIONS):
        raise ValueError("unexpected added source function")
    if [name for name in new if name not in ADDED_FUNCTIONS] != list(old):
        raise ValueError("existing function order changed")
    if tuple(name for name in old if new[name] != old[name]) != CHANGED_FUNCTIONS:
        raise ValueError("source changed beyond the two row parsers")
    return before
