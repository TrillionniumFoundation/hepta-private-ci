"""Read-only public-metadata audit of the single fixed content-gradient run.
No Torch import, checkpoint deserialization, model/native call, or scalar solve.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback
import zipfile
from collections import Counter, defaultdict

BASE = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
ROOT = BASE / "execution/content_ndu_gradient_actual_rog_v1/public_review"
OUTPUT = BASE / "natural_inputs/content_ndu_gradient_actual_review_v1"
CHECKS = []
IDENTITIES = {}
DETAILS = {}


def check(name, condition):
    CHECKS.append({"check": name, "passed": bool(condition)})


def identity(path):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            size += len(block)
            digest.update(block)
    return {"bytes": size, "sha256": digest.hexdigest()}


def read(name):
    p = ROOT / name
    record = identity(p)
    IDENTITIES[name] = record
    return json.loads(p.read_bytes())


def close(a, b, atol=1e-15, rtol=1e-12):
    return math.isfinite(a) and math.isfinite(b) and abs(a-b) <= atol+rtol*max(abs(a),abs(b))


def group(name):
    return ("input_encoder" if name.startswith("stem.input_projection.") else
            "output_decoder" if name.startswith("decoder.") else "recurrent_or_mlp_body")


def audit():
    q = read("results/QUALIFICATION.json")
    run = read("RUN_RECEIPT.json")
    rog = read("ROG_RUN_RECEIPT.json")
    review = read("ARTIFACT_REVIEW.json")
    artifacts = read("ARTIFACT_MANIFEST.json")
    check("exact_qualification_identity", IDENTITIES["results/QUALIFICATION.json"] == {
        "bytes": 67358, "sha256": "f353c465399270c6466348a18eb3d23d6b2f5fd6516d7ffd5155e5ffc49c5dc9"})
    check("exact_run_identity", IDENTITIES["RUN_RECEIPT.json"] == {
        "bytes": 21190, "sha256": "a7d8f4e98ad393cfa5c55276eb7eadaf9c7ab4aa9aeb46080a294bd6121e9d13"})
    check("one_execution", run["scientific_execution_attempts"] == rog["scientific_execution_attempts"] == 1)
    check("authoritative_success", rog["state"] == "succeeded" and rog["exit_code"] == 0 and not rog["timed_out"])
    check("job_identity", rog["authoritative_job_id"] == "1a2c420f58d-49c7-1b12b")
    check("source_freeze_v2", q["source_freeze_sha256"] == "c1f49eea407b7da4b44d3ce1bf57f8ca247a9c938f3b00a1762178b73ae86761")
    check("original_batch_identity", q["input_manifest_sha256"] == "3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b")
    check("no_updates_or_native", q["training_updates"] == run["training_updates"] == rog["training_updates"] == 0
          and q["native_calls"] == run["native_calls"] == rog["native_calls"] == 0)
    check("scope_not_widened", q["initial_state_is_fixed_point_five"] and q["separate_modality_utility_units"]
          and q["batch4_atoms_are_training_examples"] and not any(q[k] for k in (
              "learned_input_to_initial_state_claim","quality_advantage_claim","shared_multimodal_context_claim","full_training_error_bound_claim")))
    check("guards", set(q["guards"]) == {"sources_unchanged","prerequisites_unchanged","inputs_unchanged","global_rng_unchanged"}
          and all(q["guards"].values()))
    for family in ("SOURCE","INPUT","ACTUAL_DEPENDENCIES"):
        before = read("results/"+family+"_BEFORE.json")
        after = read("results/"+family+"_AFTER.json")
        check(family+"_before_after", before == after)
    check("14_scientific_inputs", len(read("results/SOURCE_BEFORE.json")) == 14)
    check("8_private_inputs", len(read("results/INPUT_BEFORE.json")) == 8)
    check("31_packet_sources", len(run["source_before"]) == 31 and run["source_before"] == run["source_after"])
    check("input_mapping", run["input_before"] == run["input_after"] == run["provided_input_after"]
          == read("results/INPUT_BEFORE.json"))
    check("dependency_mapping", run["execution_dependency_manifest"] == run["execution_dependency_manifest_after"]
          and run["execution_dependency_manifest"]["sha256"] == q["dependency_manifest_sha256"])
    members = review["public_member_files"]
    check("56_public_members", len(members) == review["public_archive_members"] == 56)
    prohibited = {".pt",".db",".sqlite",".npz",".npy",".u8",".s16le",".u32le",".jpg",".png",".wav"}
    for name, expected in members.items():
        rel = Path(name)
        check("public_path:"+name, not rel.is_absolute() and ".." not in rel.parts and rel.suffix not in prohibited)
        check("public_identity:"+name, identity(ROOT/rel) == expected)
    expected_tree = set(members) | set(review["public_sidecars"]) | {"ARTIFACT_REVIEW.json"}
    check("exact_public_tree", {str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file()} == expected_tree)
    for name, expected in run["source_before"].items():
        check("packet_source:"+name, identity(ROOT/"sources"/name) == expected)
    for name, expected in read("results/SOURCE_BEFORE.json").items():
        check("scientific_source:"+name, identity(ROOT/"sources/science_repo"/name) == expected)
    check("archives_single_public_eight_private", len(artifacts["archives"]) == len(review["archives"]) == 9)
    private_tensors = {}
    for key, observed in review["archives"].items():
        declared = artifacts["archives"][key]
        check("archive_identity:"+key, identity(Path(observed["path"])) == {"bytes": observed["bytes"],"sha256":observed["sha256"]})
        check("archive_manifest:"+key, all(observed[k] == declared[k] for k in ("bytes","sha256","members")))
        check("archive_bound:"+key, observed["bytes"] <= 4194304 and declared["within_single_artifact_cap"])
        check("original_crc_receipt:"+key, observed["crc_verified"] and observed["all_members_match_original"])
        with zipfile.ZipFile(observed["path"]) as archive:
            infos = archive.infolist()
            check("central_names:"+key, len(infos) == len({z.filename for z in infos}) == len(observed["members"])
                  and {z.filename for z in infos} == set(observed["members"]))
            for info in infos:
                check("central_size:"+key+":"+info.filename, info.file_size == observed["members"][info.filename]["bytes"]
                      and not info.flag_bits & 1)
        if key not in ("public","inputs"):
            for name, record in observed["members"].items():
                check("private_member_name:"+name, name.startswith("private/") and Path(name).suffix == ".pt")
                private_tensors[name.removeprefix("private/")] = record
    check("38_tensor_identities", private_tensors == q["private_tensor_files"] and len(private_tensors) == 38)
    check("38_plus_8_private", review["private_tensor_members"] == 38 and review["private_input_members"] == 8)
    check("ten_artifacts", review["user_artifact_count"] == 10)
    check("archive_total", sum(v["bytes"] for v in artifacts["archives"].values()) == artifacts["total_archive_bytes"]
          == review["all_archive_bytes"] == 16204660 and review["all_archive_bytes"] <= 100663296)
    check("no_private_public_or_retry", not artifacts["public_archive_contains_private_tensor_data"]
          and not artifacts["scientific_retry_performed"] and review["scientific_reruns"] == 0)
    check("quiescence_before_hashes", run["whole_tree_quiescent_before_artifact_io"]
          and review["whole_tree_quiescent_before_readback"] and artifacts["whole_tree_quiescence_checked_before_this_function"])
    meter = read("results/FORWARD_METER.json")
    rows = meter["rows"]
    check("476_hook_records", len(rows) == 476 and [r["index"] for r in rows] == list(range(476)))
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["stage"]].append(row)
    expected = dict(full_forward_entries=28,full_forward_completed=28,stem_entries=28,decoder_entries=28,
                    completed_block_events=10304,completed_dense_macs=69357568,completed_output_tensor_bytes=2186240)
    recomputed = {
        "full_forward_entries":sum(r["event"] == "model_enter" for r in rows),
        "full_forward_completed":sum(r["event"] == "model_complete" for r in rows),
        "stem_entries":sum(r["event"] == "stem_enter" for r in rows),
        "decoder_entries":sum(r["event"] == "decoder_enter" for r in rows),
        "completed_block_events":sum(r.get("events",0) for r in rows),
        "completed_dense_macs":sum(r.get("macs",0) for r in rows),
        "completed_output_tensor_bytes":sum(r.get("output_bytes",0) for r in rows),
    }
    check("recomputed_physical_work", recomputed == meter["counts"] == q["actual_forward_counts"]
          == q["expected_forward_counts"] == run["actual_forward_counts"] == rog["actual_forward_counts"] == expected)
    labels = ["base"]+[f"fd_{g}_{h}_{sign}" for g in range(3) for h in range(2) for sign in ("plus","minus")]+["restored"]
    check("28_complete_model_stages", set(grouped) == {kind+"."+label+".enter" for kind in ("image","speech") for label in labels})
    for stage, items in grouped.items():
        kind = items[0]["kind"]
        check("events:"+stage, Counter(r["event"] for r in items) == {
            "model_enter":1,"stem_enter":1,"linear_complete":11,"block_complete":2,"decoder_enter":1,"model_complete":1})
        check("macs:"+stage, sum(r.get("macs",0) for r in items) == 4*(312832 if kind=="image" else 925696))
        check("block_events:"+stage, sum(r.get("events",0) for r in items) == 8*(28 if kind=="image" else 64))
        check("output_bytes:"+stage, sum(r.get("output_bytes",0) for r in items) == 4*8*(784 if kind=="image" else 4096))
        check("root_order:"+stage, items[0]["event"] == "model_enter" and items[-1]["event"] == "model_complete")
    trace = read("results/IMPLICIT_TRACE.json")["records"]
    forwards = [r for r in trace if r["phase"] == "forward"]
    backwards = [r for r in trace if r["phase"] == "backward"]
    check("28_scalar_forwards_2_backwards", len(trace)==30 and len(forwards)==28 and len(backwards)==2)
    for i, record in enumerate(forwards):
        check("scalar_forward:"+str(i), record["status"]=="SUCCEEDED" and record["atoms"]==4
              and record["scalar_iterations"]==80 and math.isfinite(record["residual"]) and abs(record["residual"])<=2e-12)
    for i, record in enumerate(backwards):
        check("scalar_backward:"+str(i), record["status"]=="SUCCEEDED" and record["atoms"]==4
              and record["scalar_iterations"]==0 and abs(record["logit_gradient_sum"])<=2e-12)
    check("explicit_work_counts", q["scalar_iterations"]==2240 and q["neural_root_entries"]==56
          and q["backward_calls"] == {"implicit_attempts":2,"implicit_completed":2,"chain_attempts":2,"chain_completed":2})
    partial_file = ROOT/"results/PARTIAL.jsonl"
    IDENTITIES["results/PARTIAL.jsonl"] = identity(partial_file)
    partial = [json.loads(s) for s in partial_file.read_text().splitlines()]
    check("82_durable_events", len(partial)==82 and [p["index"] for p in partial]==list(range(82)))
    check("partial_final_agrees", partial[-1]["stage"]=="final_fixed_gates"
          and partial[-1]["detail"]=={"passed":True,"counts_match":True} and partial[-1]["meter"]==expected)
    for left,right in zip(partial,partial[1:]):
        check("partial_time:"+str(right["index"]), right["elapsed_seconds"]>=left["elapsed_seconds"])
        if left["meter"] is not None and right["meter"] is not None:
            check("partial_counts:"+str(right["index"]), all(right["meter"][k]>=left["meter"][k] for k in expected))
    partial_map = {r["stage"]:r for r in partial if r["stage"].endswith(".complete")}
    summaries = []
    check("two_fixed_modalities", [r["kind"] for r in q["reports"]]==["image","speech"])
    for index, report in enumerate(q["reports"]):
        kind = report["kind"]
        check(kind+":standalone_report", report==read("results/"+kind+".QUALIFICATION.json"))
        base = read("results/"+kind+".BASE_GRADIENTS.json")
        for key in ("parameter_gradients","path_gradients","chain","continuation_derivative_formula"):
            check(kind+":base_evidence:"+key, base[key]==report[key])
        check(kind+":base_saved_before_fd", base["status"]=="STARTED" and base["fd_sides"]==[] and base["directions"]==[])
        for key in ("passed","actual_graph_paths_passed","exact_parameters_restored","active_flags_unchanged",
                    "inactive_parameter_grad_buffers_empty","restored_forward_bitwise"):
            check(kind+":"+key, report[key] is True)
        check(kind+":state_and_updates", report["status"]=="COMPLETED" and report["optimizer_steps"]==0
              and report["model"]["fixed_initial_boundary"]==report["model"]["fixed_initial_ready"]==.5)
        check(kind+":partial_finished", partial_map[kind+".complete"]["detail"]=={"passed":True})
        schema = report["model"]["actual_state_dict_schema"]
        active = {r["name"]:r for r in schema if r["active"]}
        check(kind+":22_tensor_schema", len(schema)==22 and len(active)==18
              and all(r["original_dtype"]=="float32" and r["execution_dtype"]=="float64" for r in schema))
        allocated = sum(math.prod(r["shape"]) for r in schema)
        active_count = sum(math.prod(r["shape"]) for r in active.values())
        check(kind+":parameter_counts", (allocated,active_count)==((68592,66480) if kind=="image" else (285024,282912))
              and allocated-active_count==2112)
        params = report["parameter_gradients"]["tensors"]
        check(kind+":active_gradient_set", set(params)==set(active))
        for name, value in params.items():
            check(kind+":gradient:"+name, value["present"] and value["finite"] and value["dtype"]=="torch.float64"
                  and value["shape"]==active[name]["shape"] and math.isfinite(value["squared_l2"]) and value["squared_l2"]>=0)
        for label,value in report["parameter_gradients"]["squared_l2_by_group"].items():
            observed = sum(v["squared_l2"] for name,v in params.items() if group(name)==label)
            check(kind+":gradient_norm:"+label, value>0 and close(value,observed))
        paths = report["path_gradients"]
        check(kind+":nine_graph_paths", set(paths)=={"input","reconstruction","encoded","latent","continuation","state.0","state.1","state.2","state.3"})
        for name, value in paths.items():
            check(kind+":path:"+name, value["present"] and value["finite"] and value["dtype"]=="torch.float64"
                  and math.isfinite(value["squared_l2"]) and value["squared_l2"]>0)
        if kind=="speech":
            check("speech:exact_padding_derivatives", report["padding_input_and_output_derivatives_zero"] is True)
        chain = report["chain"]
        check(kind+":chain_gate", chain["passed"] and chain["atol"]==2e-12 and chain["rtol"]==2e-10)
        check(kind+":chain_tensor_names", {r["name"] for r in chain["tensors"]}==set(active) and len(chain["tensors"])==18)
        for item in chain["tensors"]:
            check(kind+":chain_tensor:"+item["name"], item["passed"] and item["l2_diff"]==item["max_absolute_error"]==0)
        for label, value in chain["by_group"].items():
            tensor_rows = [r for r in chain["tensors"] if group(r["name"])==label]
            check(kind+":chain_group:"+label, value["all_differences_finite"] and value["tensor_count"]==len(tensor_rows)
                  and value["l2_diff"]==math.hypot(*(r["l2_diff"] for r in tensor_rows))
                  and value["max_abs_diff"]==max(r["max_absolute_error"] for r in tensor_rows))
        y,u = report["continuation"],report["utility"]
        mean = sum(y)/4
        variance = sum((z-mean)**2 for z in y)/4
        rhs = mean-.1*(math.sqrt(1+variance)-1)
        residual = 1.02*u+.005*math.log(math.cosh(u))-rhs
        check(kind+":root_residual", math.isfinite(u) and len(y)==4 and all(-4<=z<=0 for z in y) and abs(residual)<=2e-12)
        alpha = [.25*(1-.1*(z-mean)/math.sqrt(1+variance))/(1.02+.005*math.tanh(u)) for z in y]
        derivative = report["continuation_derivative_formula"]
        check(kind+":alpha_formula", derivative["passed"] and all(close(a,b,2e-12,2e-10)
              for values in (derivative["actual"],derivative["expected"]) for a,b in zip(alpha,values)))
        check(kind+":backward_mass", close(sum(alpha),backwards[index]["continuation_mass"],2e-12,2e-10))
        check(kind+":fixed_directions", [d["group"] for d in report["directions"]]
              ==["input_encoder","recurrent_or_mlp_body","output_decoder"]
              and [d["seed"] for d in report["directions"]] == ([3101,3102,3103] if kind=="image" else [3111,3112,3113]))
        side_map = {r["label"]:r for r in report["fd_sides"]}
        check(kind+":twelve_fd_sides", len(report["fd_sides"])==len(side_map)==12 and report["fixed_direction_checks"]==6)
        errors = []
        weak = []
        for gi,direction in enumerate(report["directions"]):
            check(kind+":two_steps:"+str(gi), [r["step"] for r in direction["steps"]]==[2**-10,2**-12])
            for hi,step in enumerate(direction["steps"]):
                fd = (step["sides"]["plus"]-step["sides"]["minus"])/(2*step["step"])
                error = abs(direction["autodiff"]-fd)
                tolerance = 2e-8+2e-4*max(abs(direction["autodiff"]),abs(fd))
                label = f"{kind}:fd:{gi}:{hi}"
                check(label+":identity", step["step_hex"]==float.hex(step["step"])
                      and step["finite_difference"]==fd and step["absolute_error"]==error
                      and step["tolerance"]==tolerance)
                check(label+":gate", step["passed"] == (error<=tolerance) and step["passed"])
                check(label+":weak", step["weak_direction"] == (max(abs(direction["autodiff"]),abs(fd))<1e-7))
                for sign,name in ((1,"plus"),(-1,"minus")):
                    side = side_map[f"fd_{gi}_{hi}_{name}"]
                    check(label+":"+name, side["utility"]==step["sides"][name]
                          and side["step"]==step["step"] and side["sign"]==sign)
                    emitted = partial_map[f"{kind}.fd_{gi}_{hi}_{name}.complete"]["detail"]
                    check(label+":partial:"+name, emitted["utility"]==side["utility"])
                emitted_pair = [r for r in partial if r["stage"]==kind+".fd_pair_retained"
                                and r["detail"]["group"]==direction["group"] and r["detail"]["step"]==step["step"]]
                check(label+":pair_saved", len(emitted_pair)==1 and emitted_pair[0]["detail"]==dict(group=direction["group"],**step))
                errors.append(error)
                weak.append(step["weak_direction"])
        check(kind+":bitwise_restore_reported", partial_map[kind+".base.complete"]["detail"]["utility"]
              == partial_map[kind+".restored.complete"]["detail"]["utility"] == u
              and partial_map[kind+".base.complete"]["detail"]["continuation"]
              == partial_map[kind+".restored.complete"]["detail"]["continuation"] == y)
        losses = [(-.25-z)/(1 if kind=="image" else .5) for z in y]
        summaries.append({"kind":kind,"utility_in_separate_declared_units":u,"continuation":y,
            "derived_per_example_mse":losses,"derived_mean_mse":sum(losses)/4,"root_residual_recomputed":residual,
            "group_squared_l2":report["parameter_gradients"]["squared_l2_by_group"],
            "chain_group_differences":chain["by_group"],"fd_max_absolute_error":max(errors),
            "fd_weak_count":sum(weak),"fixed_fd_checks":len(errors),"checkpoint_parameters":allocated,
            "active_parameters":active_count,"inactive_parameters":allocated-active_count})
    environment = q["environment"]
    check("qualified_environment", environment["python"]=="3.12.3" and environment["torch"]=="2.9.1+cpu"
          and environment["device"]=="cpu" and environment["dtype"]=="float64"
          and environment["torch_threads"]==environment["interop_threads"]==1)
    check("actual_one_affinity_and_16GiB_AS", len(environment["affinity"])==1
          and environment["per_process_rlimit_as"]==[17179869184,17179869184]
          and environment["affinity"]==run["resources"]["affinity"])
    check("no_aggregate_memory_claim", environment["whole_tree_memory_cap_claim"] is False
          and rog["aggregate_memory_enforcement_proven_by_this_receipt"] is False
          and run["resources"]["whole_tree_memory_cap_claim"] is False)
    check("fixed_time_boundaries", environment["internal_acceptance_seconds"]==180
          and environment["external_scientific_tree_seconds"]==240 and environment["external_H_timeout_seconds"]==600)
    supervision = run["supervision"]
    check("ECHILD_quiescence", supervision["passed"] and supervision["subreaper_readback"]
          and supervision["complete_tree_quiescent"] and supervision["cleanup"]["complete"]
          and supervision["scientific_exit_code"]==0 and not supervision["scientific_timeout"])
    check("time_layers", q["elapsed_seconds"]<=supervision["scientific_seconds"]
          <=run["elapsed_through_supervision_seconds"]<=rog["timing"]["whole_transport_seconds"])
    check("no_preservation_errors", run["preservation_errors"]==run["artifact_errors"]==[]
          and run["transport_error"] is None and artifacts["archive_error"] is None)
    check("success_reports_consistent", q["passed"] and run["passed"] and rog["scientific_passed"]
          and review["passed"] and artifacts["passed"] and read("results/ENTRY_RECEIPT.json")["status"]=="PASSED")
    check("environment_file_matches", read("results/ENVIRONMENT.json")==environment)
    for name,before in list(IDENTITIES.items()):
        check("review_input_unchanged:"+name, identity(ROOT/name)==before)
    DETAILS.update(modalities=summaries,physical_counts=recomputed,partial_records=len(partial),
        model_hook_records=len(rows),scalar_forward_records=len(forwards),scalar_backward_records=len(backwards),
        timing=rog["timing"],resources=run["resources"],private_tensor_count=38,public_member_count=56,
        private_tensor_deserializations=0,read_only_hashes_and_zip_central_directory_only=True,
        original_crc_qualification_is_runtime_receipt_not_rerun=True,
        previous_reader_schema_failure={"job_id":"1a2c428a7fd-49c7-1b1f2",
            "error":"AttributeError in metadata display: archives is a dict, not a list",
            "science_modified_or_rerun":False,"corrected_metadata_reader_job":"1a2c429d024-49c7-1b20a"})


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True,exist_ok=True)
    error = None
    try:
        audit()
    except BaseException:
        error = traceback.format_exc()
    result = {"schema":"hepta.content-gradient-independent-actual-audit.v1",
        "status":"READ_ONLY_EXISTING_EVIDENCE","passed":error is None and all(r["passed"] for r in CHECKS),
        "check_count":len(CHECKS),"failed_checks":[r for r in CHECKS if not r["passed"]],
        "checks":CHECKS,"source_identities":IDENTITIES,"details":DETAILS,"unexpected_audit_error":error,
        "model_calls":0,"native_calls":0,"checkpoint_or_tensor_deserializations":0,"scientific_reruns":0}
    data=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    path=OUTPUT/"ACTUAL_PUBLIC_AUDIT_V1.json"
    path.write_bytes(data)
    print(json.dumps({"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
        "passed":result["passed"],"check_count":len(CHECKS),"failed_checks":result["failed_checks"],
        "unexpected_audit_error":error,"details":DETAILS},sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
