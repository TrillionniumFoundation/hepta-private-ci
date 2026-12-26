"""Prepare the far end of the training list while the first reader goes forward."""

import argparse
import json
import os
from pathlib import Path

import appraise
import resume_range

c = appraise.c


def link_checked(source, target):
    if not target.exists():
        try:
            os.link(source, target)
        except FileExistsError:
            pass
    if source.read_bytes() != target.read_bytes():
        raise ValueError("different cache")


def supplement(home, work, tmp):
    c.get = resume_range.read_range
    tmp.mkdir(mode=0o700, parents=True, exist_ok=True)
    link_checked(home / "record.json", tmp / "record.json")
    order = c.GROUPS["train"]
    for i in reversed(range(1, len(order))):
        n = order[i]
        previous = work / f"speaker{order[i-1]:02d}"
        dest = work / f"speaker{n:02d}"
        if previous.exists():
            print("handoff", n, flush=True)
            break
        if dest.exists():
            if len(list(dest.glob("batch??.npz"))) != 16:
                raise ValueError("unexpected partial destination")
            continue
        print("stage", n, flush=True)
        directory = f"directory{n}.zip.tail"
        if (home / directory).exists():
            link_checked(home / directory, tmp / directory)
        c.members(tmp, n)
        if previous.exists():
            break
        link_checked(tmp / directory, home / directory)
        result = appraise.check(tmp, tmp, n)
        if previous.exists() or dest.exists():
            print("main reader near", n, flush=True)
            break
        # The main reader will recheck this data along with the rest of the cohort.
        dest.mkdir(mode=0o700)
        for k in range(16):
            name = f"batch{k:02d}.npz"
            link_checked(tmp / dest.name / name, dest / name)
        print(json.dumps({"speaker": n, "batch_summary": result}), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("home", "work", "tmp"):
        p.add_argument(name, type=Path)
    os.umask(0o077)
    supplement(**vars(p.parse_args()))
