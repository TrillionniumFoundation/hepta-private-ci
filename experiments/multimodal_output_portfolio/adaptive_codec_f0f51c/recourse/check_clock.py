"""Prefix-equivalence checks using only the earlier development material."""

import argparse
import os
from pathlib import Path

import numpy as np
import segments
from select_rule import save, sha
from source import manifest, verify

from screen import DECODE, HERE, SLOTS, cache


def check(repo, old):
    table = manifest(repo)
    checked = 0
    available = 0
    for filename, record in sorted(table.items()):
        if int(filename[:4]) > 1006:
            continue
        data = (old / filename).read_bytes()
        verify(data, record)
        try:
            ref = segments.decode(data)
        except segments.Unusable:
            ref = None
        try:
            early = DECODE.decode(data)
        except segments.Unusable:
            if ref is not None:
                raise ArithmeticError("eligible long version lost")
            continue
        available += 1
        if ref is None:
            continue
        for a, b in zip(ref[:3], early[:3], strict=True):
            np.testing.assert_array_equal(a[:SLOTS], b)
        if ref[3] != early[3] or ref[4] < early[4]:
            raise ArithmeticError("audio rate or clock")
        checked += 1
    if checked == 0 or segments.SLOTS != 25 or DECODE.SLOTS != SLOTS:
        raise ArithmeticError("missing controls")
    return {
        "prefix_pairs": checked,
        "early_usable": available,
        "frames_verified": checked * SLOTS,
        "samples_verified": checked * SLOTS * 800,
        "decoder": cache(old).name,
        "test": sha(HERE / "check_clock.py"),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for n in ("repo", "old", "out"):
        p.add_argument(n, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    result = check(a.repo, a.old)
    print(result, flush=True)
    save(a.out, result)
