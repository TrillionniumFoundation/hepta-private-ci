"""Extend the sign-specific certified range with the unchanged polygon checker."""

from pathlib import Path
import sys
import json
import numpy as np
from phase_polygon import make, bound
from phase_cross import sample, sha

SPECS = [
    (168, 4, 870, 880),
    (156, 4, -910, -890),
    (196, 4, 880, 885),
    (188, 4, -920, -910),
]


def extend(folder, dest):
    seed = 44123
    known = json.loads(Path("phase_polygon.json").read_text())
    assert all(sha(k) == v for k, v in known["sources"].items())
    sources = {
        p: sha(p)
        for p in [
            "phase_border.py",
            "phase_polygon.json",
            "phase_cross.py",
            "phase_limits.json",
        ]
    }
    fixed = dict(sources=sources, seed=seed)
    record = (
        json.loads(dest.read_text()) if dest.exists() else dict(**fixed, results=[])
    )
    assert all(record[k] == v for k, v in fixed.items())
    for j, spec in enumerate(SPECS):
        if j < len(record["results"]):
            continue
        h = make(folder, *spec)
        cert = bound(*spec, h, folder / "vertices")
        test = sample(*spec, h, cert, np.random.default_rng(seed + j))
        record["results"].append(dict(certificate=cert, sample=test))
        tmp = dest.with_suffix(".incomplete")
        tmp.write_text(json.dumps(record, indent=1, allow_nan=False) + "\n")
        tmp.replace(dest)
        print(spec, cert["pressure"], test, flush=True)


if __name__ == "__main__":
    extend(*map(Path, sys.argv[1:]))
