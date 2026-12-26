"""Continue only missing frozen panel rows; preserve every earlier result byte-for-byte."""
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter, process_time
import numpy as np
import torch
import fit


def run():
    here = Path(__file__).resolve().parent
    path = here / "PANEL_CPU3.json"
    report = json.loads(path.read_text())
    original = json.loads((here / "original_snapshot/PANEL_CPU3.json").read_text())
    assert report["rows"][:len(original["rows"])] == original["rows"]
    assert report["protocol"] == fit.P
    for name, expected in report["source_sha256"].items():
        assert hashlib.sha256((here/name).read_bytes()).hexdigest() == expected, name
    dependencies = json.loads((here/"DEPENDENCIES.json").read_text())["files"]
    for name, expected in dependencies.items():
        assert hashlib.sha256((here/name).read_bytes()).hexdigest() == expected, name
    affinity = sorted(os.sched_getaffinity(0))
    assert 3 in affinity
    os.sched_setaffinity(0, {3})
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    key = lambda row: (row["n"],row["seed"],row["initialization"],row["method"])
    complete = {key(row) for row in report["rows"]}
    assert len(complete) == len(report["rows"])
    report["continuation"] = dict(
        original_completed_rows=len(original["rows"]), original_snapshot="original_snapshot",
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_policy="Original fit_one unchanged; same fixed protocol, data, order, scoring and CPU3.",
        timing_scope="Continuation timings come from a separate process/session; retained old timings are not rerun.",
        observations="Original Budget counts completed full filters, not failed calls; all original rows completed without execution failures.",
        selected_affinity=sorted(os.sched_getaffinity(0)),
    )
    for n in fit.P["train_sizes"]:
        for seed in fit.P["seeds"]:
            data = [fit.generate(seed+offset,size) for offset,size in
                    [(0,n),(1000,fit.P["validation_size"]),(2000,fit.P["test_size"])]]
            hashes = [fit.digest(d) for d in data]
            order = np.random.default_rng(seed+n).permutation(fit.P["methods"]).tolist()
            matching = [d for d in report["designs"] if d["seed"]==seed and d["n"]==n]
            if matching:
                assert len(matching)==1 and matching[0]["data_sha256"]==hashes
                assert matching[0]["method_order"]==order
            else:
                report["designs"].append(dict(seed=seed,n=n,data_sha256=hashes,method_order=order))
            validation,test = [fit.model(d) for d in data[1:]]
            for initial in fit.P["initializations"]:
                for method in order:
                    row_key=(n,seed,initial["name"],method)
                    if row_key in complete:
                        continue
                    started,cpu=perf_counter(),process_time()
                    row = dict(method=method,status="failed",n=n,seed=seed,initialization=initial["name"])
                    try:
                        row.update(fit.fit_one(data[0],method,initial["parameters"]))
                        scoring = perf_counter()
                        weights = np.array(row["parameters"])
                        row.update(validation=fit.score(validation,weights),test=fit.score(test,weights),
                                   parameter_error=float(np.linalg.norm(weights-fit.TRUTH)))
                        row["scoring_seconds"] = perf_counter()-scoring
                    except Exception as error:
                        row.update(status="failed",error_type=type(error).__name__,error=str(error),
                                   failed_total_seconds=perf_counter()-started,
                                   failed_total_cpu_seconds=process_time()-cpu,
                                   original_fit_failure_history_available="parameters" in row)
                    report["rows"].append(row)
                    complete.add(row_key)
                    fit.persist(path,report)
                    print(json.dumps({k:row[k] for k in ["n","seed","initialization","method","status",
                        "objective","training_seconds","full_filter_calls","conditional_q_calls","test","error"] if k in row}),flush=True)
    assert len(report["rows"]) == 48
    assert report["rows"][:len(original["rows"])] == original["rows"]
    report["status"] = "passed" if all(row["status"]!="failed" for row in report["rows"]) else "failed"
    fit.persist(path,report)


if __name__ == "__main__":
    run()
