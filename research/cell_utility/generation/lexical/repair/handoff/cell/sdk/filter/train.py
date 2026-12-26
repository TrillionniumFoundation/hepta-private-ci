"""Rebuild the already registered panels of training candidates before evaluation."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

import numpy as np

from .......data import require
from ..... import fit
from .....factors.model import consensus
from ....train import N
from ...reserve.train import collect
from ...train import check_tables
from ..retain.train import synthetic
from .gate import Gate
from .pricing import prices

HERE = Path(__file__).resolve().parent


def prepare(repo, binary):
    start = wall()
    training, models = collect(repo)
    reserve = json.loads((HERE.parent.parent/"reserve"/"lock.json").read_text())
    require(training == {k: v for k, v in reserve.items() if k != "truth"}, "training lock")
    mid = wall()
    previous = json.loads((HERE.parent/"retain"/"lock.json").read_text())
    x = (np.arange(256)[:, None] & (1 << np.arange(8))) != 0
    d = fit.dictionary(x)
    summary = {}
    for key in ("P3", "R9"):
        group = [models[r, key] for r in range(N)]
        require(check_tables(binary, group) == reserve["truth"][key] and
                synthetic(group) == previous[key], "native and algebra locks")
        stats = Counter()
        for snapshots in group:
            for live in snapshots[:2]:
                gate = Gate(live)
                allowed = [gate.permits_original(live, i, stats) for i in range(256)]
                require(np.array_equal(allowed, consensus(d, ~live) >= 0), "all local choices")
        summary[key] = prices(stats["decisions"], stats["covered"])
    return (summary, dict(training_ns=mid-start, native_and_gate_ns=wall()-mid),
            {k: models[0, k] for k in summary})


if __name__ == "__main__":
    result, timing, _ = prepare(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
