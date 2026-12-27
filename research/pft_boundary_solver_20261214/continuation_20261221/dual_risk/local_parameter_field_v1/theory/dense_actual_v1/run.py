"""Prospective actual evaluation of one archived F64 dense field; no fitting."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "2"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_files(base, mapping):
    result = {}
    for name, expected in mapping.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("manifest path is not relative and contained")
        path = base / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("manifest file absent or not regular: "+name)
        observed = file_sha(path)
        if observed != expected:
            raise ValueError("manifest hash differs: "+name)
        result[name] = {"sha256": observed, "bytes": path.stat().st_size}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--candidate-dir", required=True, type=Path)
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--max-seconds", type=int, default=540)
    args = parser.parse_args()
    if not 1 <= args.max_seconds <= 600:
        raise ValueError("actual observation budget must be at most 600 seconds")
    actual = Path(__file__).resolve().parent
    family, study = actual.parent.parent, actual.parent.parent.parent
    manifest_path = actual / "MANIFEST.json"
    if file_sha(manifest_path) != args.manifest_sha256:
        raise ValueError("actual source manifest identity differs")
    manifest = json.loads(manifest_path.read_text())
    sources = verify_files(study, manifest["source_sha256"])
    inputs = verify_files(study, manifest["input_sha256"])
    candidate_files = verify_files(args.candidate_dir, manifest["candidate_sha256"])
    sys.path[:0] = [str(actual), str(family/"theory/dense_field_amplitude_v1"),
                   str(family/"actual_v1"), str(study/"fresh64")]
    import numpy as np
    from evidence import (array_record, exact_words, panel_metrics, path_metrics,
                          save_npz, write_new, phase)
    from dense_field import DenseLocalParameterField
    from observations import (FieldTiming, field_panel, free_greedy,
                              routing_snapshot, routing_summary)
    from dense_observations import save_dense_observation
    from dense_data import old_inputs, draw_future
    from runtime import load_model, restore_all
    gates = json.loads((actual/"PROTOCOL.json").read_text())
    profile = json.loads((study/"fresh64/RUNTIME_PROFILE.json").read_text())
    if args.max_seconds != gates["model_observation_max_seconds"]:
        raise ValueError("the frozen observation deadline must be used")
    args.output.mkdir(parents=True, exist_ok=False)
    out = args.output
    start, cpu_start = time.monotonic(), time.process_time()
    deadline = start+args.max_seconds
    phases, timer = {}, FieldTiming()
    runtime = snapshot = before_routes = field = coefficient_before = None
    geometry_before = {}
    result = {"schema": "pft.fixed-dense-field.actual.v1", "completed": False,
        "all_scientific_checks": False, "manifest_sha256": args.manifest_sha256,
        "sources": sources, "inputs": inputs, "candidate_files": candidate_files,
        "protocol": gates, "phases": phases, "panels": {},
        "fitting_calls": 0, "automatic_differentiation_calls": 0,
        "candidate_selection_using_future": False, "future_replacements": 0,
        "new_population_confidence_claim": False,
        "model_weight_disk_writes": 0, "scope": gates["scope"]}
    write_new(out/"RUNNING.json",{"manifest_sha256":args.manifest_sha256,
        "completed":False,"all_scientific_checks":False,"automatic_retry":False})
    fatal = None
    pending, pending_stage = {}, None
    def capture_observation(hidden,old,labels,new=None,info=None,extra=None):
        values={"hidden":hidden,"parent_logits":old,"labels":labels}
        if new is not None:
            values["candidate_logits"]=new
        if info is not None:
            values.update({"field_"+k:v for k,v in info.items()})
        if extra is not None:
            values.update({"extra_"+k:v for k,v in extra.items()})
        return values
    try:
        with phase(phases, "candidate_and_model_file_verification"):
            fit = json.loads((args.candidate_dir/"RESULTS.json").read_text())
            bound = json.loads((family/"theory/dense_field_amplitude_v1/run_v1/RESULTS.json").read_text())
            if (fit["complete"] is not True or fit["scientific_success"] is not False
                    or fit["arms"]["dense_mixed"]["all_checks"] is not True
                    or not all(fit["arms"]["dense_mixed"]["checks"].values())
                    or bound["all_exact_arithmetic_checks_passed"] is not True
                    or bound["candidate_key"] != "dense_mixed"
                    or bound["source_manifest_sha256"] != gates["bound_source_manifest_sha256"]):
                raise ValueError("fixed representation admission differs")
            with np.load(args.candidate_dir/"CANDIDATES.npz",allow_pickle=False) as f:
                coefficients = f["dense_mixed"]
            if (coefficients.shape != (33,50304) or coefficients.dtype != np.float64
                    or not np.isfinite(coefficients).all()
                    or array_record(coefficients)["sha256"] != gates["candidate_array_sha256"]
                    or bound["candidate_array_sha256"] != gates["candidate_array_sha256"]):
                raise ValueError("archived full-vocabulary coefficient identity differs")
            with np.load(family/"cloud_fit_v1/run_v1/FIELD.npz",allow_pickle=False) as f:
                centers,radii2 = f["centers"],f["radii2"]
                fit_prompt,fit_targets = f["prompt"].copy(),f["targets"].copy()
                if (centers.shape != (33,128) or centers.dtype != np.float32
                        or radii2.shape != (33,) or radii2.dtype != np.float64
                        or not np.array_equal(f["labels"],fit_targets)):
                    raise ValueError("fixed geometry or teacher-label identity differs")
                field = DenseLocalParameterField(centers,radii2,coefficients)
            coefficient_before = array_record(field.coefficients)
            geometry_before = {k:array_record(getattr(field,k))
                               for k in ("centers","radii2","norms2")}
            panels,prompt,targets,writable,cached_teacher_hidden,cached_teacher_selected = old_inputs(study,family)
            if (not np.array_equal(prompt,fit_prompt) or not np.array_equal(targets,fit_targets)
                    or not exact_words(centers,cached_teacher_hidden)):
                raise ValueError("actual task or fitted centers differ")
            result["model_files"] = verify_files(args.model_path,profile["model_files"])
            if platform.python_version() != profile["python"] or any(
                    importlib.metadata.version(k)!=v for k,v in profile["packages"].items()):
                raise ValueError("pinned environment differs before future draw")
            result["representation"] = {
                "candidate_key":"dense_mixed","array":coefficient_before,
                "old_run_scientific_success":False,"old_primary_replaced":False,
                "new_coefficient_fit":False,"cached_intermediate_all_checks":True,
                "cached_energy":fit["arms"]["dense_mixed"]["energy"],
                "cached_lower":fit["arms"]["dense_mixed"]["floating_domain_lower"],
                "cached_stationarity":fit["arms"]["dense_mixed"]["stationarity"],
                "cached_path_probability_f32":fit["arms"]["dense_mixed"]["f32_path"],
                "full_vocabulary_coefficients":True,"coefficient_dtype":"float64",
                "output_dtype":"float32","global_G_from_exact_bound":
                    bound["global_native_oscillation_integer_upper"],
                "global_G_is_conditional_on_declared_arithmetic":True}
            if result["representation"]["global_G_from_exact_bound"] != gates["global_G"]:
                raise ValueError("published amplitude bound differs from actual protocol")
        with phase(phases, "future_iid64_draw_after_freeze"):
            future,provenance = draw_future(args.corpus,args.model_path/"tokenizer.json",gates,out)
            panels["future_iid64"] = future
            result["future_panel_provenance"] = provenance
            result["evaluation_inputs"] = save_npz(out,"EVALUATION_INPUTS.npz",
                {"prompt":prompt,"targets":targets,"original_writable":writable},gates["output_bytes"])
        with phase(phases, "model_load"):
            runtime, snapshot, head = load_model(args.model_path, profile, deadline)
            before_routes = routing_snapshot(runtime)
            result["parent_state_before"] = runtime.state_digest()
            result["backbone_state_before"] = runtime.state_digest(exclude_head=True)
            result["head_before"] = array_record(head)
        result["software"] = {"python": platform.python_version(),
            "packages": {k: importlib.metadata.version(k) for k in
                ("numpy", "scipy", "torch", "transformers", "tokenizers")},
            "torch_threads": runtime.torch.get_num_threads(),
            "torch_interop_threads": runtime.torch.get_num_interop_threads(),
            "deterministic_algorithms": runtime.torch.are_deterministic_algorithms_enabled(),
            "device": str(runtime.model.embed_out.weight.device),
            "attention": "eager", "use_cache": False}
        for name,(contexts,labels) in panels.items():
            with phase(phases,"panel_"+name,runtime):
                if name == "future_iid64":
                    hidden,old = runtime.sequence(list(contexts),"future_iid64_batch1")
                    pending_stage=name
                    pending=capture_observation(hidden,old,labels,extra={"contexts":contexts})
                    new,info = timer.apply(field,hidden,old)
                else:
                    hidden,old,new,info = field_panel(runtime,field,timer,contexts)
                pending_stage=name
                pending=capture_observation(hidden,old,labels,new,info,{"contexts":contexts})
                result["panels"][name] = save_dense_observation(
                    out,name,hidden,old,new,labels,writable,field,info,
                    gates["output_bytes"],{"contexts":contexts})
                pending,pending_stage={},None
        with phase(phases, "teacher_actual_prefixes", runtime):
            hidden, old = runtime.teacher(prompt, targets)
            pending_stage="teacher"
            pending=capture_observation(hidden,old,targets,extra={"prompt":prompt,"targets":targets})
            new, info = timer.apply(field, hidden, old)
            pending=capture_observation(hidden,old,targets,new,info,{"prompt":prompt,"targets":targets})
            teacher_prefixes = [np.r_[prompt,targets[:i]] for i in range(len(targets))]
            teacher_extra = {"prefix_flat":np.concatenate(teacher_prefixes),
                "prefix_offsets":np.r_[0,np.cumsum([len(x) for x in teacher_prefixes])].astype(np.int64)}
            pending.update({"extra_"+k:v for k,v in teacher_extra.items()})
            result["teacher"] = save_dense_observation(
                out,"teacher",hidden,old,new,targets,writable,field,info,
                gates["output_bytes"],teacher_extra)
            pending,pending_stage={},None
            result["teacher"]["path"] = path_metrics(new, targets, gates["path_floor"])
            result["teacher"]["design_951_path"] = path_metrics(new,targets,gates["design_path_probability"])
            result["teacher"]["all_target_top1"] = bool(np.array_equal(new.argmax(1), targets))
            result["teacher"]["parent_path"] = path_metrics(old, targets, gates["path_floor"])
            result["teacher"]["cached_hidden_bitwise_equal"] = exact_words(hidden, cached_teacher_hidden)
            result["teacher"]["max_abs_cached_hidden_difference"] = float(
                np.max(np.abs(hidden.astype(float)-cached_teacher_hidden.astype(float))))
            result["teacher"]["max_abs_cached_selected_logit_difference"] = float(
                np.max(np.abs(old[:, writable].astype(float)-cached_teacher_selected.astype(float))))
        with phase(phases,"baseline_free_greedy",runtime):
            hidden,old,new,generated,prefixes,trace,unused = free_greedy(
                runtime,prompt,None,timer,gates["maximum_generation_steps"],gates["eos_token"])
            pending_stage="baseline_greedy"
            pending=capture_observation(hidden,old,generated,new,extra=prefixes)
            arrays={"hidden":hidden,"parent_logits":old,"generated":generated}
            arrays.update(prefixes)
            result["baseline_greedy"] = {
                "trace":trace,"generated_tokens":generated.tolist(),
                "exact_sequence_including_eos":bool(np.array_equal(generated,targets)),
                "metrics":panel_metrics(old,old,generated),
                "arrays":save_npz(out,"baseline_greedy.npz",arrays,gates["output_bytes"])}
            pending,pending_stage={},None
        with phase(phases, "field_free_greedy", runtime):
            hidden, old, new, generated, prefixes, trace, info = free_greedy(
                runtime, prompt, field, timer, gates["maximum_generation_steps"], gates["eos_token"])
            pending_stage="field_greedy"
            pending=capture_observation(hidden,old,generated,new,info,prefixes)
            prefixes["generated"] = generated
            result["field_greedy"] = save_dense_observation(
                out,"field_greedy",hidden,old,new,generated,writable,field,info,
                gates["output_bytes"],prefixes)
            result["field_greedy"].update(trace=trace, generated_tokens=generated.tolist(),
                exact_sequence_including_eos=bool(np.array_equal(generated, targets)))
            pending,pending_stage={},None
        p,c,t = (result["panels"][key] for key in
                 ("protection16","calibration64","transfer32"))
        fullkey = "risk_half_mean_squared_full_logits"
        oldkey = "risk_half_mean_squared_original_28_columns"
        risk = (64*c[fullkey]+32*t[fullkey])/96
        risk28 = (64*c[oldkey]+32*t[oldkey])/96
        all_observations = list(result["panels"].values())+[result["teacher"],result["field_greedy"]]
        checks = {
            "teacher_path_probability_at_least_original_floor":result["teacher"]["path"]["strict_path_floor_passed"],
            "teacher_target_is_full_vocabulary_top1":result["teacher"]["all_target_top1"],
            "protection_full_logit_drift":p["max_logit_drift"]<=gates["protection_max_logit_drift"],
            "protection_max_abs_nll_change":p["max_abs_nll_change"]<=gates["protection_max_abs_nll_change"],
            "protection_top1_unchanged":p["top1_changes"]==0,
            "old96_original_28_column_risk":risk28<=gates["old96_risk_half_mean_squared"],
            "old96_additional_full_vocabulary_risk":risk<=gates["old96_risk_half_mean_squared"],
            "all_zero_gate_rows_bitwise_equal":all(v["zero_gate_bitwise_equal"] for v in all_observations),
            "all_full_vocabulary_logits_retained":all(
                v["arrays"]["arrays"]["parent_logits"]["shape"]==[v["rows"],50304]
                and v["arrays"]["arrays"]["candidate_logits"]["shape"]==[v["rows"],50304]
                for v in all_observations),
            "observed_native_oscillation_within_frozen_G":all(
                v["maximum_effective_oscillation"]<=gates["global_G"] for v in all_observations),
            "field_free_greedy_exact_including_eos":result["field_greedy"]["exact_sequence_including_eos"],
            "no_field_failures":timer.failed_calls==0}
        for name,metrics in result["panels"].items():
            checks[name+"_mean_nll_increase"] = metrics["mean_nll_change"]<=gates["panel_mean_nll_increase"]
        lb=len(result["baseline_greedy"]["generated_tokens"])
        lf=len(result["field_greedy"]["generated_tokens"])
        expected_calls=116+lb+lf
        expected_prompts=401+lb+lf
        expected_tokens=51856+128*lb+lb*(lb-1)//2+128*lf+lf*(lf-1)//2
        count=runtime.counter
        checks["exact_complete_model_call_counts"] = (
            all(count[k]==expected_calls for k in
                ("backbone_calls_started","backbone_calls","head_calls_started","head_calls"))
            and count["prompts_started"]==count["prompts"]==expected_prompts
            and count["input_tokens_started"]==count["input_tokens"]==expected_tokens)
        checks["exact_complete_field_call_counts"] = (
            timer.calls_started==timer.calls_completed==8+lf
            and timer.rows_started==timer.rows_completed==401+lf)
        result["expected_complete_counts"] = {
            "model_and_head_calls":expected_calls,"model_prompts":expected_prompts,
            "input_tokens":expected_tokens,"field_calls":8+lf,"field_rows":401+lf,
            "future_model_batch_size":1,"old_panel_model_batch_size":16}
        result["old96_risk_half_mean_squared_full_logits"]=risk
        result["old96_risk_half_mean_squared_original_28_columns"]=risk28
        result["checks"]=checks
        result["completed"]=True
    except Exception as exc:
        fatal = exc
        message = str(exc)
        for value, replacement in ((args.model_path, "<model>"), (args.corpus, "<corpus>"),
                (args.candidate_dir, "<candidate>"), (study, "<study>")):
            message = message.replace(str(value), replacement)
        result["failure"] = {"type": type(exc).__name__, "message": message}
        partial = {} if runtime is None else runtime.partial_arrays()
        if runtime is not None:
            partial.update(getattr(runtime, "rollout_partial_arrays", {}))
            if hasattr(runtime, "rollout_failure_trace"):
                result["partial_rollout_trace"] = runtime.rollout_failure_trace
        if pending:
            result["pending_observation_on_failure"]={"phase":pending_stage,
                "array_names":sorted(pending),"raw_arrays_retained":False}
            try:
                result["pending_observation_on_failure"]["array_records"] = {
                    k:array_record(v) for k,v in pending.items()}
            except Exception as metadata_error:
                result["pending_observation_on_failure"]["metadata_error"] = type(metadata_error).__name__
            partial.update({"pending_"+k:v for k,v in pending.items()})
        partial.update({"field_"+k: v for k, v in timer.failure_arrays.items()})
        if partial:
            try:
                result["partial_arrays"] = save_npz(out, "PARTIAL_FAILURE.npz", partial, gates["output_bytes"])
                if pending:
                    result["pending_observation_on_failure"]["raw_arrays_retained"]=True
            except Exception as retain_error:
                result["failure_retention_error"] = type(retain_error).__name__+": "+str(retain_error)
    finally:
        finalization_errors = {}
        checks = result.setdefault("checks", {})
        if runtime is not None and before_routes is not None:
            bytes_equal = routes_equal = False
            try:
                result["parent_state_after"] = runtime.state_digest()
                result["backbone_state_after"] = runtime.state_digest(exclude_head=True)
                bytes_equal = result["parent_state_after"] == result["parent_state_before"]
            except Exception as error:
                finalization_errors["state_readback"] = type(error).__name__+": "+str(error)
            try:
                result["routing"] = routing_summary(before_routes, routing_snapshot(runtime))
                routes_equal = result["routing"]["all_equal"]
            except Exception as error:
                finalization_errors["route_readback"] = type(error).__name__+": "+str(error)
            checks["parent_all_tensor_bytes_unchanged"] = bytes_equal
            checks["module_route_and_gradient_metadata_unchanged"] = routes_equal
            if not bytes_equal or not routes_equal:
                recovery = {"attempted": True, "original_checks_remain_failed": True}
                try:
                    restore_all(runtime, snapshot, profile["parent_state_sha256"])
                    recovery["parent_state_after_restore"] = runtime.state_digest()
                    recovery["routing_after_restore"] = routing_summary(before_routes, routing_snapshot(runtime))
                    recovery["fully_restored"] = (
                        recovery["parent_state_after_restore"] == profile["parent_state_sha256"]
                        and recovery["routing_after_restore"]["all_equal"])
                except Exception as error:
                    recovery["error"] = type(error).__name__+": "+str(error)
                    recovery["fully_restored"] = False
                result["recovery_after_failed_state_or_route_check"] = recovery
            result["model_counts"] = runtime.counter.copy()
        if field is not None and coefficient_before is not None:
            try:
                result["coefficient_after"] = array_record(field.coefficients)
                result["geometry_after"] = {k:array_record(getattr(field,k)) for k in geometry_before}
                checks["in_memory_dense_coefficients_unchanged"] = result["coefficient_after"] == coefficient_before
                checks["in_memory_geometry_unchanged"] = result["geometry_after"] == geometry_before
            except Exception as error:
                checks["in_memory_dense_coefficients_unchanged"] = False
                checks["in_memory_geometry_unchanged"] = False
                finalization_errors["field_readback"] = type(error).__name__
        post = {}
        for name, base, mapping in (
            ("sources", study, manifest["source_sha256"]),
            ("inputs", study, manifest["input_sha256"]),
            ("candidate", args.candidate_dir, manifest["candidate_sha256"]),
            ("model_files", args.model_path, profile["model_files"])):
            try:
                post[name] = {"confirmed": True, "files": verify_files(base, mapping)}
            except Exception as error:
                post[name] = {"confirmed": False, "error": type(error).__name__+": "+str(error)}
        if "future_panel_provenance" in result:
            try:
                observed = file_sha(args.corpus)
                post["corpus"] = {"confirmed": observed == result["future_panel_provenance"]["corpus_sha256"],
                                  "sha256": observed}
            except Exception as error:
                post["corpus"] = {"confirmed": False, "error": type(error).__name__+": "+str(error)}
        result["post_execution_integrity"] = post
        checks["post_execution_file_bytes_unchanged"] = all(v["confirmed"] for v in post.values())
        checks["finalization_observations_completed"] = not finalization_errors
        if finalization_errors:
            result["finalization_errors"] = finalization_errors
        result["field_cost"] = timer.record()
        result["wall_seconds"] = time.monotonic()-start
        result["cpu_seconds"] = time.process_time()-cpu_start
        result["maximum_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["all_scientific_checks"] = bool(
            result["completed"] and result.get("checks") and all(result["checks"].values()))
        result["provider_postconditions_evaluated_by_this_runner"] = False
        result["reported_wall_cpu_exclude_final_receipt_serialization"] = True
        replacements=((args.model_path,"<model>"),(args.corpus,"<corpus>"),
            (args.candidate_dir,"<candidate>"),(args.output,"<output>"),(study,"<study>"))
        def public_value(value):
            if isinstance(value,dict):
                return {str(k):public_value(v) for k,v in value.items()}
            if isinstance(value,(list,tuple)):
                return [public_value(v) for v in value]
            if isinstance(value,str):
                for source,replacement in replacements:
                    value=value.replace(str(source),replacement)
            return value
        result=public_value(result)
        write_new(out/"RESULTS.json",result)
        write_new(out/"COMPLETION.json",{k:result[k] for k in
            ("schema","completed","all_scientific_checks","manifest_sha256")})
        allowed={"RESULTS.json","COMPLETION.json","RUNNING.json","FUTURE64_SAMPLES.json",
            "FUTURE64_INPUTS.npz","EVALUATION_INPUTS.npz","teacher.npz","baseline_greedy.npz",
            "field_greedy.npz","PARTIAL_FAILURE.npz"}
        allowed.update(name+".npz" for name in
            ("protection16","calibration64","transfer32","exposed_first64",
             "exposed_second64","exposed_third64","future_iid64"))
        existing={p.name:p for p in out.iterdir() if p.is_file()}
        public={name:{"bytes":p.stat().st_size,"sha256":file_sha(p)}
                for name,p in sorted(existing.items()) if name in allowed}
        write_new(out/"PUBLIC_ARTIFACTS.json",{
            "schema":"pft.fixed-dense-field.actual-public.v1","files":public,
            "unexpected_output_names":sorted(set(existing)-allowed),
            "completed_run_full_logits_gate":result.get("checks",{}).get(
                "all_full_vocabulary_logits_retained",False),
            "raw_arrays_retained_on_execution_host":True,
            "github_binary_archival_performed_by_runner":False})

    print(json.dumps({"completed": result["completed"],
        "all_scientific_checks": result["all_scientific_checks"],
        "manifest_sha256": args.manifest_sha256}, allow_nan=False))
    return 1 if fatal is not None else 0


if __name__ == "__main__":
    raise SystemExit(main())
