"""Freeze training and verify the affine criterion on all original and updated inputs."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

import numpy as np

from .......data import require
from ..... import fit
from .....context.adapt import Answers
from .....factors.model import consensus
from ....train import N
from ...reserve.train import collect
from ...train import check_tables
from ..resume.receipt.policy import operations, suffix, Rule
from . import algebra
from .view import advance

HERE = Path(__file__).resolve().parent


def examples():
    for i in range(256):
        bits = tuple(bool(i & (1 << j)) for j in range(8))
        initial = Answers(False, True, False, False, bits)
        planned = operations(fit.hand(bits), initial)
        current = advance(initial, planned[0])
        fresh = operations(fit.hand(current.bits), current)
        require(suffix(fresh, planned[:1], Rule.RECEIPT) == planned[1:],
                "first confirmed transition and exact suffix")
        yield i, fit.encode(current.bits)


def synthetic(group):
    totals, ranks = Counter(), Counter()
    affected = []
    inputs = tuple(examples())
    x = (np.arange(256)[:, None] & (1 << np.arange(8))) != 0
    d = fit.dictionary(x)
    strict = np.array([fit.hand(bits) for bits in x])
    for a, b, joint in group:
        require(np.array_equal(consensus(d, ~joint), strict), "all joint actions")
        for live in (a, b):
            rows = algebra.equations(live)
            r = algebra.rank(rows)
            ranks[str(r)] += 1
            prediction = consensus(d, ~live)
            allowed = prediction >= 0
            require(np.all(prediction[allowed] == strict[allowed])
                    and int(allowed.sum()) == 2**(8-r), "truth and rank coverage")
            one = Counter()
            for before, current in inputs:
                origin, after = map(bool, (allowed[before], allowed[current]))
                label = ("both" if after else "loss") if origin else ("gain" if after else "neither")
                require(label == algebra.crossing(rows, before, current), "two equivalent conditions")
                one[label] += 1
            totals.update(one)
            affected.append(one)
    return dict(endpoints=len(affected), ranks=dict(ranks),
                any_loss=sum(int(x["loss"] > 0) for x in affected),
                any_gain=sum(int(x["gain"] > 0) for x in affected),
                **{k: totals[k] for k in ("both", "gain", "loss", "neither")})


def prepare(repo, binary):
    start = wall()
    train, models = collect(repo)
    old = json.loads((HERE.parent.parent/"reserve"/"lock.json").read_text())
    require(train == {k: v for k, v in old.items() if k != "truth"}, "same training and inputs")
    mid = wall()
    summary = {}
    for key in ("P3", "R9"):
        group = [models[r, key] for r in range(N)]
        require(check_tables(binary, group) == old["truth"][key], "native replay")
        summary[key] = synthetic(group)
    end = wall()
    return (summary, dict(training_ns=mid-start, synthetic_and_native_ns=end-mid),
            {k: models[0, k] for k in summary})


if __name__ == "__main__":
    result, timing, _ = prepare(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, sort_keys=True, indent=2), file=sys.stderr)
    fit.emit(result)
