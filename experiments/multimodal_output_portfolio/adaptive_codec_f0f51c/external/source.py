"""Read a public CREMA-D speech subset by exact commit, media size and Git LFS digest."""

import argparse
import concurrent.futures
import hashlib
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

REV = "1658cd342dff90010aa843eaeebd53610a08b1dc"
BASE = (
    "https://media.githubusercontent.com/media/CheyneyComputerScience/CREMA-D/"
    + REV
    + "/VideoFlash/"
)
SCRIPTS = {
    "ITH": b"I think I have a doctor's appointment",
    "WSI": b"We'll stop in a couple of minutes",
}
EMOTIONS = ("ANG", "DIS", "FEA", "HAP", "NEU", "SAD")


def manifest(repo):
    base = ["git", "--no-lazy-fetch", "--git-dir", str(repo)]
    rows = subprocess.check_output([*base, "ls-tree", "-r", REV, "VideoFlash"])
    bank = {}
    with subprocess.Popen(
        [*base, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as git:
        for row in rows.decode().splitlines():
            mode, kind, oid, path = row.split(maxsplit=3)
            if not re.fullmatch(
                r"VideoFlash/10[0-9]{2}_(ITH|WSI)_[A-Z]{3}_XX\.flv", path
            ):
                continue
            filename = path.split("/")[-1]
            if mode != "100644" or kind != "blob" or filename in bank:
                raise ValueError("unexpected entry")
            git.stdin.write((oid + "\n").encode())
            git.stdin.flush()
            actual, typ, n = git.stdout.readline().split()
            if actual.decode() != oid or typ != b"blob" or int(n) > 512:
                raise ValueError("pointer")
            body = git.stdout.read(int(n))
            if (
                git.stdout.read(1) != b"\n"
                or hashlib.sha1(b"blob " + n + b"\0" + body).hexdigest() != oid
            ):
                raise ValueError("identity")
            match = re.fullmatch(
                rb"version https://git-lfs.github.com/spec/v1\noid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n",
                body,
            )
            if not match:
                raise ValueError("unexpected LFS format")
            bank[filename] = (match[1].decode(), int(match[2]))
        git.stdin.close()
    if git.returncode:
        raise RuntimeError("git failed")
    present = {
        f"{speaker}_{sentence}_{category}_XX.flv"
        for speaker in range(1001, 1092)
        for sentence in SCRIPTS
        for category in EMOTIONS
        if (speaker, sentence) not in ((1008, "WSI"), (1019, "ITH"))
    }
    if set(bank) != present:
        raise ValueError("unexpected language panel")
    return bank


def verify(body, record):
    if len(body) != record[1] or hashlib.sha256(body).hexdigest() != record[0]:
        raise ValueError("wrong media content")


def fetch(dest, filename, record):
    private = dest / filename
    if private.exists():
        verify(private.read_bytes(), record)
        return False
    for attempt in range(5):
        try:
            req = urllib.request.Request(
                BASE + filename, headers={"Accept-Encoding": "identity"}
            )
            with urllib.request.urlopen(req, timeout=75) as r:
                if r.status != 200:
                    raise ValueError("not a regular response")
                data = r.read(record[1] + 1)
            if len(data) != record[1]:
                raise OSError("incomplete")
            verify(data, record)
            with private.open("xb") as f:
                f.write(data)
            return True
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 4:
                raise
            time.sleep(max(2**attempt, int(e.headers.get("Retry-After", "6"))))
        except (TimeoutError, OSError):
            if attempt == 4:
                raise
            time.sleep(2**attempt)
    raise OSError("no valid reply")


def populate(repo, dest, workers):
    if workers not in range(1, 9):
        raise ValueError("simultaneous downloads")
    bank = manifest(repo)
    print(
        len(bank), len(set(bank.values())), sum(v[1] for v in bank.values()), flush=True
    )
    dest.mkdir(mode=0o700, exist_ok=True)
    bad = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {
            pool.submit(fetch, dest, name, record): name
            for name, record in bank.items()
        }
        for i, job in enumerate(concurrent.futures.as_completed(jobs), 1):
            try:
                job.result()
            except (ValueError, TimeoutError, OSError) as e:
                bad.append((jobs[job], type(e).__name__, getattr(e, "code", None)))
            if i % 24 == 0:
                print(i, len(bad), flush=True)
    if bad:
        raise ValueError(f"unavailable speech entries {bad[:8]}")
    print("all verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    os.umask(0o077)
    populate(args.repo, args.dest, args.workers)
