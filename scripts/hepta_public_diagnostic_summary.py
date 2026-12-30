#!/usr/bin/env python3
"""Produce a strict public-only diagnostic manifest. Raw files stay local."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

KINDS = {
    "source": (),
    "rust-policy": ("cargo-shear", "cargo-deny", "cargo-metadata"),
    "bazel-lock": ("bazel-lock-before", "bazel-lock-update", "bazel-lock-after"),
    "python-sdk": ("python-sdk",),
    "python-format": (),
    "integration-preflight": (),
    "integration-conflict": (),
}
STATES = frozenset(("success", "failure", "cancelled", "skipped"))
OID = re.compile(r"[a-f0-9]{40}\Z")
EXIT = re.compile(rb"(?:0|[1-9][0-9]{0,2})\n?\Z")
MAX_REPORT = 64 * 1024 * 1024
MAX_ROWS = 2_000_000


def read_regular(path: Path, limit: int) -> bytes:
    # The caller provides only fixed names. Never follow a file symlink or
    # read an unbounded file, FIFO, or arbitrary path from a report.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > limit:
            raise ValueError("invalid bounded diagnostic input")
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError("oversized diagnostic input")
        return data


def exit_status(path: Path) -> int | None:
    try:
        data = read_regular(path, 4)
        if EXIT.fullmatch(data) is not None and int(data) <= 255:
            return int(data)
    except (OSError, ValueError):
        pass
    return None


def integration_counts(raw: Path, source: str) -> dict:
    unavailable = {"available": False}
    try:
        value = json.loads(read_regular(raw / "integration.json", MAX_REPORT))
        # No original string, path, object ID, conflict blob or archive member
        # is copied. Even unknown fields are ignored instead of serialized.
        if (
            type(value) is not dict
            or value.get("qualification") is not False
            or value.get("source") != source
        ):
            return unavailable
        mergeable = value.get("mergeable")
        if type(mergeable) is not bool:
            return unavailable
        counts = {}
        for key in ("conflicts", "stages", "entries"):
            items = value.get(key)
            if type(items) is not list or len(items) > MAX_ROWS:
                return unavailable
            counts[key + "_count"] = len(items)
        return {"available": True, "mergeable_observed": mergeable, **counts}
    except (OSError, UnicodeError, ValueError, RecursionError):
        return unavailable


def summary(kind: str, source: str, status: str, raw: Path) -> dict:
    if kind not in KINDS or status not in STATES or not OID.fullmatch(source):
        raise ValueError("invalid public summary identity or status")
    # The source commit is the already-public workflow checkout event SHA,
    # not a historical base, target, merge tree, or arbitrary blob identity.
    result = {
        "schema": "hepta.public-diagnostic-summary.v1",
        "kind": kind,
        "source_commit": source,
        "status": status,
        "qualification": False,
    }
    if KINDS[kind]:
        result["exit_codes"] = {
            name: exit_status(raw / (name + ".exit")) for name in KINDS[kind]
        }
    if kind == "integration-conflict":
        result["integration"] = integration_counts(raw, source)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=tuple(KINDS), required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--status", required=True)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = summary(args.kind, args.source, args.status, args.raw)
        # The public stage is a new private directory. A pre-existing output
        # (including a symlink) is a hard refusal, not an overwritten artifact.
        args.output.parent.mkdir(mode=0o700, parents=False, exist_ok=False)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
        return 0
    except (OSError, ValueError, UnicodeError):
        # No exception string: it could contain a path or report content.
        print("public diagnostic summary refused", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
