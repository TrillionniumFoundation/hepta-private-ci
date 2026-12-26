"""Paired target-only timing on pre-registered support inputs; no model tuning."""
import argparse
import hashlib
import json
from pathlib import Path
from random import Random
import sys
from time import perf_counter

import numpy as np

from batch_domain import BatchPairedTargets, paired
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from domains import PairedTargets


def run(data):
    module = Path(__file__).resolve().parent
    protocol = json.loads((module/"PROFILE_PROTOCOL.json").read_text())
    data = Path(data)
    assert hashlib.sha256((data/"RECEIPT.json").read_bytes()).hexdigest() == protocol["data_receipt_sha256"]
    rng = np.random.default_rng(protocol["seed"])
    order_rng = Random(protocol["seed"])
    base = np.load(data/"base.npz", allow_pickle=False)
    weights = paired(base["w0"])
    results = []
    for speaker in protocol["speakers"]:
        task = np.load(data/f"speaker{speaker}_shots20.npz", allow_pickle=False)
        lo, hi = task["lo_physical12"], task["hi_physical12"]
        feasible = PairedTargets(lo, hi).project(np.full_like(lo, 1/lo.shape[1]))
        value = feasible+.1*rng.normal(size=feasible.shape)
        cost = base[f"features_{speaker}"][task["support"]]@weights+rng.normal(size=feasible.shape)
        domains = dict(row=PairedTargets(lo, hi), batch=BatchPairedTargets(lo, hi))
        operations = {name:dict(construct=lambda cls=cls: cls(lo, hi),
                                project=lambda obj=domains[name]: obj.project(value),
                                linear=lambda obj=domains[name]: obj.linear(cost),
                                check=lambda obj=domains[name]: obj.check(feasible))
                      for name, cls in (("row", PairedTargets), ("batch", BatchPairedTargets))}
        clocks = {variant: {op:[] for op in protocol["methods"]} for variant in domains}
        for op in protocol["methods"]:
            for _ in range(protocol["warmup_calls"]):
                for variant in domains: operations[variant][op]()
            for _ in range(protocol["measured_repeats"]):
                order = list(domains); order_rng.shuffle(order)
                for variant in order:
                    at = perf_counter(); operations[variant][op](); clocks[variant][op].append(perf_counter()-at)
        medians = {variant:{op:float(np.median(samples)) for op, samples in record.items()} for variant, record in clocks.items()}
        results.append(dict(speaker=speaker, samples=clocks, medians=medians,
                            old_over_batch={op:medians["row"][op]/medians["batch"][op] for op in protocol["methods"]}))
    return dict(schema="hcsn.batch-targets.microbenchmark.v1", results=results,
                protocol_sha256=hashlib.sha256((module/"PROFILE_PROTOCOL.json").read_bytes()).hexdigest(),
                source_sha256={name:hashlib.sha256((module/name).read_bytes()).hexdigest()
                               for name in ("batch_domain.py", "benchmark_oracles.py")},
                no_query_inputs=True, complete_solver_speed_not_inferred=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--data", required=True); parser.add_argument("--out", required=True)
    args = parser.parse_args(); result = run(args.data)
    Path(args.out).write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps([dict(speaker=row["speaker"], ratios=row["old_over_batch"]) for row in result["results"]]))
