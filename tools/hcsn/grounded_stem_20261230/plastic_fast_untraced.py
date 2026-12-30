"""Supplementary, two complete hot passes without Python allocation tracing.

No change to the traced runs. The same trial() recomputes all 24 layers, all
HIA choices, the rollback and the replay. CPU time is diagnostic only.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import os
import resource
from time import monotonic_ns, process_time_ns
import tracemalloc
import numpy as np

if __package__:
    from . import plastic_fast_eval as e, plastic_fast_verify as verify
else:
    import plastic_fast_eval as e, plastic_fast_verify as verify


def run(args):
    e.f.require(not tracemalloc.is_tracing(),"allocation tracing must be off")
    e.f.require(os.environ.get("OPENBLAS_NUM_THREADS")=="1" and
                os.environ.get("OMP_NUM_THREADS")=="1","use one BLAS thread")
    source = (e.HERE/"plastic_fast_results.json").read_bytes()
    report = json.loads(source)
    verify.verify(report)
    reference = report["fast"]["ledger"]
    start = monotonic_ns()
    pins = e.pins(args.vm)
    e.f.require(pins==report["fast"]["source"],"same source required")
    history = e.old.historical()
    original = json.loads((e.SOURCE/"plastic_results.json").read_bytes())
    controller,_ = e.old.order_eval.init(args.weights,args.patch)
    m = e.f.Mother(controller)
    del controller
    setup = (monotonic_ns()-start)//1000
    e.f.require(m.static==reference["static"] and m.empty==reference["base"],"parent identity")
    passes = []
    for epoch in range(2):
        wall_start = monotonic_ns()
        init,_ = e.old.warm(history)
        state,t,_ = m.commit(init)
        seal = m.check(state,t)
        e.f.require(seal==reference["warm"] and m.flat(state)==original["warm14"],"warm")
        rows, samples = [],[]
        begin = monotonic_ns()
        for case in range(14,46):
            t0 = process_time_ns()
            state,t,entry,flat,sample = e.trial(m,state,t,seal,history[case],
                                                 original["rows"][case-14],False)
            cpu = (process_time_ns()-t0)//1000
            sample.pop("transient_bytes")  # unavailable without tracemalloc
            sample["trial_cpu_us"] = cpu
            seal = entry["after"]
            entry.update(case=case)
            e.f.require(not flat and entry==reference["rows"][case-14],"same physical evidence")
            rows.append(entry)
            samples.append(sample)
        end = monotonic_ns()
        e.f.require(m.flat(state)==original["rows"][-1]["after"],"last full digest")
        blank = np.zeros_like(t)
        state,root,new,_ = m.transact(state,t,seal,blank)
        e.f.require(np.array_equal(new,blank) and root==m.empty and m.flat(state)==original["base"],"reset")
        summary = e.summarize(samples)
        out = dict(index=epoch, per_round=samples, nearest_rank=summary,
                   rows_sha256=e.digest(rows), loop_us=(end-begin)//1000,
                   with_warm_and_reset_us=(monotonic_ns()-wall_start)//1000,
                   p95_le_1000000=summary["model_us"]["p95"]<=1000000,
                   p99_le_5000000=summary["model_us"]["p99"]<=5000000)
        passes.append(out)
    return dict(tracemalloc=False, native_rerun=False, setup_us=setup, passes=passes,
                observed_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                source_sha256=sha256(source).hexdigest(), ledger=report["fast"]["ledger_sha256"],
                script_sha256=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for name in ("weights","patch","vm"):
        p.add_argument(name,type=Path)
    print(e.f.wire(run(p.parse_args())).decode())
