"""Audit and decode the previously unused script with the frozen time grid."""

import argparse
import hashlib
import importlib.util
import itertools
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import segments
from select_rule import sha
from source import EMOTIONS, REV, fetch

HERE = Path(__file__).resolve().parent


def decoder():
    spec = importlib.util.spec_from_file_location("ieo_material", segments.__file__)
    unit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(unit)
    unit.SLOTS = 21
    unit.SCRIPTS = {"IEO": b"It's eleven o'clock"}
    return unit


DECODER = decoder()


def catalog(repo):
    git = ["git", "--no-lazy-fetch", "--git-dir", str(repo)]
    lines = (
        subprocess.check_output([*git, "ls-tree", "-r", REV, "VideoFlash"])
        .decode()
        .splitlines()
    )
    names = {}
    for line in lines:
        mode, kind, oid, path = line.split(maxsplit=3)
        row = path.split("/")[-1]
        if "_IEO_" not in row:
            continue
        if (
            mode != "100644"
            or kind != "blob"
            or row in names
            or path != "VideoFlash/" + row
        ):
            raise ValueError("foreign entry")
        names[row] = oid
    expected = {
        f"{i}_IEO_{a}_{s}.flv"
        for i in range(1001, 1092)
        for a in EMOTIONS
        for s in (("XX",) if a == "NEU" else ("LO", "MD", "HI"))
    }
    if set(names) != expected or len(names) != 1456:
        raise ValueError("source list")
    raw = subprocess.check_output(
        [*git, "cat-file", "--batch"],
        input="".join(t + "\n" for t in names.values()).encode(),
    )
    stream = iter(raw.splitlines(keepends=True))
    out = {}
    for name, oid in names.items():
        ref, kind, n = next(stream).split()
        payload = b"".join(itertools.islice(stream, 3))
        if (
            ref.decode() != oid
            or kind != b"blob"
            or len(payload) != int(n)
            or next(stream) != b"\n"
            or hashlib.sha1(b"blob " + n + b"\0" + payload).hexdigest() != oid
        ):
            raise ValueError("bad pointer")
        m = re.fullmatch(
            rb"version https://git-lfs.github.com/spec/v1\noid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n",
            payload,
        )
        if not m:
            raise ValueError("pointer format")
        out[name] = m[1].decode(), int(m[2])
    if next(stream, None) is not None or len({v[0] for v in out.values()}) != len(out):
        raise ValueError("duplicate media")
    return out


def cache(root):
    names = [Path(__file__), HERE / "MATERIAL_ZH.md", Path(segments.__file__)]
    return root / hashlib.sha256("".join(map(sha, names)).encode()).hexdigest()


def blocks(bank):
    return {
        i: {k: bank[k] for k in sorted(bank) if k.startswith(f"{i}_")}
        for i in range(1001, 1092)
    }


def read(root, bank, stage):
    batch = blocks(bank)
    loc = cache(root)
    for i in DECODER.GROUP[stage]:
        with np.load(loc / f"{i}.npz", allow_pickle=False) as f:
            if f["id"].tolist() != [p[0] for p in batch[i].values()]:
                raise ValueError("mixed roster")
    data, meta = DECODER.load(loc, stage)
    if data["script"].any():
        raise ValueError("foreign script")
    return {k: v for k, v in data.items() if k in ("actor", "frames", "wav")}, meta


def prepare(repo, root):
    bank = catalog(repo)
    roster = blocks(bank)
    dest = root / "sources"
    files = cache(root)
    for path in (dest, files):
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    result = {
        "count": len(bank),
        "bytes": sum(v[1] for v in bank.values()),
        "cache": files.name,
        "commit": REV,
        "roster": hashlib.sha256(json.dumps(bank, sort_keys=True).encode()).hexdigest(),
    }
    print(result, flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, records in roster.items():
            jobs = [
                pool.submit(fetch, dest, name, ref) for name, ref in records.items()
            ]
            for job in jobs:
                job.result()
            if not DECODER.extract((i, records, dest, files)):
                raise ValueError("missing records")
            if i % 5 == 0:
                print("verified", i - 1000, flush=True)
    for stage in ("train", "validation", "final"):
        _, meta = read(root, bank, stage)
        result[stage] = meta
        print(stage, meta, flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "root", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    info = prepare(a.repo, a.root)
    with a.out.open("x") as f:
        print(json.dumps(info, indent=2, sort_keys=True, allow_nan=False), file=f)
