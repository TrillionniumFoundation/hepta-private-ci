"""Initialize and select a packed representation with the same predeclared inner split."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

from .. import clinc as c
from ..hidden_kernel import calibrate as parent, kernel as k, study as locked
from ..hidden_stream import harness
from . import codec as q

HERE = Path(__file__).parent
FILES = ("PLAN.md", "__init__.py", "codec.py", "calibrate.py", "test_codec.py",
         "../hidden_kernel/freeze.json", "../hidden_kernel/study.py",
         "../hidden_kernel/results.json", "../hidden_stream/results.json")


def sources():
    return {f: c.digest((HERE/f).read_bytes()) for f in FILES}


def source_config():
    raw = (HERE/"../hidden_kernel/freeze.json").read_bytes()
    if c.digest(raw) != locked.LOCK:
        raise ValueError("upstream lock drift")
    frozen = json.loads(raw)
    rules = parent.options(frozen)
    if any(rules[a]["rule"] != "task" for a in ("unit", "unit_nys")):
        raise ValueError("wrong task weights")
    if rules["unit"]["ridge"] != 10. or rules["unit_nys"]["ridge"] != .1:
        raise ValueError("wrong regularization")
    return frozen["input"], rules["unit_nys"]["sigma2"]


def candidate(cfg, dictionary, x, label, count, holdout):
    start = perf_counter_ns()
    mapping = q.Map.restore(cfg, dictionary)
    sums = q.Sum(cfg)
    for t, n in enumerate(count):
        z = mapping.transform(x[~holdout & (label == t)])
        # Calibrate using the same predeclared weights as the FP64 parent.
        sums.update(t, (q.encode(z, t, cfg), int(n)))
    b = sums.solve()
    z = mapping.transform(x[holdout])
    pred = (z @ b).argmax(axis=1)
    fraction = np.mean([(pred[label[holdout] == t] == t).mean() for t in range(10)])
    return dict(m=cfg.m, bits=cfg.bits, bytes=cfg.budget(), macro=float(fraction),
                runtime_ms=parent.duration(start))


def choose(rows):
    if [(v["m"], v["bits"]) for v in rows] != list(q.CANDIDATES):
        raise ValueError("missing candidates")
    if any(not 0 <= r["macro"] <= 1 or r["bytes"] >= q.LIMIT
           or r["bytes"] != q.Config(r["m"], r["bits"], 1., .1).budget() for r in rows):
        raise ValueError("invalid budget")
    return max(range(len(rows)), key=lambda i: (rows[i]["macro"], -rows[i]["bytes"], -rows[i]["m"]))


def calibrate(repo):
    start = perf_counter_ns()
    lock, sigma = source_config()
    data = harness.Data(repo)
    begin = perf_counter_ns()
    u, x, labels, count, heldout, identity = parent.initial(data)
    if identity != lock:
        raise ValueError("different calibration split")
    split_ms = parent.duration(begin)
    dictionary, geometry, rows = {}, {}, []
    for m, bits in q.CANDIDATES:
        if m not in dictionary:
            mark = perf_counter_ns()
            dictionary[m] = q.center_packet(k.dictionary(u, m))
            geometry[str(m)] = dict(ms=parent.duration(mark), digest=c.digest(dictionary[m]))
        cfg = q.Config(m, bits, sigma, .1)
        rows.append(candidate(cfg, dictionary[m], x, labels, count, heldout))
    winner = choose(rows)
    return dict(input=identity, sigma2=sigma, geometry=geometry, prepare_ms=data.meta["prepare_ms"],
                split_ms=split_ms, candidates=rows, winner=winner, calibration_ms=parent.duration(begin),
                total_ms=parent.duration(start), sources=sources())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(calibrate(parser.parse_args().repo)).decode())
