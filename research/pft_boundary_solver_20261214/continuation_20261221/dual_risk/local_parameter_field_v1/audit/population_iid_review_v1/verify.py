"""Read-only fixed-population audit. No new model/data/sampler operations."""
import argparse
import json
import math
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Checks, hex_sha, read_json, sha
from observations import review_rows

SOURCE_MANIFEST_SHA = "7c1c303f5838184d6dc6bce0440d93f2fc6cf33c50e418192287a04e2782b3b5"
BOUND_SHA = "221109191075db1671e51c0667d58e0114007538e9efa271e87d32b2467000b6"
FIELD_SHA = "14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c"


def verify(family, actual, expected_sha, checks):
    source, study = family/"population_iid_v1", family.parent
    if sha(actual/"RESULTS.json") != expected_sha:
        raise ValueError("external result identity differs")
    manifest_path = source/"SOURCE_MANIFEST.json"
    if sha(manifest_path) != SOURCE_MANIFEST_SHA:
        raise ValueError("frozen source manifest differs")
    manifest = read_json(manifest_path)
    for name, expected in manifest["source_sha256"].items():
        if sha(source/name) != expected:
            raise ValueError("frozen source differs: "+name)
    protocol = read_json(source/"PROTOCOL.json")
    profile = read_json(study/"fresh64/RUNTIME_PROFILE.json")
    bound_path = family/"theory/population_risk_v2/run_v1/RESULTS.json"
    field_path = family/"cloud_fit_v1/run_v1/FIELD.npz"
    if sha(bound_path) != BOUND_SHA or sha(field_path) != FIELD_SHA:
        raise ValueError("bound or FIELD differs")
    bound = read_json(bound_path)
    checks.add("v2_bound_prerequisites", bound["all_exact_checks_passed"] is True
               and bound["source_inputs_unchanged"] is True
               and bound["runtime_normalizer_equals_saved_qbar_required"] is False
               and bound["global_increment_upper"] == 17)
    local_inputs = {manifest_path: SOURCE_MANIFEST_SHA, field_path: FIELD_SHA, bound_path: BOUND_SHA}
    for scope, files in protocol["frozen_sha256"].items():
        base = family if scope == "family" else study
        for name, expected in files.items():
            checks.add("dependency/"+scope+"/"+name, sha(base/name) == expected)
            local_inputs[base/name] = expected
    for name, expected in manifest["source_sha256"].items():
        local_inputs[source/name] = expected
    result = read_json(actual/"RESULTS.json")
    n, width = protocol["sample_size"], protocol["context_tokens"]
    checks.add("fixed_design", n == 5092 and width == 128 and protocol["batch_size"] == 1)
    checks.add("result_provenance", result["source_manifest_sha256"] == SOURCE_MANIFEST_SHA
               and result["protocol_sha256"] == sha(source/"PROTOCOL.json"))
    checks.add("no_fit_or_model_writes", result["field_promotion_or_refit"] is False
               and all(result[key] == 0 for key in ("candidate_fits", "model_parameter_writes", "autograd_gradient_calls")))
    checks.add("planned_draws", result["planned_draws"] == n)
    artifacts = result.get("artifacts", {})
    artifact_hashes = {"RESULTS.json": expected_sha}
    for name, receipt in artifacts.items():
        if Path(name).name != name or name == "RESULTS.json":
            raise ValueError("invalid artifact name")
        path = actual/name
        checks.add("artifact/"+name, path.is_file() and path.stat().st_size == receipt["bytes"] and sha(path) == receipt["sha256"])
        artifact_hashes[name] = receipt["sha256"]
    samples = read_json(actual/"SAMPLES.json") if (actual/"SAMPLES.json").exists() else None
    rows = [json.loads(line) for line in (actual/"ROWS.jsonl").read_text().splitlines()] if (actual/"ROWS.jsonl").exists() else []
    k = result["completed_draws"]
    checks.add("completed_prefix", type(k) is int and 0 <= k <= n and len(rows) == k)
    checks.add("completed_flag", result["completed"] is (k == n))
    positions = []
    if samples is not None:
        checks.add("sample_file_bound", "SAMPLES.json" in artifacts)
        positions, total = samples["labels_positions_in_draw_order"], samples["total_token_count"]
        checks.add("population_contract", type(total) is int and total > width
                   and samples["population_size"] == total-width and samples["eligible_label_index_first"] == width
                   and samples["eligible_label_index_last"] == total-1)
        checks.add("ordered_draw_count_and_range", len(positions) == n and all(type(t) is int and width <= t < total for t in positions))
        unique = len(set(positions))
        checks.add("with_replacement_duplicates_retained", samples["sample_size"] == n
                   and samples["sampling_with_replacement"] is True and samples["unique_label_positions"] == unique
                   and samples["duplicates_retained"] == n-unique and samples["prior_panel_overlap_filter"] is False)
        checks.add("sample_provenance", samples["source_manifest_sha256"] == SOURCE_MANIFEST_SHA
                   and samples["corpus_sha256"] == protocol["corpus"]["sha256"]
                   and samples["tokenizer_sha256"] == profile["model_files"]["tokenizer.json"]
                   and hex_sha(samples["tokens_sha256"]) and samples["draws_written_before_model_loading"] is True
                   and samples["distribution"] == protocol["distribution"])
    else:
        checks.add("missing_samples_only_before_observations", k == 0 and not result["completed"])
    geometry = {"strict_geometry_complete": False, "strictly_outside_all_centers_rows": 0}
    if (actual/"OBSERVATIONS.npz").is_file():
        checks.add("observations_bound", "OBSERVATIONS.npz" in artifacts and (not rows or "ROWS.jsonl" in artifacts))
        geometry = review_rows(actual, rows, positions, field_path, checks)
        if rows:
            for name, value in geometry["observed_summary_recomputed"].items():
                if type(value) is float:
                    checks.close("summary/"+name, result["observed_summary"][name], value)
                else:
                    checks.add("summary/"+name, result["observed_summary"][name] == value)
    else:
        checks.add("missing_observations_precludes_acceptance", not result["all_operational_checks_passed"])
    hits = sum(row["support_hit"] for row in rows)
    checks.add("support_hit_count", result["support_hits"] == hits
               or (not result["completed"] and result["support_hits"] in (hits, hits+1)))
    counters = result.get("model_counters", {})
    exact_counters = all(counters.get(key) == n for key in (
        "backbone_calls_started", "backbone_calls", "head_calls_started", "head_calls", "prompts_started", "prompts"))
    exact_counters = (exact_counters and counters.get("input_tokens") == n*width
                      and counters.get("input_tokens_started") == n*width
                      and result["field_apply_calls_started"] == n and result["field_apply_calls"] == n)
    expected_keys = {scope+"/"+name for scope, files in protocol["frozen_sha256"].items() for name in files}
    expected_keys |= {"model/"+name for name in profile["model_files"]} | {"corpus"}
    immutable = (all(result["frozen_files_unchanged"].values()) and all(result["runner_sources_unchanged"].values())
                 and result.get("parent_state_unchanged", False) and result.get("gradient_and_training_metadata_unchanged", False)
                 and result.get("runtime_norms2_unchanged", False))
    operational = bool(result["completed"] and result["failure"] is None and immutable and not result["finalization_errors"] and exact_counters)
    checks.add("operational_gate_recomputed", result["all_operational_checks_passed"] is operational)
    if operational:
        checks.add("complete_immutable_keysets", set(result["frozen_files_unchanged"]) == expected_keys
                   and set(result["runner_sources_unchanged"]) == set(manifest["source_sha256"]) | {"SOURCE_MANIFEST.json"})
        checks.add("parent_digest_receipt", hex_sha(result["parent_state_before"]) and result["parent_state_before"] == result["parent_state_after"])
        checks.add("runtime_normalizer_digest_receipt", hex_sha(result["runtime_norms2_sha256"]))
        checks.add("bound_digest_receipt", result["bound_result_sha256"] == BOUND_SHA)
        checks.add("fixed_software_receipt", result["software"]["python"] == profile["python"]
                   and result["software"]["packages"] == profile["packages"] and result["software"]["profile"] == profile["runtime"])
        checks.add("context_count_bounds", 1 <= result["distinct_contexts_evaluated"] <= len(set(positions))
                   and result["distinct_contexts_attempted"] == result["distinct_contexts_evaluated"])
    tail = 20*1699**n <= 1700**n
    gate = bool(operational and result["support_hits"] == 0 and tail)
    inference = result["inference"]
    checks.add("tail_exact_and_minimal", tail and 20*1699**(n-1) > 1700**(n-1) and inference["exact_integer_design_check"] is tail)
    checks.add("registered_gate_recomputed", result["registered_zero_hit_risk_gate_passed"] is gate and inference["gate_passed"] is gate)
    if gate:
        checks.close("binomial_upper_display", inference["support_probability_upper_approx"], -math.expm1(-math.log(20)/n))
        checks.add("risk_consequence", inference["positive_expected_nll_change_upper_budget"] == 0.01
                   and inference["absolute_expected_nll_change_upper_budget"] == 0.01)
    else:
        checks.add("no_claim_after_failure_or_hit", all(inference[key] is None for key in (
            "support_probability_upper_approx", "positive_expected_nll_change_upper_budget", "absolute_expected_nll_change_upper_budget")))
    checks.add("fixed_scope", result["scope"] == protocol["claim_scope"] and result["runtime_assumptions"] == protocol["runtime_assumptions"])
    for key, value in result.items():
        if key.endswith(("_wall_seconds", "_cpu_seconds")):
            checks.add("timing/"+key, type(value) in (int, float) and math.isfinite(value) and value >= 0)
    for name, expected in artifact_hashes.items():
        checks.add("unchanged_artifact/"+name, sha(actual/name) == expected)
    checks.add("local_inputs_unchanged", all(sha(path) == expected for path, expected in local_inputs.items()))
    return {**geometry, "actual_completed": result["completed"], "actual_operational_gate": operational,
            "actual_registered_zero_hit_gate": result["registered_zero_hit_risk_gate_passed"],
            "registered_gate_recomputed_from_receipts": gate, "completed_draws": k, "observed_support_hits": hits,
            "result_sha256": expected_sha, "artifact_sha256": artifact_hashes}


def main():
    parser = argparse.ArgumentParser()
    for option in ("family", "actual", "output"):
        parser.add_argument("--"+option, required=True, type=Path)
    parser.add_argument("--results-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("new review output required")
    start, cpu = time.monotonic(), time.process_time()
    checks = Checks()
    here = Path(__file__).resolve().parent
    sources = {name: sha(here/name) for name in ("verify.py", "common.py", "geometry.py", "observations.py")}
    result = {"schema": "pft.population-iid.independent-review.v1", "review_completed": False,
              "source_sha256": sources, "model_calls": 0, "sampler_calls": 0, "new_corpus_reads": 0, "candidate_fits": 0,
              "unverified_scope": [
                  "Independent uniform sampling is an assumption, not proved by a saved list or histogram.",
                  "Tokenization, labels, hidden vectors, full-logit comparisons and model digest acquisition rely on the retained execution receipts; no corpus or model is re-evaluated.",
                  "Exact gate exclusion plus frozen apply semantics implies bypass conditionally on those recorded hidden vectors and execution identity.",
                  "The finite corpus is the defined population, not evidence of representativeness for general language.",
                  "Unresolved rounding-band gates are explicitly unverified. Native/F32 arithmetic and finite-model assumptions remain as in v2."]}
    try:
        result.update(verify(args.family.resolve(), args.actual.resolve(), args.results_sha256, checks))
        result["review_completed"] = True
    except Exception as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    checks.add("review_sources_unchanged", all(sha(here/name) == expected for name, expected in sources.items()))
    result["checks"] = checks.items
    result["checks_total"] = len(checks.items)
    result["checks_failed"] = sum(not item["passed"] for item in checks.items)
    result["all_checks_passed"] = result["review_completed"] and result["checks_failed"] == 0
    result["independent_zero_hit_gate_verified"] = bool(result["all_checks_passed"]
        and result.get("registered_gate_recomputed_from_receipts") and result.get("strict_geometry_complete")
        and result.get("strictly_outside_all_centers_rows") == 5092)
    result["wall_seconds"], result["cpu_seconds"] = time.monotonic()-start, time.process_time()-cpu
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("review_completed", "all_checks_passed", "checks_total", "checks_failed", "independent_zero_hit_gate_verified")}))
    return 0 if result["all_checks_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
