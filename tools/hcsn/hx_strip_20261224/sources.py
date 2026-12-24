"""Supplement the main scan with unique HCSN source blobs across fetched tips."""

import collections
from functools import cache
import hashlib
import json
from pathlib import PurePosixPath
import re
import subprocess
import sys

from inventory import MATCH, git

EXT = set(
    ".cpp .c .h .cc .py .rs .cu .hepta .hiaasm .md .sh .toml .yml .pyx .js .hia .hpp .bazel .bzl .cuh .txt .patch .diff".split()
)
TERMS = {
    "smooth_pasting": "smooth[- ]pasting|光滑拼接|光滑粘贴",
    "remaining_term": "outstanding debt|存量债|债务组合|期限组合|债损组合|remaining maturit",
    "renewal_reset": "renewal|reset|不应期|重置",
    "editing": "weight[- ]space|weight[- ]edit|直接编辑|权重编辑|closed[- ]form write",
    "pd01": "HCSNPD01",
    "q001": "HCSNQ001",
}


def collect(refs, manifest_only):
    p = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def read(oid, kind):
        p.stdin.write(oid + b"\n")
        p.stdin.flush()
        info = p.stdout.readline().split()
        if len(info) != 3 or info[:2] != [oid, kind]:
            raise RuntimeError("missing object, prefetch the source manifest first")
        raw = p.stdout.read(int(info[2]))
        if (
            p.stdout.read(1) != b"\n"
            or hashlib.sha1(kind + b" " + info[2] + b"\0" + raw).hexdigest().encode() != oid
        ):
            raise ValueError("object identity")
        return raw

    selected = collections.defaultdict(set)

    @cache
    def visit(tree, hit):
        data = read(tree, b"tree")
        pos = 0
        while pos < len(data):
            end = data.index(b"\0", pos)
            mode, name = data[pos:end].split(b" ", 1)
            oid = data[end + 1 : end + 21].hex().encode()
            pos = end + 21
            relevant = hit or bool(MATCH.search(name))
            if mode == b"40000":
                visit(oid, relevant)
            elif mode != b"160000" and relevant:
                suffix = PurePosixPath(name.decode()).suffix.lower()
                if suffix in EXT:
                    selected[oid].add(suffix)

    raw = git("for-each-ref", "--format=%(objectname) %(tree) %(refname)", refs)
    for tip in raw.splitlines():
        visit(tip.split()[1], False)
    if manifest_only:
        print("\n".join(oid.decode() for oid in sorted(selected)))
    else:
        terms = {k: re.compile(v, re.I) for k, v in TERMS.items()}
        size, digest = 0, hashlib.sha256()
        counts, suffixes = collections.Counter(), collections.Counter()
        for oid in sorted(selected):
            data = read(oid, b"blob")
            size += len(data)
            digest.update(oid + b"\0" + hashlib.sha256(data).digest())
            suffixes.update(selected[oid])
            decoded = data.decode(errors="replace")
            for k, pattern in terms.items():
                counts[k] += bool(pattern.search(decoded))
        print(
            json.dumps(
                dict(
                    tip_manifest_sha256=hashlib.sha256(raw).hexdigest(),
                    distinct_blobs=len(selected),
                    total_bytes=size,
                    index_sha256=digest.hexdigest(),
                    mentions=counts,
                    extensions=suffixes,
                ),
                indent=2,
                sort_keys=True,
            )
        )
    p.stdin.close()
    if p.wait():
        raise RuntimeError("git object read")


if __name__ == "__main__":
    collect(sys.argv[1], "--manifest" in sys.argv)
