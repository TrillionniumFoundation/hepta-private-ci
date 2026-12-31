"""Prepare all q224 projected source rows once from the existing 98 features.

No model load/forward, optimizer, strict-margin acceptance, or physical solve.
Outputs are private. Generation mismatch is reported and blocks cloud freezing.
"""
import argparse
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile
import shutil

PARENTS = ("configured_parent", "latest_retained")
TERMINAL = {"bytes": 61947, "sha256": "3c270700a5d33253a0e73667903158cec51cea0d390ab69e3d238dc71faf356d"}
ARTIFACTS = {
 "configured_parent.features.private.npz": {"bytes":2209173,"sha256":"71a79fd8f8c56c5127c59f29964d8c4275e49453319a107669e860e32fc859a2"},
 "latest_retained.features.private.npz": {"bytes":2209187,"sha256":"a0a8155f6782415d4b25e9e5ebb84b360d63600be843330af080897a46c17080"},
 "head_weights.private.npz": {"bytes":506815,"sha256":"b953dcddc847f4d3e8ac6f8e78e02ce6b9cd91c46a3b7498324a83369c808a73"}}
PINS = {
 "reduction_v2": {"bytes":7160,"sha256":"b8b0a350948c30ec7a730e4421cc5108f65981ddb8c7eb7964440b81230bb9ca"},
 "original_reduction": {"bytes":6658,"sha256":"fcea638c255abfbe087866d3e9fc84de861f40322110743070005aa9d51a8459"},
 "input_contract": {"bytes":9044,"sha256":"2b36d00d6cf59d3d56dbeabb232a1df33460dce3e1bde06b6a4a6b949e6ea1fe"},
 "numeric_result": {"bytes":15034,"sha256":"735c010e417b80880fd819ba174c93bd5539f2022b231ebf203f607dc29721e6"},
 "numeric_trace": {"bytes":5231,"sha256":"e71417010d5b7afb4d404af2ccdd63d2abca9c9f3ff602c8c20a81726308fc93"},
 "new_basis_result": {"bytes":19447,"sha256":"c0790564201a93329fe2f0c9094452dcc18fd9c8282ed8611df54d92ac6f676f"}}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pinned(path, spec):
    raw = path.read_bytes()
    need(identity(raw) == spec, "Frozen source identity differs: " + path.name)
    return raw


def write_new(path, raw):
    with path.open("xb") as output:
        output.write(raw)
    os.chmod(path, 0o600)
    return {"name": path.name, **identity(raw)}



def write_physical_member(path, name, raw):
    """Storage-only recovery: compress in RAM, preserve original NPZ member bytes."""
    buffer = io.BytesIO(path.read_bytes() if path.exists() else b"")
    member = "physical_reference/" + name
    with zipfile.ZipFile(buffer, "a", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        need(member not in archive.namelist(), "Duplicate physical archive member")
        archive.writestr(member, raw)
    packed = buffer.getvalue()
    need(shutil.disk_usage(path.parent).free >= len(packed) + 1024*1024,
         "Actual compressed bytes plus one MiB free space required")
    temporary = path.with_name(path.name + ".partial")
    with temporary.open("xb") as output:
        output.write(packed)
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        need(identity(archive.read(member)) == identity(raw), "Physical member identity changed")
    return {"name": name, **identity(raw), "storage": "zip-member",
            "archive": path.name, "member": member}


def execute(args, report):
    w0, c0 = time.monotonic(), time.process_time()
    task, durable = args.task_root.resolve(strict=True), args.durable_root.resolve(strict=True)
    nr = durable / "numeric_reduction_v2"
    input_path = task / "decentral_bridge/actual_feature_probe_dependencies_v2/input_contract.py"
    original = task / "decentral_bridge/block_l2_v1/protected_reduction.py"
    for p, key in ((input_path, "input_contract"), (original, "original_reduction"),
                   (nr / "protected_reduction_v2.py", "reduction_v2")):
        pinned(p, PINS[key])
    sys.path[:0] = [str(nr), str(original.parent), str(input_path.parent)]
    import numpy as np
    from threadpoolctl import threadpool_info
    from input_contract import verified_npz, validate_heads, validate_parent, strict_json, canonical as binding_canonical
    from protected_reduction_v2 import reduce_protected_l2
    from protected_reduction import array_identity, digest_object, problem_descriptor
    pools = threadpool_info()
    need(pools and all(x.get("num_threads") == 1 for x in pools), "Single-thread numeric contract required")
    need("torch" not in sys.modules, "Torch import forbidden")
    report["software"] = {"python": sys.version.split()[0], "numpy": np.__version__,
                          "threadpoolctl": importlib.metadata.version("threadpoolctl")}
    report["numeric_thread_pools"] = [{k: x.get(k) for k in
        ("user_api", "internal_api", "prefix", "version", "num_threads")} for x in pools]
    report["source_pins"] = PINS
    extraction = durable / "actual_extraction_v3"
    terminal = strict_json(pinned(extraction / "terminal.private.json", TERMINAL))
    need(terminal["status"] == "COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION", "Incomplete frozen extraction")
    for key, count in {"model_load_attempts":2,"model_loads":2,"full_forward_attempts":98,"full_forwards":98}.items():
        need(type(terminal[key]) is int and terminal[key] == count, "Extraction count differs")
    for key in ("development_labels_read","independent_evaluation_qualified","optimizer_created",
                "production_mutated","torch_cuda_initialized_at_end"):
        need(terminal[key] is False, "Extraction scope flag differs")
    need(all(x["status"] == "COMPLETED" for x in terminal["stages"]), "Extraction stage incomplete")
    need({x["name"]: {"bytes":x["bytes"],"sha256":x["sha256"]} for x in terminal["artifacts"]} == ARTIFACTS,
         "Frozen extraction artifact roster differs")
    # The original admission functions operate on a protocol constructed solely
    # from the independently pinned terminal, not from untrusted NPZ metadata.
    first = terminal["baselines"][PARENTS[0]]
    protocol = {"artifacts": ARTIFACTS, "parents": {}}
    for key in ("base_id","input_sha256","source_sha256","feature_extractor_sha256",
                "admission_receipt_sha256"):
        protocol[key] = first[key]
        need(all(terminal["baselines"][p][key] == protocol[key] for p in PARENTS),
             "Parents do not share expected extraction identity")
    need(protocol["feature_extractor_sha256"] == terminal["extractor_sha256"]
         and protocol["admission_receipt_sha256"] == terminal["external_admission"]["receipt_sha256"],
         "Terminal external extractor/admission identity differs")
    for parent in PARENTS:
        value = terminal["baselines"][parent]
        protocol["parents"][parent] = {
            "candidate_id": value["candidate_id"], "adapter_sha256": value["adapter_sha256"],
            "binding_sha256": hashlib.sha256(binding_canonical(value)).hexdigest()}
    heads = verified_npz(extraction, "head_weights.private.npz", protocol)
    validate_heads(heads)
    numeric = strict_json(pinned(nr / "actual_run/RESULT.json", PINS["numeric_result"]))
    numeric_trace = strict_json(pinned(nr / "actual_run/TRACE.private.json", PINS["numeric_trace"]))
    reference = strict_json(pinned(durable / "new_basis_typed_v3_retry1/actual_run/RESULT.json",
                                   PINS["new_basis_result"]))
    need(numeric["status"] == "COMPLETED_BOUNDED_NUMERICAL_DIAGNOSTIC"
         and reference["status"] == "COMPLETED_NEW_BASIS_TWO_TYPED_RECORDS", "Prior scientific reference incomplete")
    report["input_admission"] = {
        "terminal": TERMINAL, "artifacts": ARTIFACTS,
        "protocol_origin": "constructed from fixed terminal baseline identities",
        "original_frozen_input_contract_reused": True,
        "npz_decode": "BytesIO from already bytes/SHA verified raw",
        "prior_extraction_model_loads": 2, "prior_extraction_full_forwards": 98,
        "protection_and_development_labels_absent": True,
        "independent_evaluation_qualified": False}
    report["parents"] = {}
    report["private_artifacts"] = []
    same_all = True
    for parent in PARENTS:
        pw, pc = time.monotonic(), time.process_time()
        data = verified_npz(extraction, parent + ".features.private.npz", protocol)
        observed = validate_parent(parent, data, heads, protocol)
        need(observed == terminal["baselines"][parent], "NPZ and pinned terminal binding differ")
        h = np.ascontiguousarray(data["training_features"].reshape(224,768).T, dtype=np.float64)
        k = np.ascontiguousarray(data["protection_features"].reshape(112,768).T, dtype=np.float64)
        target = data["training_logits"].astype(np.float64)
        for i, label in enumerate(data["training_labels"]):
            target[i,label] = max(target[i,label], float(np.delete(target[i],label).max()) + .01)
        prefix = parent + "__"
        parent_row = heads["base_scorer3_weight"].astype(np.float64) + (
            heads[prefix+"scorer3_B"].astype(np.float64) @ heads[prefix+"scorer3_A"].astype(np.float64))
        ideal = (parent_row @ h + heads["base_scorer3_bias"].astype(np.float64)[:,None]).reshape(32,7)
        residual = np.ascontiguousarray((target-ideal).reshape(224),dtype=np.float64)
        weights, prior = np.full(224,float(1/224),dtype=np.float64),np.zeros(768,dtype=np.float64)
        problem, diagnostic = reduce_protected_l2(h,k,residual,weights,prior,1.0,
                                                 rank_atol=1e-12,rank_rtol=1e-12)
        need(problem.basis.shape == (768,224)
             and diagnostic["numerical_protection_rank"] == 112, "Frozen rank profile differs")
        need(problem.provenance["source_arrays"] == numeric_trace["source_array_identities"][parent]["source_arrays"],
             "Original five source arrays changed")
        need(diagnostic["basis_protection_max_abs"] <= 1e-12
             and diagnostic["basis_QK_overlap_max_abs"] <= 1e-12, "Projection protection diagnostic gate")
        desc = problem_descriptor(problem)
        same = (array_identity(problem.basis) == reference["parents"][parent]["basis_sha256"]
                and digest_object(desc) == reference["parents"][parent]["problem_descriptor_sha256"])
        same_all = same_all and same
        status = "EXISTING_BASIS_IDENTITY_MATCHED" if same else "NEW_BASIS_GENERATION_REVIEW_REQUIRED"
        ordered = [{"row_id":str(data["training_row_id"][i//7]),"option_index":i%7} for i in range(224)]
        arrays = {"observation": problem.observation, "target": problem.target,
                  "global_weights": problem.global_weights}
        metadata = {"schema": "pft.full-q224-projected-source.private.v1", "parent":parent,
            "generation_status":status, "source_array_identities":problem.provenance["source_arrays"],
            "projection_array_ids":{name:array_identity(x) for name,x in arrays.items()},
            "source_identity":{
                "parent":digest_object({"terminal_baseline":observed}),
                "graph":digest_object({"base_id":observed["base_id"],"source_sha256":observed["source_sha256"],
                    "extractor_sha256":terminal["extractor_sha256"],"port":"scorer.3"}),
                "features":array_identity(h), "protection":array_identity(k),
                "basis":array_identity(problem.basis), "reference_metric":array_identity(problem.metric),
                "reference_global_problem":digest_object(desc)},
            "observation_ids":["obs."+digest_object(x)[:60] for x in ordered],
            "original_input_sha256":protocol["input_sha256"],
            "base_id":protocol["base_id"], "adapter_sha256":observed["adapter_sha256"],
            "candidate_id":observed["candidate_id"], "feature_extraction_identity":TERMINAL["sha256"],
            "feature_artifact":ARTIFACTS[parent+".features.private.npz"],
            "head_artifact":ARTIFACTS["head_weights.private.npz"],
            "feature_extractor_sha256":terminal["extractor_sha256"],
            "admission_receipt_sha256":protocol["admission_receipt_sha256"],
            "numeric_result_identity":PINS["numeric_result"], "new_basis_result_identity":PINS["new_basis_result"],
            "target_rule":"Frozen true-class logit raised to max(old true logit, max frozen competitor + 0.01)",
            "residual_rule":"target minus ideal F64 parent row logit", "projection_diagnostic":diagnostic,
            "reference_physical_regularizer":1.0, "reference_physical_prior":"zero",
            "physical_prior_status":"PENDING_INDEPENDENT_SOURCE_VERIFICATION",
            "source_metric_scope":"M_f64=B.T@B is reference only, no verified prior applied",
            "stored_global_weight_hex":float(weights[0]).hex(), "local_weight_renormalization":False,
            "new_model_loads":0, "new_model_forwards":0, "training_steps":0}
        buffer = io.BytesIO()
        np.savez(buffer,**arrays,metadata_json=np.frombuffer(canonical(metadata),dtype=np.uint8))
        raw = buffer.getvalue()
        spec = write_new(args.output/(parent+".full_projected.private.npz"),raw)
        with np.load(io.BytesIO(raw),allow_pickle=False) as saved:
            need(set(saved.files)==set(arrays)|{"metadata_json"}, "Prepared NPZ roster")
            need(saved["metadata_json"].tobytes()==canonical(metadata), "Prepared metadata changed")
            need(all(array_identity(saved[name])==metadata["projection_array_ids"][name] for name in arrays),
                 "Prepared saved arrays changed")
        # Local reference only; neither this metric nor B is a phase-one cloud input.
        buffer = io.BytesIO()
        np.savez(buffer,basis=problem.basis,reference_metric=problem.metric,physical_features=h,physical_protection=k)
        physical_spec = write_physical_member(args.physical_archive, parent+".physical_reference.private.npz", buffer.getvalue())
        report["private_artifacts"].extend([spec,physical_spec])
        report["parents"][parent] = {
            "generation_status":status,"basis_sha256":array_identity(problem.basis),
            "reference_problem_sha256":digest_object(desc),
            "projection_array_ids":metadata["projection_array_ids"],
            "source_metadata_sha256":digest_object(metadata), "source_identity":metadata["source_identity"],
            "source_array_identities":problem.provenance["source_arrays"],
            "projected_input":spec,"physical_reference":physical_spec,
            "reduction":diagnostic,
            "cost":{"wall_seconds":time.monotonic()-pw,"cpu_seconds":time.process_time()-pc}}
    need("torch" not in sys.modules, "Torch imported during preparation")
    report["status"] = "COMPLETED_FIXED_Q224_PREPARATION" if same_all else "NEW_BASIS_GENERATION_REVIEW_REQUIRED"
    report["all_existing_basis_identities_matched"] = same_all
    report["cost"] = {"entry_wall_seconds":time.monotonic()-w0,"entry_cpu_seconds":time.process_time()-c0}


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--task-root",type=Path,required=True)
    parser.add_argument("--durable-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--physical-archive",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False); os.chmod(args.output,0o700)
    report={"schema":"pft.full-q224-source-preparation.v1","status":"STARTED",
        "storage_variant":"recovery-r1-original-physical-npz-in-zip",
        "execution_provenance":"New bounded recovery attempt, not original execution",
        "source_sha256":identity(Path(__file__).read_bytes())["sha256"],
        "new_model_loads":0,"new_model_forwards":0,"training_steps":0,
        "all_840_records_executed":False,"physical_prior_applied":False}
    try:
        execute(args,report)
    except BaseException as error:
        report.update(status="FAILED",error_type=type(error).__name__,error=str(error),
                      traceback=traceback.format_exc())
    finally:
        report["process_cpu_seconds"]=time.process_time()
        report["max_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        report["limits"]={key:list(resource.getrlimit(getattr(resource,key))) for key in
                          ("RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE")}
        write_new(args.output/"PREPARATION.private.json",canonical(report))
    print(json.dumps({"status":report["status"],"new_model_forwards":0,
                      "parents_prepared":len(report.get("parents",{}))}))
    sys.exit(0 if report["status"]=="COMPLETED_FIXED_Q224_PREPARATION" else 1)

