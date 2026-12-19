"""Recompute saved parity, paired costs and identity receipts without Torch."""

import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parent / "native"
RUN = NATIVE / "factorized_v1_artifacts"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def same(a, b):
    return bool(np.array_equal(np.asarray(a), np.asarray(b)))


def main():
    result = read(RUN / "factorized_results.json")
    payload = read(HERE / "factorized_run_v1/payload.json")
    protocol = read(HERE / "factorized_protocol_v1.json")
    collection = read(NATIVE / "factorized_collection_v1.json")
    control = read(NATIVE / "factorized_controller_evidence_v1.json")
    with np.load(RUN / "factorized_arrays.npz", allow_pickle=False) as archive:
        arrays = {k: archive[k].copy() for k in archive.files}
    checks = {
        "complete": result["status"] == "complete" and result["passed"] and result["failure"] is None,
        "count": len(result["records"]) == protocol["expected_records"] == 133,
        "protocol": result["protocol"] == protocol == payload["factorized_protocol"],
        "payload": result["payload_sha256"] == payload["payload_sha256"] == collection["embedded_scientific_payload_sha256"],
        "sources": result["source_hashes"] == payload["source_hashes"] and all(sha(HERE/k) == v for k,v in result["source_hashes"].items()),
        "job_source": sha(HERE / "factorized_run_v1/hcsn_factorized_job_v1.py") == collection["source_sha256"],
        "native_outcome": collection["state"] == "COLLECTED" and collection["release"]["phase"] == "released"
            and collection["outcome"]["compute_succeeded"] and collection["cloud_process"]["state"] == "succeeded",
        "single_submission": control["scientific_submission_count"] == 1 and not control["scientific_submission_replayed"],
        "device": result["environment"]["device"] == "Tesla T4" and result["environment"]["cpu_threads"] == protocol["cpu_threads"] == 1,
        "artifacts": all(sha(RUN / (name if name.endswith((".npz",".json")) else name+".log")) == entry["sha256"]
            and (RUN / (name if name.endswith((".npz",".json")) else name+".log")).stat().st_size == entry["size"]
            for name,entry in collection["artifact_manifest"].items()),
    }
    log_records = []
    for line in (RUN / "stdout.log").read_text().splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "stage" in item:
            log_records.append((item["stage"], item["passed"]))
    checks["stdout_record_inventory"] = log_records == [(r["name"],r["passed"]) for r in result["records"]]
    numeric, timing, guards = [], [], []
    value_maximum, gradient_maximum = 0.0, 0.0
    for record in result["records"]:
        name = record["name"]
        if name.startswith("guard_"):
            guards.append({"name":name,"passed":record["passed"] and record["rejection"] == "ValueError", "message":record["message"]})
            continue
        if name.startswith("timing_"):
            timing.append(review_timing(record, arrays, protocol))
            continue
        actual, expected = arrays[name+"_actual"], arrays[name+"_expected"]
        prefix = "gradient" if record["gradient"] else "value"
        finite = np.isfinite(actual).all() and np.isfinite(expected).all()
        errors = abs(actual-expected)
        allowance = protocol[prefix+"_atol"] + protocol[prefix+"_rtol"]*abs(expected)
        maximum = float(errors.max())
        passed = bool(finite and actual.shape == expected.shape and np.all(errors <= allowance)
                      and record["passed"] and maximum == record["maximum_error"]
                      and list(actual.shape) == record["shape"] and list(expected.shape) == record["expected_shape"])
        if record["gradient"]:
            gradient_maximum = max(gradient_maximum,maximum)
        else:
            value_maximum = max(value_maximum,maximum)
        numeric.append({"name":name,"components":actual.size,"gradient":record["gradient"],
                        "maximum_error":maximum,"maximum_allowed_fraction":float((errors/allowance).max()),"passed":passed})

    oracle_checks = {}
    seam_checks = {}
    for steps in protocol["case_steps"]:
        oracle, batch = payload["oracles"][str(steps)], payload["batches"][str(steps)]
        for device in protocol["devices"]:
            for backend in ("dense","factorized"):
                tag = f"{backend}_{device}_{steps}"
                references = {"gradient":oracle["gradient"],"intensity":oracle["intensity"],
                              "boundary":oracle["boundary"],"split_gradient":oracle["gradient"],
                              "batch_intensity":batch["intensity"],"batch_parameter_gradient":batch["shared_gradient"],
                              "batch_input_gradient":batch["input_gradient"]}
                references.update({"terminal_"+k:[s[k] for s in oracle["terminal"]] for k in ("density","queue","count","boundary")})
                oracle_checks[tag] = all(same(arrays[tag+"_"+k+"_expected"],v) for k,v in references.items())
                whole = np.concatenate([arrays[tag+"_"+k+"_actual"].ravel() for k in
                    ("intensity","boundary","terminal_density","terminal_queue","terminal_count","terminal_boundary")])
                oracle_checks[tag+"_split"] = same(whole,arrays[tag+"_split_outputs_expected"])
                diagnostics = arrays[tag+"_diagnostics"]
                oracle_checks[tag+"_diagnostics"] = bool(diagnostics.shape == (steps,5)
                    and np.isfinite(diagnostics).all() and np.max(diagnostics[:,0]) <= 0)
            cut, delay = steps//2, round(payload["config"]["refractory"]*steps/payload["config"]["horizon"])
            tag, dense_tag = f"warm_{device}_{steps}", f"dense_{device}_{steps}"
            intensity = arrays[dense_tag+"_intensity_actual"]
            expected_queue = intensity[cut-delay-1:cut].T[None]
            expected_count = payload["config"]["horizon"]/steps*(intensity[:cut-1].sum(0)+.5*intensity[cut-1])
            seam_checks[tag] = bool(same(arrays[tag+"_initial_boundary"],arrays[dense_tag+"_boundary_actual"][cut-1][None])
                and same(arrays[tag+"_initial_queue"],expected_queue)
                and np.allclose(arrays[tag+"_initial_count"],expected_count[None],atol=1e-14,rtol=1e-13)
                and np.isfinite(arrays[tag+"_initial_density"]).all() and np.all(arrays[tag+"_initial_density"] >= 0))
    checks["comparison_inventory"] = len(numeric) == 120 and len(guards) == 7 and len(timing) == 6
    checks["unique_records"] = len({r["name"] for r in result["records"]}) == 133
    checks["oracle_binding"] = all(oracle_checks.values())
    checks["warm_seam_visible_history"] = all(seam_checks.values())
    output = {"schema":"hcsn-factorized-saved-array-review-v1","scope":"Retained-array arithmetic and source/native receipt binding only; no Torch import, solver, backward, timing or GPU rerun.",
              "checks":checks,"numeric":numeric,"timing":timing,"guards":guards,
              "oracle_checks":oracle_checks,"warm_seam_checks":seam_checks,
              "maximum_value_error":value_maximum,"maximum_gradient_error":gradient_maximum,
              "numeric_components":sum(r["components"] for r in numeric),"array_count":len(arrays),
              "artifact_hashes":{p.name:sha(p) for p in RUN.iterdir() if p.is_file()},
              "environment_recorded":result["environment"],"elapsed_seconds_recorded":result["elapsed_seconds"],
              "passed":bool(all(checks.values()) and all(r["passed"] for r in numeric+timing+guards)),
              "limits":["Timing and memory are original native measurements, not independently remeasured.",
                        "Warm seam density has no separately saved full-history oracle; its domain and paired downstream gradients are checked.",
                        "Guard rejection receipts are source-reviewed, not re-executed.",
                        "One T4 session with seven paired repeats does not establish a general speed advantage."]}
    (HERE / "FACTORIZED_RAW_REVIEW.json").write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:output[k] for k in ("passed","checks","maximum_value_error","maximum_gradient_error","numeric_components","array_count")},indent=2))
    for item in timing:
        print(json.dumps(item))


def review_timing(record, arrays, protocol):
    name = record["name"]
    _, steps, batch = name.split("_")
    steps, batch = int(steps), int(batch)
    expected_shape = (protocol["timing_repeats"], 24+2*steps+batch*2*steps)
    data, checks = {}, {}
    keys = ("baseline_allocated_bytes","peak_allocated_bytes","incremental_peak_bytes","reserved_bytes")
    for backend in ("dense","factorized"):
        prefix = name+"_"+backend+"_"
        gradients, losses = arrays[prefix+"gradient"], arrays[prefix+"loss"]
        seconds, memory = arrays[prefix+"seconds"], arrays[prefix+"memory"]
        rows = record["records"][backend]
        checks[backend+"_retained_record"] = bool(gradients.shape == expected_shape
            and losses.shape == seconds.shape == (7,) and memory.shape == (7,4)
            and all(np.isfinite(a).all() for a in (gradients,losses,seconds,memory))
            and same(seconds,[r["seconds"] for r in rows]) and same(memory,[[r[k] for k in keys] for r in rows])
            and np.all(seconds > 0) and np.all(memory >= 0)
            and same(memory[:,1]-memory[:,0],memory[:,2]))
        data[backend] = {"gradients":gradients,"losses":losses,"seconds":seconds,"memory":memory}
    gerr = abs(data["dense"]["gradients"]-data["factorized"]["gradients"])
    lerr = abs(data["dense"]["losses"]-data["factorized"]["losses"])
    checks["paired_value_gradient_gate"] = bool(np.all(gerr <= protocol["gradient_atol"]+protocol["gradient_rtol"]*abs(data["dense"]["gradients"]))
        and np.all(lerr <= protocol["value_atol"]+protocol["value_rtol"]*abs(data["dense"]["losses"]))
        and float(gerr.max()) == record["maximum_gradient_error"])
    ratios = data["dense"]["seconds"]/data["factorized"]["seconds"]
    checks["paired_time_arithmetic"] = same(ratios,record["paired_dense_over_factorized"]) and float(np.median(ratios)) == record["median_paired_ratio"]
    checks["scope"] = record["timing_scope"] == protocol["timing_scope"] and record["memory_scope"] == protocol["memory_scope"]
    memory = {backend:{key:float(np.median(data[backend]["memory"][:,i])) for i,key in enumerate(keys)} for backend in data}
    increment_ratio = data["dense"]["memory"][:,2]/data["factorized"]["memory"][:,2]
    absolute_ratio = data["dense"]["memory"][:,1]/data["factorized"]["memory"][:,1]
    return {"name":name,"checks":checks,"passed":bool(all(checks.values()) and record["passed"]),
            "maximum_gradient_error":float(gerr.max()),"maximum_loss_error":float(lerr.max()),
            "median_paired_time_ratio":float(np.median(ratios)),
            "minimum_paired_time_ratio":float(ratios.min()),"maximum_paired_time_ratio":float(ratios.max()),
            "median_seconds":{k:float(np.median(v["seconds"])) for k,v in data.items()},
            "median_memory":memory,"median_incremental_peak_ratio":float(np.median(increment_ratio)),
            "median_absolute_peak_ratio":float(np.median(absolute_ratio))}


if __name__ == "__main__":
    main()
