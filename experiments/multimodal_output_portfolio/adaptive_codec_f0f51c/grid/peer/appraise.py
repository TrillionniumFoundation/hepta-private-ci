"""Independent GRID media and standardization checks for an evaluation-only worker."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np

import catalogue as c
import extract_grid as x
import roster_grid as rg


def check(home, work, n, groups=None):
    seen = set()
    summary = []
    values = c.selected(home, n)
    for i, group in enumerate(values):
        if groups is not None and i not in groups:
            continue
        count = x.process(home, work, n, i, group)
        if count != 8:
            raise ValueError("missing or failed clip")
        with np.load(
            work / f"speaker{n:02d}" / f"batch{i:02d}.npz", allow_pickle=False
        ) as item:
            if item["version"].item() != x.code():
                raise ValueError("changed source")
            pay = {
                k: hashlib.sha256(item[k].tobytes()).hexdigest()
                for k in ("sha", "names", "crc", "frames", "wav")
            }
            seen.update(item["sha"].tolist())
            summary.append([i, pay])
    if len(seen) != 8 * len(summary):
        raise ValueError("duplicate")
    return hashlib.sha256(json.dumps(summary, sort_keys=True).encode()).hexdigest()


def main(home, work, stage):
    os.umask(0o077)
    work.mkdir(exist_ok=True, mode=0o700)
    if stage == "parity":
        print(
            json.dumps(
                {"parity": check(home, work, 3, [0, 3, 9, 15]), "code": x.code()}
            ),
            flush=True,
        )
        return
    if stage not in ("dev", "final"):
        raise ValueError("evaluation worker")
    selected = c.GROUPS[stage]
    for n in selected:
        result = check(home, work, n)
        print(n, result, flush=True)
    _, info, seen = rg.roster(home, work, selected)
    if len(seen) != len(selected) * 128:
        raise ValueError("uncovered")
    with (work / f"{stage}_check.json").open("x") as f:
        print(json.dumps(info, sort_keys=True), file=f)
    print(json.dumps(info, sort_keys=True), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("home", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("stage", choices=("parity", "dev", "final"))
    main(**vars(p.parse_args()))
