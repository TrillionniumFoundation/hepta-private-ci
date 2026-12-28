"""Fresh-eight stage; committed AQ identities are checked before validation I/O."""
import json
from pathlib import Path
import re
import numpy as np
from boundary_core import row_metrics
from data_model import articles, fetch, select_articles
from execution_support import (array_identity, checked_file, digest_file, load_parent,
                               ModelAccounting, runtime_info, save_npz, write_json)
from independent_checks import independent_metrics
from prior_run_boundary import (assert_fresh_articles, backbone_hash,
                                hidden_observation, select_excluding)

def run(out, protocol, record, ledger, construction_dir, binding_path,
        binding_sha256, source_commit, protocol_sha256):
    required = {"AQ_HEAD.npz", "FACTORS.npz", "CANDIDATE_IDENTITY.json",
                "CONSTRUCTION_INPUTS.npz", "RESULTS.json", "COMPLETION.json",
                "SOURCE_MANIFEST.json", "LAUNCH_RECEIPT.json", "FINAL_MANIFEST.json"}
    build = Path(construction_dir)
    with ledger.phase("published_construction_binding_before_any_validation_access"):
        checked_file(binding_path, binding_sha256)
        raw_binding = Path(binding_path).read_bytes()
        binding = json.loads(raw_binding)
        if binding.get("schema") != protocol["binding_schema"]:
            raise ValueError("evaluation binding schema mismatch")
        if binding.get("protocol_sha256") != protocol_sha256 or binding.get("source_commit") != source_commit:
            raise ValueError("source/protocol binding mismatch")
        if re.fullmatch(r"[0-9a-f]{40}", binding.get("construction_result_commit", "")) is None:
            raise ValueError("committed actual AQ artifact identity required")
        if binding.get("publisher_verified_commit_contains_actual_AQ_and_results") is not True:
            raise ValueError("publisher commit readback confirmation required")
        if set(binding.get("construction_files", {})) != required:
            raise ValueError("complete fixed construction-file binding required")
        for name in sorted(required):
            spec = binding["construction_files"][name]
            got = checked_file(build / name, spec["sha256"])
            if got["bytes"] != spec["bytes"]:
                raise ValueError("construction byte count mismatch")
        completed = json.loads((build / "COMPLETION.json").read_text())
        if not completed.get("compute_succeeded") or not completed.get("delivery_complete"):
            raise ValueError("construction did not complete")
        if completed["protocol_sha256"] != protocol_sha256 or completed["source_commit"] != source_commit:
            raise ValueError("construction source provenance differs")
        result = json.loads((build / "RESULTS.json").read_text())
        candidate = json.loads((build / "CANDIDATE_IDENTITY.json").read_text())
        with np.load(build / "AQ_HEAD.npz", allow_pickle=False) as arrays:
            stored_q = arrays["weight"].copy()
        if stored_q.dtype != np.float32 or stored_q.shape != (50304, 128):
            raise ValueError("actual committed AQ shape/dtype mismatch")
        if array_identity(stored_q) != candidate["head_array"]:
            raise ValueError("actual committed AQ array digest mismatch")
        if binding.get("AQ_array_sha256") != candidate["head_array"]["sha256"]:
            raise ValueError("publisher AQ array binding mismatch")
        with (out / "BINDING.json").open("xb") as stream:
            stream.write(raw_binding)
        record["construction_result_commit"] = binding["construction_result_commit"]
        record["binding_sha256"] = binding_sha256
        record["AQ_identity"] = candidate
        record["construction_and_native_gates"] = result["construction_and_native_gates"]
        record["validation_access_before_binding"] = False
        record["events"] = [{"event": "published_AQ_binding_verified",
                             "construction_result_commit": binding["construction_result_commit"]}]
    with ledger.phase("parent_and_frozen_Euclidean_reference_load"):
        frozen, parent, parent_info = load_parent(protocol)
        record["parent"] = parent_info
        old = protocol["inputs"]["euclidean_head"]
        path = Path(protocol["paths"]["direct"]) / old["name"]
        checked_file(path, old["sha256"])
        with np.load(path, allow_pickle=False) as arrays:
            stored_e = arrays["weight"].copy()
        if array_identity(stored_e)["sha256"] != protocol["parent"]["euclidean_head_array_sha256"]:
            raise ValueError("frozen Euclidean reference changed")
        record["runtime_before"] = runtime_info(2)
    accounting = ModelAccounting(frozen)
    record["model_counts"] = accounting.counts
    record["instrumented_model_counts"] = accounting.observed
    try:
        with ledger.phase("first_validation_file_access_and_fixed_excluded_article_draw"):
            record["events"].append({"event": "validation_access_after_published_AQ_binding"})
            name = "validation-00000-of-00001.parquet"
            destination = out / "dataset_cache" / name
            destination.parent.mkdir(exist_ok=False)
            old_cache = Path(protocol["paths"]["dataset_cache"]) / name
            if old_cache.is_file():
                import shutil
                checked_file(old_cache, protocol["dataset"]["files"]["validation"]["sha256"])
                shutil.copyfile(old_cache, destination)
            identity = fetch(protocol["dataset"]["base_url"] + "/" + name, destination, 16 * 1024 * 1024)
            if identity != protocol["dataset"]["files"]["validation"]:
                raise ValueError("pinned validation parquet identity mismatch")
            texts = articles(destination)
            fresh = protocol["fresh"]
            prior = select_articles(texts, frozen.tokenizer, 16, fresh["prior_development"]["seed"])
            previous_b = select_excluding(
                texts, frozen.tokenizer, 16, fresh["prior_stage_b"]["seed"],
                {a["article_index"] for a in prior})
            assert_fresh_articles(previous_b, prior, "frozen_previous_stage_b")
            selected = select_excluding(
                texts, frozen.tokenizer, 8, fresh["seed"],
                {a["article_index"] for a in prior + previous_b})
            record["fresh_identity"] = assert_fresh_articles(selected, prior + previous_b, "fresh_eight")
            record["fresh_articles"] = selected
            record["excluded_development_articles"] = [
                {k: v for k, v in a.items() if k != "tokens"} for a in prior]
            record["excluded_stage_b_articles"] = [
                {k: v for k, v in a.items() if k != "tokens"} for a in previous_b]
            record["validation_file"] = identity
        with ledger.phase("one_shared_fresh_backbone_observation_and_three_native_heads"):
            observed = hidden_observation(frozen, selected, [63, 127], accounting.counts, offset=1000)
            if observed["hidden"].shape != (16, 128):
                raise ValueError("fresh fixed observation shape changed")
            unique, counts = np.unique(observed["tasks"], return_counts=True)
            if not np.array_equal(unique, np.arange(1000, 1008)) or not np.all(counts == 2):
                raise ValueError("fresh eight-task weighting changed")
            parent_logits = observed["logits"]
            e_logits = accounting.functional_scores(stored_e, observed["hidden"])
            accounting.install(stored_q)
            q_logits = accounting.module_scores(observed["hidden"])
            record["native_metrics"] = {
                "euclidean": row_metrics(parent_logits, e_logits, observed["labels"], observed["tasks"]),
                "weighted": row_metrics(parent_logits, q_logits, observed["labels"], observed["tasks"])}
            ledger.add("native_full_softmax_metric_evaluations", 2)
            ledger.add("native_metric_edited_rows", 32)
            ledger.add("native_metric_full_vocabulary_normalizer_rows", 64)
            record["native_fresh_squared_logit_score_perturbation"] = {
                name: float(np.sum((np.asarray(scores, dtype=np.float64)
                                     - np.asarray(parent_logits, dtype=np.float64)) ** 2) / 16)
                for name, scores in [("euclidean", e_logits), ("weighted", q_logits)]}
            record["fresh_logit_risk_is_not_the_cached_training_C_risk"] = True
        with ledger.phase("independent_fresh_full_vocabulary_row_scores_and_logsumexp_metrics"):
            independent = {}
            for name, weight, native in [("parent", parent, parent_logits),
                                         ("euclidean", stored_e, e_logits),
                                         ("weighted", stored_q, q_logits)]:
                matrix = np.asarray(weight, dtype=np.float64)
                scores = np.stack([matrix @ np.asarray(row, dtype=np.float64)
                                   for row in observed["hidden"]])
                independent[name] = scores
                ledger.add("independent_full_vocab_row_matvecs", len(observed["hidden"]))
                ledger.add("independent_full_vocab_score_coordinates", scores.size)
                record.setdefault("independent_score_audit", {})[name] = {
                    "coordinates_checked": int(scores.size),
                    "max_abs_difference": float(np.max(np.abs(scores - native)))}
            record["independent_metrics"] = {}
            for name in ("euclidean", "weighted"):
                metric = independent_metrics(independent["parent"], independent[name],
                                             observed["labels"], observed["tasks"])
                for key in ("mean_delta_nll", "worst_quarter_delta_nll", "mean_kl"):
                    metric["native_" + key + "_difference"] = abs(
                        metric[key] - record["native_metrics"][name][key])
                record["independent_metrics"][name] = metric
                ledger.add("independent_full_softmax_metric_evaluations", 1)
                ledger.add("independent_metric_edited_rows", 16)
                ledger.add("independent_metric_full_vocabulary_normalizer_rows", 32)
        with ledger.phase("all_fresh_inputs_native_scores_and_final_identity"):
            save_npz(out / "FRESH_INPUTS.npz", hidden=observed["hidden"],
                     labels=observed["labels"], tasks=observed["tasks"],
                     selected_tokens=np.asarray([a["tokens"] for a in selected], dtype=np.int64))
            save_npz(out / "NATIVE_SCORES.npz", parent=parent_logits,
                     euclidean=e_logits, weighted=q_logits)
            record["model_accounting_verified"] = accounting.check()
            record["backbone_after"], _ = backbone_hash(frozen)
            if record["backbone_after"] != protocol["parent"]["backbone_sha256"]:
                raise ValueError("fresh evaluator changed backbone")
            record["full_state_after"] = frozen.state_digest()
            if record["full_state_after"] != result["full_state_after"]:
                raise ValueError("native AQ model state differs from committed construction")
            checked_file(Path(protocol["paths"]["model_cache"]) / "model.safetensors",
                         protocol["model"]["files"]["model.safetensors"])
            record["runtime_after"] = runtime_info(2)
        gate = protocol["gates"]
        q = record["native_metrics"]["weighted"]
        checks = {
            "construction_and_native_conditions": all(record["construction_and_native_gates"].values()),
            "fresh_eight_mean_nonincrease": q["mean_delta_nll"] <= gate["fresh_mean_delta_nll_max"],
            "fresh_worst_two_mean_nonincrease":
                q["worst_quarter_delta_nll"] <= gate["fresh_worst_two_mean_delta_nll_max"],
            "fresh_parent_to_AQ_kl": q["mean_kl"] <= gate["fresh_mean_kl_max"],
            "independent_full_vocab_scores":
                all(v["max_abs_difference"] <= gate["independent_score_max_error"]
                    for v in record["independent_score_audit"].values()),
            "independent_metrics":
                all(v["native_" + key + "_difference"] <= gate["independent_metric_difference"]
                    for v in record["independent_metrics"].values()
                    for key in ("mean_delta_nll", "worst_quarter_delta_nll", "mean_kl"))}
        record["gates"] = {key: bool(value) for key, value in checks.items()}
        record["primary_success"] = all(checks.values())
        record["primary_candidate"] = "AQ"
        record["reference_candidates"] = ["parent", "original_stored_AE"]
        record["new_validation_articles_read_for_evaluation"] = 8
        record["gradient_calls"] = 0
        record["optimizer_calls"] = 0
        record["validation_outcomes_change_candidate_or_thresholds"] = False
        record["partial_kernel_counts_on_exception_are_unknown"] = False
    finally:
        record["partial_model_counts"] = {"manual": dict(accounting.counts),
                                          "instrumented": dict(accounting.observed)}
        accounting.close()
