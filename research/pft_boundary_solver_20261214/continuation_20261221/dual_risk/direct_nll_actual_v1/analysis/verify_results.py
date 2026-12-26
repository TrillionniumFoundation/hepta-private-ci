"""Independent read-only next64 result review; no fitting or model calls."""
import argparse
import json
import math
from pathlib import Path
import time
import numpy as np
from math_checks import core, CORE_SHA, PANELS, QUALITY, statistics, counts, observation
from bindings import bind, ARMS, SOURCES


def counter_record(calls, prompts, tokens):
    return {name+suffix: value for name, value in (("backbone_calls", calls), ("head_calls", calls),
            ("prompts", prompts), ("input_tokens", tokens)) for suffix in ("", "_started")}


def phases(review, label, records, expected):
    for name, counter in expected.items():
        entry = records.get(name, {})
        review.check(label+".phase."+name+".complete", entry.get("complete") is True)
        for field in ("wall_seconds", "cpu_seconds"):
            value = entry.get(field)
            review.check(label+".phase."+name+"."+field,
                         isinstance(value, (int, float)) and math.isfinite(value) and value >= 0)
        for field, value in counter.items():
            review.numerical(label+".phase."+name+"."+field, value, entry.get("model_counts", {}).get(field))


def verify_arm(review, artifacts, arm, spec, candidates, parent, stats, limits):
    name, writable, targets = arm["id"], parent["writable"], parent["targets"]
    answer = dict(id=name, execution_errors=arm.get("errors", []), recomputation_complete=False)
    if "evidence" not in arm:
        review.check(name+".no_evidence_no_evaluation", arm.get("evaluated") is False)
        return answer
    values = review.load_npz(artifacts, arm["evidence"])
    for key, expected in (("update", candidates[spec["update_key"]]), ("parent_rows", parent["parent_rows"]), ("writable", writable)):
        review.check(name+"."+key+".identity", core.same_words(values[key], expected))
    if "installed_rows" not in values or "effective_update" not in values:
        review.check(name+".partial_installation", arm.get("evaluated") is False)
        return answer
    installed, effective = core.install_once(values["parent_rows"], values["update"])
    review.check(name+".one_F32_rounding", core.same_words(installed, values["installed_rows"]))
    review.check(name+".effective_update", core.same_words(effective, values["effective_update"]))
    observed_rows = values.get("observed_rows_before_restore")
    review.check(name+".installed_row_readback", observed_rows is not None and core.same_words(installed, observed_rows))
    for key, value in (("ideal_energy", float(np.sum(values["update"]**2)/2)),
                       ("effective_energy", float(np.sum(effective**2)/2)),
                       ("F32_installation_error", float(np.linalg.norm(effective-values["update"])) )):
        review.numerical(name+"."+key, value, arm.get(key))
    if arm.get("evaluated") is not True:
        return answer
    metrics, selected, full, predictions = {}, {}, {}, {}
    for panel in PANELS:
        metrics[panel], selected[panel], actual_full, predictions[panel] = observation(
            review, name, panel, arm, values, stats[panel], writable, effective)
        if actual_full is not None:
            full[panel] = actual_full
    combined = core.merge_stats(stats, ("calibration", "transfer"))
    old_selected = np.concatenate([selected[p] for p in ("calibration", "transfer")])
    if not {"calibration", "transfer"}.intersection(full):
        metrics["exposed96"], _ = core.compact_metrics(combined, old_selected, writable)
        review.metrics(name+".exposed96", metrics["exposed96"], arm["metrics"]["exposed96"])
    else:
        metrics["exposed96"] = dict(mean_nll_change=float(np.concatenate([
            metrics[p]["nll_changes"] for p in ("calibration", "transfer")]).mean()))
        review.numerical(name+".exposed96.mean", metrics["exposed96"]["mean_nll_change"], arm["metrics"]["exposed96"]["mean_nll_change"])
    risks = {}
    for suffix, data, observed in (("96", combined, old_selected),
                                  ("_exposed64", stats["fresh64"], selected["fresh64"]),
                                  ("_next64", stats["next64"], selected["next64"])):
        n = len(data["hidden"])
        risks["actual_risk"+suffix] = float(np.sum((observed.astype(float)-data["selected_logits"].astype(float))**2)/(2*n))
        risks["effective_risk"+suffix] = float(np.sum((data["hidden"].astype(float)@effective)**2)/(2*n))
    for key, value in risks.items():
        review.numerical(name+"."+key, value, arm[key])
    path = core.strict_path(metrics["teacher"], limits["rho"])
    greedy = (core.full_teacher_greedy(full["teacher"], targets) if "teacher" in full else
              core.teacher_implied_greedy(stats["teacher"], selected["teacher"], writable, targets))
    review.metrics(name+".path", path, arm["teacher_path"])
    review.metrics(name+".greedy", greedy, arm["greedy"])
    protection = metrics["protection"]
    protected = None if "protection" in full else (
        protection["max_logit_drift"] <= limits["protection_max_logit_drift"]
        and protection["max_abs_nll_change"] <= limits["protection_max_abs_nll_change"]
        and protection["top1_changes"] <= limits["protection_top1_changes_max"])
    gates = dict(path_probability=path["strict_path_floor_passed"], greedy_eos=greedy["exact_sequence_including_eos"],
        protection=protected, exposed96=metrics["exposed96"]["mean_nll_change"] <= limits["exposed96_mean_nll_increase_max"],
        exposed64=metrics["fresh64"]["mean_nll_change"] <= limits["fresh64_mean_nll_increase_max"],
        next64=metrics["next64"]["mean_nll_change"] <= limits["next64_mean_nll_increase_max"],
        effective_risk96=risks["effective_risk96"] <= limits["effective_risk96_max"],
        actual_risk96=risks["actual_risk96"] <= limits["actual_risk96_max"],
        features=all(arm["feature_identity"][p] for p in PANELS), frozen_logits=not full)
    review.check(name+".gate_set", set(gates) == set(arm["gates"]))
    for key, value in gates.items():
        if value is not None:
            review.check(name+".gate."+key, type(arm["gates"][key]) is bool and arm["gates"][key] == bool(value))
    g = len(greedy["generated_tokens"])
    phase_counts = {"teacher": counter_record(33, 33, 33*128+33*32//2),
                    "greedy": counter_record(g, g, g*128+g*(g-1)//2)}
    phase_counts.update({p: counter_record((PANELS[p]+15)//16, PANELS[p], PANELS[p]*128) for p in QUALITY})
    phase_counts.update({p: counter_record(0, 0, 0) for p in (
        "installation", "full_vocabulary_metrics", "complete_parent_restoration", "evidence_persistence")})
    phases(review, name, arm["phases"], phase_counts)
    review.metrics(name+".counts", counts(g), arm["model_counts"])
    review.check(name+".restoration", arm["parent_restored"] is True
                 and arm["phases"]["complete_parent_restoration"]["complete"] is True)
    scientific = bool(arm["evaluated"] and arm["parent_restored"] and not arm["errors"] and all(v is True for v in gates.values()))
    review.check(name+".scientific_success", scientific == arm["scientific_success"])
    answer.update(metrics=metrics, gates=gates, failed_gates=[k for k, v in gates.items() if v is False],
        unverifiable_gates=[k for k, v in gates.items() if v is None], risks=risks,
        path=path, greedy=greedy, cache_predictions=predictions,
        parent_restored=arm["parent_restored"], scientific_success=scientific,
        recomputation_complete=not full)
    return answer


def verify_parent(review, artifacts, result, paths, manifest, public, data):
    for key in ("parent_evidence", "next64_inputs"):
        record = result[key]
        review.check(key+".public_link", public["files"][record["path"]]["sha256"] == record["sha256"])
    parent = review.load_npz(artifacts, result["parent_evidence"])
    new = review.load_npz(artifacts, result["next64_inputs"])
    candidates = core.read_bound_npz(paths["candidate_archive"])
    cache = core.read_bound_npz(paths["exposed_cache"])
    exposed = core.read_bound_npz(paths["exposed_parent"])
    original = core.read_bound_npz(paths["design951_reference"])
    fit = core.unique_json(paths["primary_fit_result"])["actual_admission"]
    writable, targets = parent["writable"], parent["targets"]
    review.check("parent.writable", writable.shape == (28,) and writable.dtype == np.int64
                 and len(np.unique(writable)) == 28 and np.all((writable >= 0) & (writable < 50304)))
    review.check("parent.targets", targets.shape == (33,) and targets.dtype == np.int64
                 and targets[-1] == 0 and np.array_equal(np.unique(targets), writable))
    review.check("parent.prompt", parent["prompt"].shape == (128,) and parent["prompt"].dtype == np.int64
                 and np.all((parent["prompt"] >= 0) & (parent["prompt"] < 50304)))
    review.check("parent.rows", parent["parent_rows"].shape == (28, 128) and parent["parent_rows"].dtype == np.float32)
    review.check("candidates.members", set(candidates) == {"parent_rows", "writable", "direct_nll_update", "design951_update"})
    for key in ("writable", "parent_rows"):
        review.check("candidates.parent."+key, core.same_words(parent[key], candidates[key]))
    for key in ("prompt", "targets", "writable", "parent_rows"):
        review.check("parent.cache."+key, core.same_words(parent[key], cache[key]))
        review.check("parent.exposed."+key, core.same_words(parent[key], exposed[key]))
    for spec in manifest["candidates"]:
        value = candidates[spec["update_key"]]
        review.check(spec["id"]+".sealed_update", value.shape == (128, 28) and value.dtype == np.float64
                     and np.isfinite(value).all() and core.array_identity(value)["sha256"] == spec["update_array_sha256"])
    review.check("design951.unchanged_archive", core.same_words(candidates["design951_update"], original["design951_update"]))
    review.check("direct_nll.same_accepted_update", core.array_identity(candidates["direct_nll_update"]) == fit["update_array"])
    review.check("direct_nll.cached_admission", fit["all_cached_joint_gates_passed"] is True
                 and fit["next64_tokenization_or_evaluation_used"] is False
                 and fit["parent_statistics_sha256"] == manifest["data_files"]["exposed_parent"]["sha256"])
    stats, metrics = {}, {}
    for panel in PANELS:
        stats[panel], metrics[panel] = statistics(review, parent, panel, writable)
        review.metrics("parent."+panel+".metrics", metrics[panel], result["parent_metrics"][panel])
        record = result["parent_compression"][panel]
        review.check("parent."+panel+".full_identity_link", record["full_logits"] == result["parent_metrics"][panel]["full_logits"])
        if panel == "next64":
            continue
        claimed = result["cache_identity"][panel]
        words = {key: core.same_words(stats[panel][key], exposed[panel+"_"+key]) for key in (
            "hidden", "selected_logits", "label_logits", "frozen_max_logit")}
        review.check("parent."+panel+".exposed_words", all(words.values()) and claimed["words"] == words)
        for field in ("labels", "frozen_top1_token"):
            review.check("parent."+panel+".exposed."+field, core.same_words(stats[panel][field], exposed[panel+"_"+field]))
        for field, error_key in (("log_partition", "max_partition_error"), ("frozen_logmass", "max_frozen_mass_error")):
            error = float(np.abs(stats[panel][field]-exposed[panel+"_"+field]).max())
            review.check("parent."+panel+".exposed."+field, error <= 2e-13)
            review.numerical("parent."+panel+".exposed."+error_key, error, claimed[error_key])
        review.check("parent."+panel+".exposed_flags", claimed["passed"] is True and claimed["labels"] is True and claimed["frozen_top1"] is True)
    review.check("parent.teacher_labels_are_targets", core.same_words(stats["teacher"]["labels"], targets))
    review.metrics("parent.path", core.strict_path(metrics["teacher"], data["scientific_gates"]["rho"]), result["parent_teacher_path"])
    review.metrics("parent.greedy", core.teacher_implied_greedy(stats["teacher"], stats["teacher"]["selected_logits"], writable, targets), result["parent_greedy"])
    review.check("next64.members", set(new) == {"contexts", "labels", "token_starts"})
    review.check("next64.contexts", new["contexts"].shape == (64, 128) and new["contexts"].dtype == np.int64
                 and np.all((new["contexts"] >= 0) & (new["contexts"] < 50304)))
    review.check("next64.labels", new["labels"].shape == (64,) and new["labels"].dtype == np.int64
                 and np.all((new["labels"] >= 0) & (new["labels"] < 50304)))
    review.check("next64.starts", new["token_starts"].dtype == np.int64
                 and np.array_equal(new["token_starts"], data["token_starts"])
                 and np.array_equal(new["token_starts"], 160*np.arange(64)))
    review.check("next64.parent_contexts", core.same_words(new["contexts"], parent["next64_contexts"]))
    review.check("next64.parent_labels", core.same_words(new["labels"], stats["next64"]["labels"]))
    old, transfer = core.read_bound_npz(paths["old_inputs"]), core.read_bound_npz(paths["old_transfer"])
    references = [old[f"case_{i:02d}_prompt"] for i in range(10)]
    panels = dict(protection=(old["protection_contexts"], old["protection_labels"]),
        calibration=(old["holdout_contexts"], old["holdout_labels"]), transfer=(transfer["contexts"], transfer["labels"]),
        fresh64=(exposed["fresh64_contexts"], exposed["fresh64_labels"]))
    for panel, (contexts, labels) in panels.items():
        review.check("parent."+panel+".original_contexts", core.same_words(contexts, parent[panel+"_contexts"]))
        review.check("parent."+panel+".original_labels", core.same_words(labels, stats[panel]["labels"]))
        references.extend(contexts)
    prior = {row.tobytes() for row in references}
    next_words = [row.tobytes() for row in new["contexts"]]
    overlap, duplicate = sum(word in prior for word in next_words), 64-len(set(next_words))
    duplication = dict(reference_context_rows=len(references), exact_reference_overlap=overlap,
                       internal_duplicate_rows=duplicate, passed=len(references) == 186 and overlap == duplicate == 0)
    review.metrics("next64.duplicates", duplication, result["duplicate_check"])
    # Check the canonical duplicate receipt, without relying on an optional top-level alias.
    corpus_tokens = result["duplicate_check"].get("corpus_tokens")
    review.check("next64.token_count_record", type(corpus_tokens) is int
                 and corpus_tokens >= data["minimum_token_count"])
    for key in ("next64_tokenizations_started", "next64_tokenizations_completed"):
        review.check("next64."+key, result.get(key) == 1)
    review.check("next64.tokenization_record", result.get("next64_tokenization_performed") is True)
    review.check("next64.parent_calls", result.get("next64_parent_calls") == 4
                 and result["next64_parent_calls"] == result["phases"]["parent_next64"]["model_counts"]["backbone_calls"])
    return parent, candidates, stats


def verify(manifest_path, expected_sha, artifacts, source, public_sha):
    started, review = time.monotonic(), core.Review()
    manifest_path, artifacts, source = (Path(p).resolve() for p in (manifest_path, artifacts, source))
    result, manifest, answers, stats = {}, {}, [], {}
    complete = scientific = False
    try:
        manifest, data, profile, paths, public, result = bind(
            review, manifest_path, expected_sha, artifacts, public_sha, source)
        review.check("result.schema", result.get("schema") == "pft.direct-nll.next64.actual-result.v1")
        review.check("result.arm_order", [a["id"] for a in result.get("arms", [])] == [x[0] for x in ARMS])
        for key in ("candidate_fits", "reverse_ad_calls", "model_file_writes", "automatic_retries"):
            review.check("execution."+key, result.get(key) == 0)
        review.check("execution.no_next64_selection", result.get("candidate_selection_from_next64") is False)
        review.check("execution.fresh64_exposed", result.get("exposed_fresh64_used_for_fitting") is True)
        full_parent = "parent_evidence" in result and "next64_inputs" in result
        if full_parent:
            parent, candidates, stats = verify_parent(review, artifacts, result, paths, manifest, public, data)
            for spec, arm in zip(manifest["candidates"], result["arms"]):
                try:
                    answers.append(verify_arm(review, artifacts, arm, spec, candidates, parent, stats, manifest["scientific_gates"]))
                except Exception as error:
                    review.check(arm["id"]+".verification_exception", False, exception_type=type(error).__name__)
                    answers.append(dict(id=arm["id"], recomputation_complete=False, verification_error=type(error).__name__))
        else:
            review.check("incomplete_evidence_has_no_success", result.get("complete") is False and result.get("scientific_success") is False)
            if "partial_parent_evidence" in result:
                review.load_npz(artifacts, result["partial_parent_evidence"])
            review.limitations.append("Execution ended without complete parent/input evidence; no missing panel metrics or scientific pass is inferred.")
        within = result["wall_seconds"] <= profile["resource_limit"]["whole_process_seconds"]
        complete = bool(within and "error" not in result and not result["integrity_errors"]
            and result.get("final_parent_restored") and result.get("arms")
            and all(a["evaluated"] and a["parent_restored"] and not a["errors"] for a in result["arms"]))
        review.check("execution.completion_independent_of_science", complete == result["complete"])
        restored = result.get("final_parent_restored", False)
        review.check("restoration.outer_record", bool(restored) == bool(
            result["phases"].get("outer_complete_parent_restoration", {}).get("complete")))
        if restored:
            review.check("restoration.full_parent_sha", result.get("final_parent_state_sha256")
                         == manifest["parent_state_sha256"] == profile["parent_state_sha256"])
        if complete:
            g = len(result["parent_greedy"]["generated_tokens"])
            expected = {"parent_teacher": counter_record(33, 33, 33*128+33*32//2),
                        "parent_greedy": counter_record(g, g, g*128+g*(g-1)//2)}
            expected.update({"parent_"+p: counter_record((PANELS[p]+15)//16, PANELS[p], PANELS[p]*128) for p in QUALITY})
            expected.update({name: counter_record(0, 0, 0) for name in (
                "exposed_parent_identity_before_next64_forward", "parent_evidence", "outer_complete_parent_restoration")})
            phases(review, "parent", result["phases"], expected)
            total = counts(g)
            for arm in result["arms"]:
                for key, value in counts(len(arm["greedy"]["generated_tokens"])).items():
                    total[key] += value
            review.metrics("execution.counts", total, result["model_counts"])
        for key in ("wall_seconds", "cpu_seconds", "max_rss_kib", "output_bytes_before_result"):
            value = result.get(key)
            review.check("execution.cost."+key, isinstance(value, (int, float)) and math.isfinite(value) and value >= 0)
        primary = next((a for a in answers if a["id"] == "direct_nll"), {})
        scientific = bool(complete and primary.get("scientific_success", False))
        if primary:
            review.check("primary.scientific_success", scientific == result["scientific_success"])
        for role, path in paths.items():
            review.check("unchanged_input."+role, core.sha256(path) == manifest["data_files"][role]["sha256"])
        for name, sha in SOURCES.items():
            review.check("unchanged_source."+name, core.sha256(source/name) == sha)
        for name, record in public["files"].items():
            review.check("unchanged_public."+name, core.sha256(core.inside(artifacts, name)) == record["sha256"])
        review.check("unchanged_public_manifest", core.sha256(artifacts/"PUBLIC_ARTIFACTS.json") == public_sha)
    except Exception as error:
        review.check("verification_exception", False, exception_type=type(error).__name__)
        complete = scientific = False
    review.limitations.extend([
        "Whole-vocabulary reconstruction relies on the frozen runner's recorded F32 equality check; parent full 50304-column logits are intentionally not archived.",
        "Unchanged candidate hidden arrays are not stored. Changed arrays and parent identities are checked; unchanged flags remain execution records.",
        "Full-parent restoration SHA and metadata-completion records are checked, without loading a model to remeasure runtime memory.",
        "New token arrays, fixed starts and duplicate controls are checked without retokenization; corpus-to-token correctness remains bound to the frozen tokenizer execution.",
        "Wall/CPU/RSS and checkpoint file sizes are execution records; public artifact bytes and deterministic call/token counts are independently recomputed.",
        "This run has its own generated check count. The previous experiment's 1112 checks are not reused as a count or success claim."])
    code = Path(__file__).resolve().parent
    return dict(schema="pft.direct-nll.next64.independent-review.v1",
        source_sha256={p.name: core.sha256(p) for p in (code/"verify_results.py", code/"bindings.py", code/"math_checks.py")},
        independent_math_core_sha256=CORE_SHA, sealed_manifest_sha256=expected_sha,
        public_artifacts_sha256=public_sha, verification_passed=all(c["passed"] for c in review.checks),
        check_count=len(review.checks), checks=review.checks, failed_checks=[c for c in review.checks if not c["passed"]],
        all_panel_metrics_recomputed=len(answers) == 2 and all(a.get("recomputation_complete", False) for a in answers),
        execution_complete=complete, primary_scientific_success=scientific,
        reported_execution_complete=result.get("complete"), reported_primary_scientific_success=result.get("scientific_success"),
        fixed_primary="direct_nll", arms=answers,
        label_roles={panel: dict(rows=len(s["labels"]), outside_writable=int(np.count_nonzero(~np.isin(s["labels"],
            stats["teacher"]["labels"])))) for panel, s in stats.items()},
        execution_cost_records={k: result.get(k) for k in ("wall_seconds", "cpu_seconds", "max_rss_kib", "model_counts", "bound_file_bytes", "output_bytes_before_result")},
        limitations=review.limitations, comparison_only_atol=core.ATOL, comparison_only_rtol=core.RTOL,
        scientific_gate_tolerance=0, model_calls=0, candidate_fits=0, execution_helper_imports=0,
        independent_math_module_imports=1, wall_seconds=time.monotonic()-started)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--expected-public-artifacts-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.artifacts.resolve() in args.output.resolve().parents:
        parser.error("new output file outside the immutable artifact directory required")
    report = verify(args.manifest, args.expected_manifest_sha256, args.artifacts, args.source,
                    args.expected_public_artifacts_sha256)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: report[k] for k in ("verification_passed", "check_count", "all_panel_metrics_recomputed",
        "execution_complete", "primary_scientific_success", "wall_seconds")}))
    return 0 if report["verification_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
