"""Read every unique referenced blob of a frozen all-heads tree inventory.

Run Git rev-list --objects --all --missing=print-info (with lazy fetch off)
in the same bare shallow blob:none snapshot used for inventory.py. No code
from the retrieved blobs is executed or checked out. Each temporary bare
repository is thrown away after its object receipts have been verified.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

REPOSITORY = "https://github.com/TrillionniumFoundation/hepta-private-ci.git"
KEYS = (
    b"ndu",
    b"neural differential utility",
    b"hcsn",
    b"qvi",
    b"feedback_generation",
    b"joint_entropic",
    b"portfolio",
    b"multimodal",
    b"encoder",
    b"decoder",
    b"learning_iteration",
    b"hia-asm",
    b"agentd",
    b"merton",
    b"recurs",
)
FOCUS = (
    b"experiments/multimodal_output_portfolio/",
    b"codex-rs/hepta-ndu/",
    b"codex-rs/hepta-neuron/",
    b"codex-rs/hepta-agentd/",
    b"codex-rs/hepta-bellman-operator/",
)
TOTAL = 323667


def identifiers(index):
    priority = {}
    with index.open("rb") as stream:
        for line in stream:
            if line.startswith(b"?"):
                if not re.fullmatch(rb"\?[0-9a-f]{40} path=.+ type=blob\n", line):
                    raise ValueError("unrecognized inventory row")
                oid = line[1:41]
                path = line[47:-11]
                if oid in priority:
                    raise ValueError("duplicate blob ID")
                priority[oid] = (
                    0
                    if path.startswith(FOCUS)
                    else (
                        1
                        if path.endswith((b".rs", b".hia", b".md", b".py", b".tex"))
                        else 2
                    )
                )
    if len(priority) != TOTAL:
        raise ValueError("different frozen inventory")
    return sorted(priority, key=lambda oid: (priority[oid], oid))


def inspect(proc, oid):
    proc.stdin.write(oid + b"\n")
    proc.stdin.flush()
    got, kind, size = proc.stdout.readline().split()
    if oid != got or kind != b"blob":
        raise ValueError("unexpected git object")
    sha = hashlib.sha1(b"blob " + size + b"\0")
    sha256 = hashlib.sha256()
    left = int(size)
    text = True
    flags = 0
    suffix = b""
    while left:
        piece = proc.stdout.read(min(left, 1024 * 1024))
        if not piece:
            raise ValueError("truncated bytes")
        left -= len(piece)
        sha.update(piece)
        sha256.update(piece)
        text = text and b"\0" not in piece
        if text:
            lower = suffix + piece.lower()
            for j, k in enumerate(KEYS):
                if not flags & (1 << j) and k in lower:
                    flags |= 1 << j
            suffix = lower[-64:]
    if sha.hexdigest().encode() != oid or proc.stdout.read(1) != b"\n":
        raise ValueError("wrong object ID or terminator")
    return [oid.decode(), int(size), sha256.hexdigest(), flags if text else -1]


def scan(directory, ids):
    git = ["git", "-C", str(directory)]
    with subprocess.Popen(
        git + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as p:
        results = [inspect(p, oid) for oid in ids]
        p.stdin.close()
    if p.returncode:
        raise ValueError("failed cat-file")
    return results


def fetch(local, ids, depth=0):
    with tempfile.TemporaryDirectory(dir=local) as tmp:
        subprocess.run(["git", "init", "--bare", "-q", tmp], check=True)
        result = subprocess.run(
            [
                "git",
                "-C",
                tmp,
                "fetch",
                "--no-tags",
                "--no-write-fetch-head",
                "--no-auto-maintenance",
                "--recurse-submodules=no",
                "--refetch",
                REPOSITORY,
                "--stdin",
            ],
            check=False,
            input=b"\n".join(ids) + b"\n",
        )
        if not result.returncode:
            return scan(tmp, ids)
    if len(ids) < 2 or depth >= 5:
        raise RuntimeError("unable to retrieve a requested group")
    m = len(ids) // 2
    time.sleep(3)
    return fetch(local, ids[:m], depth + 1) + fetch(local, ids[m:], depth + 1)


def manifest(ids, folder, size, workers, rank, summarize):
    paths = []
    for batch, start in enumerate(range(0, len(ids), size)):
        group = ids[start : start + size]
        path = folder / f"part-{batch:05d}.json"
        paths.append((path, group))
        if summarize or batch % workers != rank:
            continue
        if not path.exists():
            begin = time.perf_counter()
            rows = fetch(folder, group)
            with path.open("x") as out:
                print(json.dumps(rows, separators=(",", ":")), file=out)
            print(
                batch,
                len(rows),
                sum(r[1] for r in rows),
                round(time.perf_counter() - begin, 2),
                flush=True,
            )
        else:
            rows = json.loads(path.read_bytes())
        if [r[0].encode() for r in rows] != group:
            raise ValueError("mismatched part")
    if not summarize:
        return
    total = count = binary = 0
    singles = {k.decode(): 0 for k in KEYS}
    intersections = {
        "ndu+portfolio": 0,
        "hcsn+portfolio": 0,
        "encoder+decoder+portfolio": 0,
        "learning_iteration+portfolio": 0,
        "hia-asm+portfolio": 0,
    }
    h = hashlib.sha256()
    rows = []
    for path, group in paths:
        part = json.loads(path.read_bytes())
        if [r[0].encode() for r in part] != group:
            raise ValueError("mismatched part")
        rows.extend(part)
    for oid, n, digest, flags in sorted(rows):
        count += 1
        total += n
        h.update(f"{oid} {n} {digest} {flags}\n".encode())
        if flags < 0:
            binary += 1
            continue
        found = {k.decode() for j, k in enumerate(KEYS) if flags & (1 << j)}
        for k in found:
            singles[k] += 1
        for k in intersections:
            intersections[k] += int(found.issuperset(k.split("+")))
    if count != TOTAL:
        raise ValueError("partial audit")
    print(
        json.dumps(
            {
                "unique_blobs": count,
                "total_bytes": total,
                "nul_containing": binary,
                "ledger_sha256": h.hexdigest(),
                "ascii_substrings": singles,
                "cooccurrences": intersections,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--batch-size", type=int, default=1024)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--rank", type=int, default=0)
    p.add_argument("--summary", action="store_true")
    args = p.parse_args()
    if not 0 <= args.rank < args.workers or not 1 <= args.batch_size <= 2048:
        raise ValueError("invalid configuration")
    os.umask(0o077)
    args.folder.mkdir(exist_ok=True)
    manifest(
        identifiers(args.index),
        args.folder,
        args.batch_size,
        args.workers,
        args.rank,
        args.summary,
    )
