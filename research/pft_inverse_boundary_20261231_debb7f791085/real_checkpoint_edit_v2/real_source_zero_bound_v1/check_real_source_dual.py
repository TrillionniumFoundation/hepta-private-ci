#!/usr/bin/env python3
"""Bind the exact source-dual bound to the two existing physical objectives.

The point is exactly zero; a finite QR-derived multiplier is only a proposal.
No basis, Gram cache, SVD, model call, weight write, or quality acceptance occurs.
"""
import argparse, hashlib, io, json, os, resource, sys, time
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENTS = ("configured_parent", "latest_retained")
def need(ok, message):
    if not ok: raise ValueError(message)
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
def pin(path, spec):
    raw = Path(path).read_bytes()
    need(len(raw) == spec["bytes"] and hashlib.sha256(raw).hexdigest() == spec["sha256"],
         "Frozen bytes differ: " + Path(path).name)
    return raw
def write_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}
def encoded(value):
    if type(value) is F:
        return {"numerator":str(value.numerator), "denominator":str(value.denominator)}
    if isinstance(value, dict): return {k:encoded(v) for k,v in value.items()}
    if isinstance(value, (list, tuple)): return [encoded(v) for v in value]
    return value
def execute(protocol, output, report):
    import importlib.metadata, platform
    need(platform.python_version() == protocol["python_version"], "Frozen Python patch")
    for name, version in protocol["distribution_versions"].items():
        need(importlib.metadata.version(name) == version, "Frozen numeric dependency")
    import numpy as np
    from threadpoolctl import threadpool_info
    from input_contract import verified_npz, validate_heads, validate_parent, strict_json, canonical as binding_canonical
    from protected_reduction import array_identity
    from source_dual_gap import assess
    pools = threadpool_info()
    need(pools and all(p["num_threads"] == 1 for p in pools), "One numeric thread")
    need(resource.getrlimit(resource.RLIMIT_CPU) == (30,35)
         and resource.getrlimit(resource.RLIMIT_AS) == (512<<20,512<<20)
         and len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS,0) == 15,
         "Externally imposed process limits")
    raw = pin(protocol["terminal"]["path"], protocol["terminal"]["identity"])
    terminal = strict_json(raw)
    need(terminal["status"] == "COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION", "Completed original extraction")
    for key, count in {"model_load_attempts":2,"model_loads":2,"full_forward_attempts":98,"full_forwards":98}.items():
        need(type(terminal[key]) is int and terminal[key] == count, "Original count changed")
    for key in ("development_labels_read", "independent_evaluation_qualified", "optimizer_created",
                "production_mutated", "torch_cuda_initialized_at_end"):
        need(terminal[key] is False, "Original extraction scope changed")
    need(all(row["status"] == "COMPLETED" for row in terminal["stages"]), "Original stages incomplete")
    roster = {r["name"]:{"bytes":r["bytes"],"sha256":r["sha256"]} for r in terminal["artifacts"]}
    need(roster == protocol["artifacts"], "Original input roster changed")
    trace = strict_json(pin(protocol["reference_trace"]["path"], protocol["reference_trace"]["identity"]))
    first = terminal["baselines"][PARENTS[0]]
    admission = {"artifacts":protocol["artifacts"], "parents":{}}
    for key in ("base_id","input_sha256","source_sha256","feature_extractor_sha256","admission_receipt_sha256"):
        admission[key] = first[key]
        need(all(terminal["baselines"][p][key] == admission[key] for p in PARENTS),
             "Original parents have different extraction identities")
    need(admission["feature_extractor_sha256"] == terminal["extractor_sha256"]
         and admission["admission_receipt_sha256"] == terminal["external_admission"]["receipt_sha256"],
         "Original external extraction identity")
    for parent in PARENTS:
        entry = terminal["baselines"][parent]
        admission["parents"][parent] = {k:entry[k] for k in ("candidate_id","adapter_sha256")}
        admission["parents"][parent]["binding_sha256"] = hashlib.sha256(binding_canonical(entry)).hexdigest()
    heads = verified_npz(protocol["extraction_root"], "head_weights.private.npz", admission)
    validate_heads(heads)
    report["parents"] = {}
    report["numeric_environment"] = {"python":platform.python_version(),
        "numpy":np.__version__, "threadpoolctl":importlib.metadata.version("threadpoolctl"),
        "threadpools":[{k:x.get(k) for k in ("internal_api","version","num_threads")} for x in pools]}
    for parent in PARENTS:
        started, cpu = time.monotonic(), time.process_time()
        data = verified_npz(protocol["extraction_root"], parent+".features.private.npz", admission)
        need(validate_parent(parent,data,heads,admission) == terminal["baselines"][parent],
             "Original parent binding differs")
        h = np.ascontiguousarray(data["training_features"].reshape(224,768).T, dtype=np.float64)
        k = np.ascontiguousarray(data["protection_features"].reshape(112,768).T, dtype=np.float64)
        target = data["training_logits"].astype(np.float64)
        for i,label in enumerate(data["training_labels"]):
            target[i,label] = max(target[i,label], float(np.delete(target[i],label).max()) + .01)
        prefix = parent+"__"
        parent_row = heads["base_scorer3_weight"].astype(np.float64) + (
            heads[prefix+"scorer3_B"].astype(np.float64) @ heads[prefix+"scorer3_A"].astype(np.float64))
        ideal = (parent_row @ h + heads["base_scorer3_bias"].astype(np.float64)[:,None]).reshape(32,7)
        r = np.ascontiguousarray((target-ideal).reshape(224), dtype=np.float64)
        w,p = np.full(224,float(1/224),dtype=np.float64), np.zeros(768,dtype=np.float64)
        ids = {name:array_identity(a) for name,a in
               (("features",h),("protection",k),("target",r),("global_weights",w),("physical_prior",p))}
        need(ids == trace["source_array_identities"][parent]["source_arrays"]
             and ids == protocol["original_source_array_ids"][parent],
             "Five original stored-source array identities differ")
        # QR is only a finite multiplier proposal; no rank or exact projector is inferred.
        proposed_wall, proposed_cpu = time.monotonic(), time.process_time()
        report["QR_attempts"] += 1
        q,upper = np.linalg.qr(k,mode="reduced")
        report["QR_returned"] += 1
        g0_proposal = -(h @ (w*r))
        report["multiplier_solve_attempts"] += 1
        nu = np.linalg.solve(upper, -(q.T @ g0_proposal))
        report["multiplier_solve_returned"] += 1
        need(nu.shape == (112,) and np.isfinite(nu).all(), "Finite multiplier proposal")
        proposal_cost = {"cpu_seconds":time.process_time()-proposed_cpu,
                         "wall_seconds":time.monotonic()-proposed_wall}
        buffer = io.BytesIO()
        np.savez(buffer, multiplier=nu, point=np.zeros(768,dtype=np.float64))
        artifact = write_new(output/(parent+".multiplier.private.npz"), buffer.getvalue())
        exact_wall, exact_cpu = time.monotonic(), time.process_time()
        rows = lambda a: tuple(tuple(F.from_float(float(x)) for x in row) for row in a)
        vector = lambda a: tuple(F.from_float(float(x)) for x in a)
        hh,kk,rr,ww,nn = rows(h.T),rows(k.T),vector(r),vector(w),vector(nu)
        zz = (F(0),)*768
        report["exact_assessment_attempts"] += 1
        answer = assess(hh,rr,ww,kk,(F(0),)*112,zz,F(1),zz,nn)
        report["exact_assessments_returned"] += 1
        direct_zero = sum((wi*ri*ri for wi,ri in zip(ww,rr,strict=True)),F(0))/2
        need(answer["objective"] == direct_zero and direct_zero > 0
             and answer["exact_protection_feasible"] and answer["exact_feasible"]
             and answer["physical_norm_squared"] == 0
             and all(x == 0 for x in answer["constraint_values"])
             and answer["gap_upper_bound"] is not None
             and answer["gap_upper_bound"] >= 0, "Exact zero-point objective and feasibility")
        need(answer["protection_support"] == answer["multiplier_constraint_pairing"] == 0,
             "Exact equality multiplier terms at zero")
        need(answer["gap_upper_bound"] == answer["stationarity_residual_norm_squared"]/2
             and answer["unconditional_lower_bound"] == direct_zero-answer["gap_upper_bound"],
             "Original lambda=1 source-dual identity")
        exact_cost = {"cpu_seconds":time.process_time()-exact_cpu,
                      "wall_seconds":time.monotonic()-exact_wall}
        relative = answer["gap_upper_bound"]/direct_zero
        value = {"status":"EXACT_ORIGINAL_PHYSICAL_ZERO_BOUND",
            "source_array_ids":ids,"multiplier_array_id":array_identity(nu),
            "multiplier_artifact":artifact,"scope":"original stored-source physical soft-L2 with K.T x=0",
            "proposal_method":"one thin QR(K) and one dense solve(R,-Q.T g0); arbitrary finite multiplier",
            "exact_result":answer,"maximum_relative_objective_improvement":relative,
            "display_only":{"zero_objective":float(direct_zero),
                "lower_bound":float(answer["unconditional_lower_bound"]),
                "maximum_objective_improvement":float(answer["gap_upper_bound"]),
                "maximum_relative_objective_improvement":float(relative),
                "minimizer_squared_norm_upper":float(answer["distance_squared_upper_bound"])},
            "proposal_cost":proposal_cost,"exact_check_cost":exact_cost,
            "entry_cost":{"cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-started}}
        report["parents"][parent] = value
        write_new(output/(parent+".RESULT.private.json"),canonical(encoded(value)))
    need("torch" not in sys.modules, "No model framework imported")
    report.update(status="COMPLETED_TWO_EXACT_PHYSICAL_ZERO_BOUNDS", new_model_forwards=0,
        new_model_loads=0, SVD_calls=0, basis_generations=0, Gram_cache_compositions=0,
        weight_writes=0, training_steps=0, quality_acceptance=False,
        strict_margin_acceptance=False, independent_quality_inputs=0,
        exact_source_dot_scalar_multiplications_static=2*2*768*(224+112),
        physical_distributed_workers=0, mathematical_gradients_used=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--protocol",required=True);p.add_argument("--protocol-sha256",required=True)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    output=Path(args.output);wall,cpu=time.monotonic(),time.process_time()
    report={"schema":"pft.real-source-physical-zero-bound.v1","status":"STARTED",
        "QR_attempts":0,"QR_returned":0,"multiplier_solve_attempts":0,
        "multiplier_solve_returned":0,"exact_assessment_attempts":0,
        "exact_assessments_returned":0,"new_model_forwards":0,"new_model_loads":0,
        "source_bookends_match":False}
    code=1
    try:
        raw=Path(args.protocol).read_bytes()
        need(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==args.protocol_sha256,
             "Externally fixed protocol identity")
        protocol=json.loads(raw)
        need(canonical(protocol)==raw and protocol["schema"]=="pft.real-source-zero-admission.v1",
             "Dedicated canonical protocol")
        for name,spec in protocol["sources"].items():pin(ROOT/name,spec)
        execute(protocol,output,report)
        for name,spec in protocol["sources"].items():pin(ROOT/name,spec)
        pin(protocol["terminal"]["path"],protocol["terminal"]["identity"])
        pin(protocol["reference_trace"]["path"],protocol["reference_trace"]["identity"])
        for name,spec in protocol["artifacts"].items():
            pin(Path(protocol["extraction_root"])/name,spec)
        need(Path(args.protocol).read_bytes()==raw,"Protocol changed during check")
        need(report["exact_assessment_attempts"]==report["exact_assessments_returned"]==2
             and report["QR_attempts"]==report["QR_returned"]==2
             and report["multiplier_solve_attempts"]==report["multiplier_solve_returned"]==2,
             "Exactly declared call roster")
        report.update(source_bookends_match=True,input_bookends_match=True,
            protocol_sha256=args.protocol_sha256)
        code=0
    except BaseException as e:
        report.update(status="FAILED",error={"type":type(e).__name__,"message":str(e)[:2048]})
    report["cost"]={"entry_cpu_seconds":time.process_time()-cpu,
        "entry_wall_seconds":time.monotonic()-wall,
        "max_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    try:
        raw=canonical(encoded(report))
        need(len(raw)<=1024*1024,"Terminal result size")
        identity=write_new(output/"RESULT.json",raw)
        print(json.dumps({"status":report["status"],"exact_assessments_returned":
              report["exact_assessments_returned"],"result":identity,"cost":report["cost"]}),flush=True)
    except BaseException as e:
        print(json.dumps({"event":"terminal_write_failed","error":str(e),
            "status":report["status"],"exact_assessments_returned":report["exact_assessments_returned"]}),
            file=sys.stderr,flush=True)
        code=1
    return code
if __name__=="__main__":
    raise SystemExit(main())
