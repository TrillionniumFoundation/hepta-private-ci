"""Verify explicit, reviewed caller-guard successors without granting authority.

Historical rule checks and live successor checks are separate obligations.
The historical source never supplies a live caller or a live guard.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
from pathlib import Path
from typing import Callable

MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_LIVE_FILES = 32


class SuccessorFailure(RuntimeError):
    pass


def _relative(value: object) -> str:
    if not isinstance(value, str):
        raise SuccessorFailure("successor path must be a string")
    path = Path(value)
    if path.is_absolute() or not path.parts or any(
        part in {"", ".", ".."} for part in path.parts
    ) or path.as_posix() != value:
        raise SuccessorFailure("successor path must be canonical and relative")
    return value


def _digest(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise SuccessorFailure("successor requires an exact SHA256")
    return value


def _live_bytes(root: Path, relative: str) -> bytes:
    path = root
    for part in Path(relative).parts[:-1]:
        path = path / part
        if not stat.S_ISDIR(path.lstat().st_mode):
            raise SuccessorFailure("successor parent must be a real directory")
    path = path / Path(relative).name
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise SuccessorFailure("successor must be a single-link regular file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        opened = os.fstat(descriptor)
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise SuccessorFailure("successor file identity changed")
        if opened.st_size > MAX_SOURCE_BYTES:
            raise SuccessorFailure("successor file exceeds its bound")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(MAX_SOURCE_BYTES + 1)
        after = os.fstat(descriptor)
        if len(raw) != opened.st_size or (
            opened.st_dev, opened.st_ino, opened.st_size,
            opened.st_mtime_ns, opened.st_ctime_ns
        ) != (
            after.st_dev, after.st_ino, after.st_size,
            after.st_mtime_ns, after.st_ctime_ns
        ):
            raise SuccessorFailure("successor file changed during read")
        return raw
    finally:
        os.close(descriptor)


def _verify_parent_basis(basis: object, relative: str, text: str) -> None:
    fields = {"kind", "commit", "path", "blob", "sha256", "source", "transformations", "review_sha256"}
    if not isinstance(basis, dict) or set(basis) != fields:
        raise SuccessorFailure("closed frozen-parent basis required")
    if basis["kind"] != "frozen-current-parent" or basis["path"] != relative:
        raise SuccessorFailure("frozen parent belongs to a different live path")
    _relative(relative)
    for key in ("commit", "blob"):
        if not isinstance(basis[key], str) or re.fullmatch(r"[0-9a-f]{40}", basis[key]) is None:
            raise SuccessorFailure("invalid Git parent identity")
    source = basis["source"]
    if not isinstance(source, str):
        raise SuccessorFailure("complete frozen parent text required")
    raw = source.encode("utf-8")
    if len(raw) > MAX_SOURCE_BYTES or hashlib.sha256(raw).hexdigest() != _digest(basis["sha256"]):
        raise SuccessorFailure("frozen parent SHA256 mismatch")
    if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != basis["blob"]:
        raise SuccessorFailure("frozen parent Git blob mismatch")
    _digest(basis["review_sha256"])
    changes = basis["transformations"]
    if not isinstance(changes, list) or len(changes) > 4:
        raise SuccessorFailure("finite parent transformations required")
    rebuilt = text
    for change in reversed(changes):
        if not isinstance(change, dict) or set(change) != {"old", "new"}:
            raise SuccessorFailure("exact parent replacement required")
        old, new = change["old"], change["new"]
        if not isinstance(old, str) or not isinstance(new, str) or not old or not new or rebuilt.count(new) != 1:
            raise SuccessorFailure("ambiguous parent replacement")
        rebuilt = rebuilt.replace(new, old, 1)
    if rebuilt != source:
        raise SuccessorFailure("whole frozen-parent inverse mismatch")


def verify(
    root: Path,
    record: object,
    historical_check: Callable[[str], None],
    live_check: Callable[[dict, str], None],
) -> dict:
    fields = {"schema", "rule_id", "origin", "live", "semantics"}
    if not isinstance(record, dict) or set(record) != fields:
        raise SuccessorFailure("successor record has missing or unknown fields")
    if record["schema"] != "hepta.caller-guard-successor.v1":
        raise SuccessorFailure("unknown successor schema")
    if not isinstance(record["rule_id"], str) or not record["rule_id"]:
        raise SuccessorFailure("successor rule identity is required")
    origin = record["origin"]
    if not isinstance(origin, dict) or set(origin) != {
        "commit", "path", "sha256", "source"
    }:
        raise SuccessorFailure("successor requires complete historical provenance")
    if not isinstance(origin["commit"], str) or re.fullmatch(
        r"[0-9a-f]{40}", origin["commit"]
    ) is None:
        raise SuccessorFailure("successor origin commit is invalid")
    _relative(origin["path"])
    source = origin["source"]
    if not isinstance(source, str):
        raise SuccessorFailure("historical source must be UTF-8 text")
    raw = source.encode("utf-8")
    if len(raw) > MAX_SOURCE_BYTES or hashlib.sha256(raw).hexdigest() != _digest(
        origin["sha256"]
    ):
        raise SuccessorFailure("historical source binding mismatch")
    historical_check(source)
    live = record["live"]
    if not isinstance(live, list) or not 0 < len(live) <= MAX_LIVE_FILES:
        raise SuccessorFailure("successor requires a bounded live binding set")
    paths = set()
    verified = {}
    for item in live:
        if not isinstance(item, dict) or set(item) != {"path", "sha256", "guards"}:
            raise SuccessorFailure("live successor binding has unknown fields")
        relative = _relative(item["path"])
        if relative in paths:
            raise SuccessorFailure("duplicate live successor path")
        paths.add(relative)
        guards = item["guards"]
        if not isinstance(guards, dict) or guards.get("path") != relative:
            raise SuccessorFailure("live successor guards must name their actual file")
        raw = _live_bytes(root, relative)
        if hashlib.sha256(raw).hexdigest() != _digest(item["sha256"]):
            raise SuccessorFailure("live successor drift: " + relative)
        text = raw.decode("utf-8")
        live_check(guards, text)
        verified[relative] = item["sha256"]
    semantics = record["semantics"]
    if not isinstance(semantics, list) or not semantics:
        raise SuccessorFailure("successor requires explicit semantic mappings")
    for item in semantics:
        base = {"original_requirement", "successor_path", "successor_function", "contract"}
        approved = base | {"approval_manifest_sha256", "approval_proof_sha256"}
        parent = base | {"evidence_basis"}
        if not isinstance(item, dict) or set(item) not in (approved, parent):
            raise SuccessorFailure("successor semantic mapping is incomplete")
        if item["successor_path"] not in paths:
            raise SuccessorFailure("semantic mapping is not bound to a live file")
        for name in ("original_requirement", "successor_function", "contract"):
            if not isinstance(item[name], str) or not item[name]:
                raise SuccessorFailure("semantic mapping must be explicit")
        if "evidence_basis" in item:
            _verify_parent_basis(item["evidence_basis"], item["successor_path"], _live_bytes(root, item["successor_path"]).decode("utf-8"))
        else:
            _digest(item["approval_manifest_sha256"])
            _digest(item["approval_proof_sha256"])
    return {
        "rule": record["rule_id"],
        "historical_source_verified": True,
        "live_successors_verified": verified,
        "runtime_authority": False,
    }
