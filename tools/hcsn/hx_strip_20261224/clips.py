"""Build an actor-exclusive CREMA-D experiment from original repository LFS pointers."""

from concurrent.futures import ThreadPoolExecutor
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import sys

COMMIT = "1658cd342dff90010aa843eaeebd53610a08b1dc"
LABELS = "ANG DIS FEA HAP NEU SAD".split()
SCRIPTS = "DFA IOM ITH ITS IWL IWW TAI TSI".split()
NEW = "WSI"
KNOWN2 = "DFA IOM IWL IWW TAI TSI".split()
NOVEL2 = ["MTI", "TIE"]


def assignments():
    actors = [v for v in range(1001, 1092) if v not in (1008, 1019, 1076)]
    random.Random(1224).shuffle(actors)
    rows = []
    for i, actor in enumerate(actors[:80]):
        split = "train" if i < 56 else "valid" if i < 64 else "test"
        for j in (0, 1, 3):
            script = SCRIPTS[(i + j) % 8]
            rows.extend((split, actor, script, y) for y in LABELS)
        if split == "test":
            rows.extend(("transfer", actor, NEW, y) for y in LABELS)
    return rows


def additional():
    left = sorted(set(range(1001, 1092)) - {u for _, u, _, _ in assignments()})
    if len(left) != 11:
        raise ValueError("additional actor partition")
    return [
        ("test" if s in KNOWN2 else "transfer", u, s, k)
        for u in left
        for s in KNOWN2 + NOVEL2
        for k in LABELS
    ]


def intensities():
    test = sorted({i for group, i, _, _ in assignments() + additional() if group == "test"})
    if len(test) != 27 or 1064 in test:
        raise ValueError("unexpected intensity cohort")
    return [(i, y, t) for i in test for y in LABELS if y != "NEU" for t in ("LO", "MD", "HI")]


def pointers(repo, *, followup=False, intensity=False):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    if git("rev-parse", "HEAD").strip().decode() != COMMIT:
        raise ValueError("unexpected CREMA-D revision")
    ids = {}
    for record in git("ls-tree", "-r", "-z", "HEAD", "VideoFlash").split(b"\0")[:-1]:
        meta, name = record.split(b"\t", 1)
        ids[Path(name.decode()).name] = meta.split()[2]
    if intensity:
        if followup:
            raise ValueError("choose one panel")
        names = [f"{i}_IEO_{y}_{t}.flv" for i, y, t in intensities()]
    else:
        rows = additional() if followup else assignments()
        names = [f"{actor}_{s}_{y}_XX.flv" for _, actor, s, y in rows]
    if len(names) != len(set(names)):
        raise ValueError("duplicate source")
    import io

    b = io.BytesIO(
        subprocess.check_output(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            input=b"".join(ids[name] + b"\n" for name in names),
        )
    )
    result = {}
    for name in names:
        oid, kind, n = b.readline().split()
        if oid != ids[name] or kind != b"blob" or int(n) > 400:
            raise ArithmeticError("not an LFS pointer")
        magic, key, count = b.read(int(n)).decode().splitlines()
        if b.read(1) != b"\n" or magic != "version https://git-lfs.github.com/spec/v1":
            raise ArithmeticError("pointer format")
        result[name] = (key.split(":")[1], int(count.split()[1]))
    return result


def verify(file, pair):
    return (
        file.exists()
        and file.stat().st_size == pair[1]
        and sha256(file.read_bytes()).hexdigest() == pair[0]
    )


def acquire(followup=False, intensity=False):
    root = Path(os.environ["AV_CACHE"]) / "files"
    root.mkdir(parents=True, exist_ok=True)
    index = pointers(os.environ["CREMA"], followup=followup, intensity=intensity)

    def download(name):
        dest = root / name
        if verify(dest, index[name]):
            return True
        tmp = dest.with_suffix(".partial")
        base = "https://media.githubusercontent.com/media/CheyneyComputerScience/CREMA-D"
        for rev in [COMMIT, "master"]:
            command = [
                "curl",
                "--silent",
                "--fail",
                "--location",
                "--retry",
                "1",
                "--max-time",
                "40",
                "--max-filesize",
                str(index[name][1] + 1),
                f"{base}/{rev}/VideoFlash/{name}",
                "-o",
                str(tmp),
            ]
            if subprocess.run(command).returncode == 0 and verify(tmp, index[name]):
                tmp.replace(dest)
                return True
        tmp.unlink(missing_ok=True)
        return False

    fail = []
    with ThreadPoolExecutor(max_workers=7) as workers:
        for i, (name, success) in enumerate(zip(index, workers.map(download, index)), 1):
            if not success:
                fail.append(name)
            if i % 100 == 0:
                print(i, "checked", len(fail), "unresolved", file=sys.stderr, flush=True)
    print(json.dumps(dict(files=len(index), bytes=sum(v[1] for v in index.values()), failed=fail)))
    if fail:
        raise RuntimeError("incomplete panel")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--followup", action="store_true")
    parser.add_argument("--intensity", action="store_true")
    args = parser.parse_args()
    acquire(args.followup, args.intensity)
