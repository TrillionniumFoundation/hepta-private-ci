"""Independent local-field provenance, restoration and execution-cost checks."""
import math
import re
import numpy as np
from verification_records import load_npz, read_json, sha256

PANELS = {"protection16": 16, "calibration64": 64, "transfer32": 32,
          "exposed_first64": 64, "exposed_second64": 64, "third64": 64}


def verify_sources(audit, study, candidate_dir, manifest, result):
    for mapkey, root, resultkey in (("source_sha256", study, "sources"),
            ("input_sha256", study, "inputs"), ("candidate_sha256", candidate_dir, "candidate_files")):
        expected = manifest[mapkey]
        audit.require(mapkey+".result_names", set(result[resultkey]) == set(expected))
        for name, digest in expected.items():
            path = audit.file(root, name, digest)
            audit.equal(resultkey+"."+name+".record", result[resultkey][name],
                        {"sha256": digest, "bytes": path.stat().st_size})
    audit.equal("manifest.third_not_opened", manifest["third_corpus_opened_during_manifest_creation"], False)
    audit.equal("manifest.fit_commit", manifest["prepared_after_fit_source_commit"],
                "794128383861a55aa6f1bac04ad60651e16d1a87")
    candidate = load_npz(candidate_dir/"FIELD.npz")
    fit = read_json(candidate_dir/"RESULTS.json")
    audit.equal("fit.candidate_binding", fit["candidate_sha256"], manifest["candidate_sha256"]["FIELD.npz"])
    audit.equal("fit.cached_passed", fit["all_cached_checks"], True)
    for key, shape, dtype in (("centers", (33, 128), "float32"), ("radii2", (33,), "float64"),
            ("amplitudes", (33,), "float64"), ("labels", (33,), "int64"),
            ("prompt", (128,), "int64"), ("targets", (33,), "int64")):
        audit.shaped("candidate."+key, candidate[key], shape, dtype)
    observed = result["fit_observation"]
    for key, expected in (("cloud_provider_success_claimed", False), ("platform_state", "failed"),
            ("post_input_verification", "not_confirmed"), ("child_all_cached_checks", True)):
        audit.equal("fit_observation."+key, observed[key], expected)
    for key in ("rounded_coefficient_energy", "floating_dual_lower"):
        audit.near("fit_observation."+key, observed[key], fit[key])
    audit.near("fit_observation.rounded_gap", observed["rounded_energy_minus_floating_dual_lower"],
               fit["rounded_coefficient_energy"]-fit["floating_dual_lower"])
    return candidate


def verify_inputs(audit, study, result, root, candidate, protocol):
    evaluation = audit.npz(root, result["evaluation_inputs"])
    third = audit.npz(root, result["third_inputs"])
    audit.require("evaluation.array_names", set(evaluation) == {"prompt", "targets", "writable"})
    audit.require("third.array_names", set(third) == {"contexts", "labels", "token_starts"})
    for key, shape in (("prompt", (128,)), ("targets", (33,)), ("writable", (28,))):
        audit.shaped("evaluation."+key, evaluation[key], shape, "int64")
        audit.check("evaluation."+key+".vocabulary", np.all((evaluation[key] >= 0) & (evaluation[key] < 50304)))
    audit.words("candidate.prompt_identity", evaluation["prompt"], candidate["prompt"])
    audit.words("candidate.target_identity", evaluation["targets"], candidate["targets"])
    audit.words("candidate.writable_identity", evaluation["writable"], np.unique(candidate["labels"]))
    audit.check("target.eos_contract", evaluation["targets"][-1] == 0 and not np.any(evaluation["targets"][:-1] == 0))
    for key, shape in (("contexts", (64, 128)), ("labels", (64,)), ("token_starts", (64,))):
        audit.shaped("third."+key, third[key], shape, "int64")
    audit.check("third.vocabulary", np.all((third["contexts"] >= 0) & (third["contexts"] < 50304))
                and np.all((third["labels"] >= 0) & (third["labels"] < 50304)))
    spec = protocol["third_panel"]
    audit.words("third.fixed_offsets", third["token_starts"], np.arange(64, dtype=np.int64)*160)
    audit.equal("third.fixed_spec", {k: spec[k] for k in
        ("byte_start", "byte_end", "count", "token_start_stride", "context_tokens", "label_offset")},
        {"byte_start": 131072, "byte_end": 196608, "count": 64, "token_start_stride": 160,
         "context_tokens": 128, "label_offset": 128})
    old = load_npz(study/"fresh64/data/OLD_INPUTS.npz")
    transfer = load_npz(study/"fresh64/data/OLD_TRANSFER_INPUTS.npz")
    first = load_npz(study/"fresh64/actual_v1/PARENT_STATISTICS.npz")
    second = load_npz(study/"direct_nll_actual_v1/actual_v1/NEXT64_INPUTS.npz")
    expected = {
        "protection16": (old["protection_contexts"], old["protection_labels"]),
        "calibration64": (old["holdout_contexts"], old["holdout_labels"]),
        "transfer32": (transfer["contexts"], transfer["labels"]),
        "exposed_first64": (first["fresh64_contexts"], first["fresh64_labels"]),
        "exposed_second64": (second["contexts"], second["labels"]),
        "third64": (third["contexts"], third["labels"])}
    audit.words("teacher.old_prompt", evaluation["prompt"], old["case_03_prompt"])
    audit.words("teacher.old_target", evaluation["targets"], old["case_03_target"])
    audit.words("teacher.parent_cache_prompt", evaluation["prompt"], first["prompt"])
    audit.words("teacher.parent_cache_target", evaluation["targets"], first["targets"])
    prior = [old[f"case_{i:02d}_prompt"] for i in range(10)]
    for name, (contexts, labels) in expected.items():
        audit.shaped("expected."+name+".contexts", contexts, (PANELS[name], 128), "int64")
        audit.shaped("expected."+name+".labels", labels, (PANELS[name],), "int64")
        if name != "third64":
            prior.extend(contexts)
    old_set = {tuple(row.tolist()) for row in prior}
    new_set = {tuple(row.tolist()) for row in third["contexts"]}
    overlap = sum(tuple(row.tolist()) in old_set for row in third["contexts"])
    audit.equal("third.prior_context_rows", len(prior), 250)
    audit.equal("third.no_exact_prior_overlap", overlap, 0)
    audit.equal("third.unique", len(new_set), 64)
    p = result["third_panel_provenance"]
    fixed = {"corpus_bytes": spec["total_bytes"], "corpus_git_blob_sha1": spec["blob_sha1"],
        "slice_bytes": 65536, "prior_context_rows": len(prior), "prior_unique_contexts": len(old_set),
        "third_unique_contexts": len(new_set), "prior_exact_overlap": overlap,
        "replacement_attempts": 0, "fit_or_hyperparameter_selection_performed": False}
    for key, value in fixed.items():
        audit.equal("provenance."+key, p[key], value)
    audit.check("provenance.enough_tokens", type(p["token_count"]) is int and p["token_count"] >= 10209)
    for key in ("corpus_sha256", "slice_sha256", "token_array_sha256", "tokenizer_sha256"):
        audit.check("provenance."+key, isinstance(p[key], str) and bool(re.fullmatch("[0-9a-f]{64}", p[key])))
    return evaluation, expected, first


def verify_state(audit, result, manifest, profile):
    audit.equal("parent.before", result["parent_state_before"], profile["parent_state_sha256"])
    audit.equal("parent.after", result["parent_state_after"], profile["parent_state_sha256"])
    audit.equal("backbone.unchanged", result["backbone_state_after"], result["backbone_state_before"])
    audit.equal("parent.head_sha", result["head_before"]["sha256"], profile["parent_head_sha256"])
    audit.equal("parent.head_shape", result["head_before"]["shape"], [50304, 128])
    audit.equal("parent.head_dtype", result["head_before"]["dtype"], "float32")
    for key, value in profile["model_files"].items():
        audit.equal("model_file."+key, result["model_files"][key]["sha256"], value)
    routes = result["routing"]
    for key in ("module_identity_forward_function_hooks_and_training_unchanged",
                "tensor_identity_pointer_gradient_metadata_unchanged", "global_hooks_unchanged", "all_equal"):
        audit.equal("routing."+key, routes[key], True)
    audit.equal("routing.tensor_count", routes["tensor_count"], 77)
    audit.check("routing.module_count", type(routes["module_count"]) is int and routes["module_count"] > 0)
    audit.equal("routing.no_hooks_installed", routes["hooks_installed_by_this_runner"], 0)
    audit.equal("result.no_finalization_errors", result.get("finalization_errors", {}), {})
    post = result["post_execution_integrity"]
    audit.require("post.names", set(post) == {"sources", "inputs", "candidate", "model_files", "corpus"})
    for key in post:
        audit.equal("post."+key+".confirmed", post[key]["confirmed"], True)
    for postkey, initialkey in (("sources", "sources"), ("inputs", "inputs"),
            ("candidate", "candidate_files"), ("model_files", "model_files")):
        audit.equal("post."+postkey+".exact_records", post[postkey]["files"], result[initialkey])
    audit.equal("post.corpus_exact_identity", post["corpus"]["sha256"],
                result["third_panel_provenance"]["corpus_sha256"])
    audit.equal("provenance.tokenizer_identity", result["third_panel_provenance"]["tokenizer_sha256"],
                profile["model_files"]["tokenizer.json"])
    software = result["software"]
    expected_runtime = {"torch_threads": 2, "torch_interop_threads": 1,
        "deterministic_algorithms": True, "device": "cpu", "attention": "eager", "use_cache": False}
    for key, value in expected_runtime.items():
        audit.equal("software."+key, software[key], value)
    audit.check("software.python_recorded", isinstance(software["python"], str) and bool(software["python"]))
    for key in ("numpy", "scipy", "torch", "transformers", "tokenizers"):
        audit.check("software."+key+".recorded", isinstance(software["packages"][key], str)
                    and bool(software["packages"][key]))
    return {"all_tensor_bytes_unchanged": result["parent_state_before"] == result["parent_state_after"],
        "routing_and_metadata_unchanged": routes["all_equal"],
        "software_versions": software, "reference_profile_versions": profile["packages"],
        "version_scope": "Model bytes and execution mode are fixed; package version equality is not an ACTUAL_PROTOCOL gate."}


def counter(calls, rows, tokens):
    values = {"backbone_calls": calls, "head_calls": calls, "prompts": rows, "input_tokens": tokens}
    return dict(values, **{key+"_started": value for key, value in values.items()})


def verify_cost(audit, result, baseline, edited):
    lb, lf = baseline["steps"], edited["steps"]
    expected_phases = {"candidate_and_model_file_verification", "third_panel_derivation_after_candidate_freeze",
        "model_load", "teacher_actual_prefixes", "baseline_free_greedy", "field_free_greedy"}
    expected_phases.update("panel_"+name for name in PANELS)
    audit.require("phase_names", set(result["phases"]) == expected_phases)
    total = counter(52+lb+lf, 337+lb+lf,
        43664+128*(lb+lf)+(lb*(lb-1)+lf*(lf-1))//2)
    for name, phase in result["phases"].items():
        audit.equal("phase."+name+".complete", phase["complete"], True)
        for key in ("wall_seconds", "cpu_seconds"):
            audit.check("phase."+name+"."+key, type(phase[key]) in (float, int)
                        and math.isfinite(phase[key]) and phase[key] >= 0)
        if name.startswith("panel_"):
            n = PANELS[name[6:]]
            expected = counter((n+15)//16, n, n*128)
        elif name == "teacher_actual_prefixes":
            expected = counter(33, 33, 33*128+33*32//2)
        elif name == "baseline_free_greedy":
            expected = counter(lb, lb, baseline["input_tokens"])
        elif name == "field_free_greedy":
            expected = counter(lf, lf, edited["input_tokens"])
        else:
            expected = None
        if expected is not None:
            audit.equal("phase."+name+".model_counts", phase["model_counts"], expected)
        else:
            audit.equal("phase."+name+".no_observation_counts", phase.get("model_counts", {}), {})
    audit.equal("model_counts.total", result["model_counts"], total)
    cost = result["field_cost"]
    for key, expected in (("calls_started", 7+lf), ("calls_completed", 7+lf),
            ("failed_calls", 0), ("rows_started", 337+lf), ("rows_completed", 337+lf)):
        audit.equal("field_cost."+key, cost[key], expected)
    for name, record in (("total", result), ("field", cost)):
        for key in ("wall_seconds", "cpu_seconds"):
            audit.check("cost."+name+"."+key, type(record[key]) in (float, int)
                        and math.isfinite(record[key]) and record[key] >= 0)
    wall_sum = sum(v["wall_seconds"] for v in result["phases"].values())
    cpu_sum = sum(v["cpu_seconds"] for v in result["phases"].values())
    audit.check("cost.phases_within_total_wall", wall_sum <= result["wall_seconds"]+1e-5)
    audit.check("cost.phases_within_total_cpu", cpu_sum <= result["cpu_seconds"]+1e-5)
    audit.check("cost.field_within_total_wall", cost["wall_seconds"] <= result["wall_seconds"]+1e-5)
    audit.check("cost.field_within_total_cpu", cost["cpu_seconds"] <= result["cpu_seconds"]+1e-5)
    audit.check("cost.maximum_rss", type(result["maximum_rss_kib"]) is int and result["maximum_rss_kib"] > 0)
    for key in ("fitting_calls", "automatic_differentiation_calls", "third_replacements", "model_weight_disk_writes"):
        audit.equal("result."+key, result[key], 0)
    audit.equal("result.no_third_candidate_selection", result["candidate_selection_using_third"], False)
    audit.equal("result.provider_not_reclassified", result["provider_postconditions_evaluated_by_this_runner"], False)
    return {"baseline_steps": lb, "field_steps": lf, "model_counts": total,
        "field_cost": cost, "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"],
        "network_callback_scope": "No network callback implementation in the frozen runner; no distributed execution or speedup measured."}
