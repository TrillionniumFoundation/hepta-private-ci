"""Timing-only paired follow-up, preserving the primary model and optimizer."""
import fit
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter, process_time
import numpy as np
import torch
from torch_backend import parity

here = Path(__file__).resolve().parent
protocol = json.loads((here/"TIMING_PROTOCOL.json").read_text())
primary = json.loads((here/protocol["primary_panel"]).read_text())
out = here/"TIMING_CPU3.json"
if out.exists():
    raise FileExistsError("fresh timing output required")
original_affinity = sorted(os.sched_getaffinity(0))
if protocol["cpu"] not in original_affinity:
    raise RuntimeError("declared CPU not available")
os.sched_setaffinity(0,{protocol["cpu"]})
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
parity(fit.LearnedBoundaryWrite(fit.fixture(seed=2026122550,n=64)))
lookup = {(r["n"],r["seed"],r["initialization"],r["method"]):r for r in primary["rows"]}
rng = np.random.default_rng(2026122560)
records = []
for seed in protocol["seeds"]:
    data = fit.fixture(seed=seed,n=protocol["train_size"])
    for initial in fit.PROTOCOL["initializations"]:
        for repeat in range(protocol["repeats"]):
            pair = dict(seed=seed,initialization=initial["name"],repeat=repeat,results={})
            for method in rng.permutation(protocol["methods"]):
                cpu_start, wall_start = process_time(), perf_counter()
                result = fit.fit_one(data,str(method),initial["parameters"])
                wall, cpu = perf_counter()-wall_start, process_time()-cpu_start
                baseline = lookup[protocol["train_size"],seed,initial["name"],method]
                assert abs(result["objective"]-baseline["objective"]) <= 2e-11
                pair["results"][str(method)] = dict(wall_seconds=wall,cpu_seconds=cpu,
                    training_seconds=result["training_seconds"],objective=result["objective"],
                    calls=result["full_data_evaluations"],status=result["status"])
            a,b = [pair["results"][m] for m in protocol["methods"]]
            assert abs(a["objective"]-b["objective"]) <= 2e-11
            pair.update(ad_over_analytic_wall=b["wall_seconds"]/a["wall_seconds"],
                        ad_over_analytic_cpu=b["cpu_seconds"]/a["cpu_seconds"])
            records.append(pair)
summary = {}
for kind in ["wall","cpu"]:
    ratios = [r["ad_over_analytic_"+kind] for r in records]
    summary[kind] = dict(median=float(np.median(ratios)),minimum=min(ratios),maximum=max(ratios),
                         analytic_faster_count=sum(r>1 for r in ratios),pairs=len(ratios))
report = dict(status="passed",protocol=protocol,environment=primary["environment"],
    original_affinity=original_affinity,selected_affinity=sorted(os.sched_getaffinity(0)),
    source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
        for name in ["timing.py","TIMING_PROTOCOL.json","fit.py","boundary.py","torch_backend.py","PANEL_CPU.json"]},
    records=records,summary=summary)
out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps(summary,indent=2))
