"""Independent readback of the one completed R18 gate qualification; no replay."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE_SHA = "8f1237c32404e76726b672715e160d778829e38e5f3a88384ff12bd0026649c3"
OLD_ARCHIVES = {8: "856a9e5c6f91a1ec0c89952e2c625797d7ee9e07100339953adfb2c294ea665b",
                256: "abac97444a1205ddb60cf832e3af9fa720c06c1ad323e5eb4b5f30f200d99958"}

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=HERE/"qualification_results")
    parser.add_argument("--expected", type=Path, default=HERE.parent/"r17_fast/expected")
    parser.add_argument("--output", type=Path, default=HERE/"analysis.json")
    args = parser.parse_args()
    manifest = json.loads((HERE/"FROZEN_QUALIFICATION.json").read_text())
    require(digest(HERE/"FROZEN_QUALIFICATION.json") == SOURCE_SHA, "source manifest")
    for name, sha in manifest["files"].items():
        require(digest(HERE/name) == sha, "source changed: "+name)
    execution = json.loads((args.results/"execution.json").read_text())
    require(execution["exit_code"] == 0 and execution["timed_out"] is False, "incomplete execution")
    require(execution["source_manifest_sha256"] == SOURCE_SHA, "executed source identity")
    for name, identity in execution["files"].items():
        path = args.results/name
        require(path.stat().st_size == identity["bytes"] and digest(path) == identity["sha256"],
                "output identity: "+name)
    result = json.loads((args.results/"artifacts/results.json").read_text())
    require(result["complete"] is True and result["metadata"]["performance_claim"] is False,
            "qualification scope")
    require(result["metadata"]["source_manifest_sha256"] == SOURCE_SHA, "results source binding")
    require(result["metadata"]["sparse_state_enabled"] is False, "undeclared state optimization")
    require([r["identity"] for r in result["runs"]] == ["RLS8", "DIRECT8", "RLS256", "DIRECT256"],
            "missing or reordered stream")
    expected = {}
    for width, sha in OLD_ARCHIVES.items():
        path = args.expected/("predictions-"+str(width)+"-q24_exact.npz")
        require(digest(path) == sha, "historical archive")
        with np.load(path, allow_pickle=False) as z:
            expected[width] = {name:z[name].copy() for name in ("predictions", "proposals", "statuses")}
    arrays_checked = elements = shadows = 0
    summaries = []
    for row in result["runs"]:
        identity, width = row["identity"], row["width"]
        archive = args.results/"artifacts"/(identity+".npz")
        require(digest(archive) == row["archive_sha256"], "array archive report binding")
        with np.load(archive, allow_pickle=False) as z:
            require(set(z.files) == {"predictions", "proposals", "statuses"}, "array set")
            for name in z.files:
                a, old, recorded = z[name], expected[width][name], row["arrays"][name]
                require(a.dtype == old.dtype and a.shape == old.shape and np.array_equal(a, old),
                        "actual array differs: "+identity+"/"+name)
                require(hashlib.sha256(a.tobytes()).hexdigest() == recorded["sha256"]
                        and a.size == recorded["elements"] and list(a.shape) == recorded["shape"]
                        and str(a.dtype) == recorded["dtype"], "array metadata mismatch")
                require(row["differences_from_frozen"][name] == 0, "reported array difference")
                arrays_checked += 1; elements += a.size
            prediction = z["predictions"]
            accepted, refused = int((prediction >= 0).sum()), int((prediction < 0).sum())
            require(accepted == row["accepted_rows"] and refused == row["refused_rows"],
                    "accept/refuse counts")
            require(row["additional_accepted_rows"] == row["lost_accepted_rows"] == 0,
                    "changed acceptance")
            require([np.flatnonzero(prediction[p] < 0).tolist() for p in (0,1)] == row["abstention_ids"],
                    "refusal identities")
        counts = row["gate_counts"]
        require(counts.get("shadow_mismatches", 0) == 0, "shadow mismatch")
        require(counts["coarse_accepted_rows"]+counts["frozen_fallback_rows"] == counts["coarse_examined_rows"],
                "coarse/fallback partition")
        require(counts["norm_cache_builds"]+counts["zero_rhs_witnesses"] == counts["wrapped_witnesses"],
                "witness/cache partition")
        require(counts["shadow_decisions"] >= prediction.size, "missing shadow decisions")
        extra = counts["shadow_decisions"]-prediction.size
        require(extra == sum(p.get("fallback_rows", 0) for p in row["counts"]), "repeated solver decisions")
        require(sum(row["cost_ns"].values())+row["measured_other_cpu_ns"] == row["cpu_ns"]
                and sum(row["phase_cpu_ns"]) == row["cpu_ns"], "online accounting")
        require(row["shadow_work_inside_online_clock"] is True
                and row["detail_cpu_is_nested_not_additive"] is True
                and row["performance_claim"] is False, "timing scope altered")
        shadows += counts["shadow_decisions"]
        summaries.append({
            "identity": identity, "width": width, "final_decisions": int(prediction.size),
            "accepted": accepted, "refused": refused, "repeated_outer_solver_fallback_decisions": extra,
            "shadow_decisions": counts["shadow_decisions"],
            "coarse_examined_rows": counts["coarse_examined_rows"],
            "coarse_accepted_rows": counts["coarse_accepted_rows"],
            "coarse_fraction_of_examined": counts["coarse_accepted_rows"]/counts["coarse_examined_rows"],
            "delegated_frozen_decision_rows": counts["frozen_fallback_rows"],
            "zero_rhs_rows_by_partition": counts["shadow_decisions"]-counts["coarse_examined_rows"],
            "norm_cache_builds": counts["norm_cache_builds"],
            "largest_individual_cache_python_storage_bytes": counts["norm_cache_python_storage_bytes_peak"],
            "original_state_rebuild_checks": row["rebuild_checks"],
            "array_differences": 0, "whole_decision_shadow_mismatches": 0})
    synthetic, fraction = result["synthetic"], result["fraction"]
    require(synthetic["random_snapshots"] == 512 and synthetic["snapshots"] == 521
            and synthetic["whole_decision_mismatches"] == 0, "synthetic qualification")
    require(fraction["ordinary_systems"] == 100 and fraction["zero_candidate_fault_systems"] == 8
            and fraction["compared"] == 2996 and fraction["false_certificates"] == 0, "Fraction oracle")
    require(result["fraction_gate_counts"]["shadow_decisions"] == fraction["compared"]
            and result["fraction_gate_counts"].get("shadow_mismatches",0) == 0, "Fraction shadow")
    require(result["entry_cpu_outside_online_clocks_ns"]+result["online_clock_cpu_ns_sum"]
            == result["entry_cpu_ns_before_final_write"], "entry accounting")
    out = {
        "schema": "r18-gate-independent-archive-analysis-v1",
        "source_manifest_sha256": SOURCE_SHA,
        "execution_sha256": digest(args.results/"execution.json"),
        "declared_files_hash_checked": len(execution["files"]),
        "arrays_checked": arrays_checked, "array_elements_checked": elements,
        "all_array_differences": 0, "full_stream_shadow_decisions": shadows,
        "synthetic": {k:synthetic[k] for k in ("snapshots","queries","pair_implication_checks",
                                              "accepted","refused","whole_decision_mismatches","input_stream_sha256")},
        "fraction": fraction, "streams": summaries,
        "complete_child_cpu_seconds": execution["child_cpu_seconds"],
        "complete_child_wall_ns": execution["wall_ns"],
        "entry_cpu_outside_online_clocks_ns": result["entry_cpu_outside_online_clocks_ns"],
        "performance_claim": False,
        "memory_scope": "Largest individual added cache includes Python/array object estimates. It is not simultaneous caches or whole-process RSS.",
        "scope": "One instrumented correctness qualification on the old development panel; original failures/refusals and all four streams retained."}
    args.output.write_text(json.dumps(out, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"arrays":arrays_checked,"elements":elements,"shadow_decisions":shadows,
                      "all_differences":0,"cpu_seconds":execution["child_cpu_seconds"]},sort_keys=True))

if __name__ == "__main__":
    main()
