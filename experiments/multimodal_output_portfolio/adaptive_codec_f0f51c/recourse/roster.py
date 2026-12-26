"""Verify original VideoFlash material against the frozen source tree, without rewriting it."""

import argparse
import concurrent.futures
import hashlib
import itertools
import os
import re
import subprocess
from pathlib import Path

from source import EMOTIONS, REV, fetch

TEXT = {
    "DFA": "Don't forget a jacket",
    "IOM": "I'm on my way to the meeting",
    "ITS": "I think I've seen this before",
    "IWL": "I would like a new alarm clock",
    "IWW": "I wonder what this is about",
    "MTI": "Maybe tomorrow it will be cold",
    "TAI": "The airplane is almost full",
    "TIE": "That is exactly what happened",
    "TSI": "The surface is slick",
}
PEOPLE = range(1001, 1092)
MISSING = {
    "1002_TIE_NEU_XX.flv",
    "1076_ITS_NEU_XX.flv",
    *(f"1009_MTI_{x}_XX.flv" for x in EMOTIONS),
}


def manifest(repo):
    git = ["git", "--no-lazy-fetch", "--git-dir", str(repo)]
    rows = subprocess.check_output([*git, "ls-tree", "-r", REV, "VideoFlash"])
    expected = {
        f"{i}_{s}_{e}_XX.flv" for i, s, e in itertools.product(PEOPLE, TEXT, EMOTIONS)
    } - MISSING
    index = {}
    for line in rows.decode().splitlines():
        mode, kind, oid, path = line.split(maxsplit=3)
        name = path.split("/")[-1]
        if name.split("_")[1] not in TEXT:
            continue
        if mode != "100644" or kind != "blob" or name in index:
            raise ValueError("bad pointer entry")
        index[name] = oid
    if set(index) != expected or len(expected) != 4906:
        raise ValueError("different source set")
    proc = subprocess.run(
        [*git, "cat-file", "--batch"],
        input="".join(f"{h}\n" for h in index.values()).encode(),
        capture_output=True,
        check=True,
    )
    lines = iter(proc.stdout.splitlines(keepends=True))
    records = {}
    for name, oid in index.items():
        h, typ, n = next(lines).split()
        body = next(lines) + next(lines) + next(lines)
        if (h.decode(), typ, int(n), next(lines)) != (
            oid,
            b"blob",
            len(body),
            b"\n",
        ) or hashlib.sha1(b"blob " + n + b"\0" + body).hexdigest() != oid:
            raise ValueError("changed pointer")
        m = re.fullmatch(
            rb"version https://git-lfs.github.com/spec/v1\noid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n",
            body,
        )
        if not m:
            raise ValueError("wrong format")
        records[name] = (m[1].decode(), int(m[2]))
    if next(lines, None) is not None or len({d for d, n in records.values()}) != len(
        records
    ):
        raise ValueError("duplicate source or extra rows")
    return records


def populate(repo, directory, workers):
    if workers not in range(1, 9):
        raise ValueError("concurrency")
    directory.mkdir(mode=0o700, exist_ok=True)
    bank = manifest(repo)
    count = sum(v[1] for v in bank.values())
    print("roster", len(bank), count, flush=True)
    bad = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(fetch, directory, k, v): k for k, v in bank.items()}
        for i, f in enumerate(concurrent.futures.as_completed(jobs), 1):
            try:
                f.result()
            except (OSError, ValueError) as exc:
                bad.append((jobs[f], type(exc).__name__, getattr(exc, "code", None)))
            if i % 100 == 0 or i == len(bank):
                print(i, len(bad), flush=True)
    if bad:
        raise ValueError(f"unavailable source materials {bad[:4]}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo", type=Path)
    p.add_argument("directory", type=Path)
    p.add_argument("--workers", type=int, default=6)
    os.umask(0o077)
    populate(**vars(p.parse_args()))
