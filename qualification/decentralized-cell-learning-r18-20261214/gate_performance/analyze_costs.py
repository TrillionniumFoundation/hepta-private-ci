"""Cost decomposition of the independently verified R18 performance result."""
import argparse
import hashlib
import json
from pathlib import Path

PERFORMANCE_SHA = "6191bf3a27568a94ec7da9b2b26ad4b777b830fd1bec97acfa4ebd73a5ff5b63"
PACK_SHA = "cfb43a719be9122aceb727c644d78f7a2e8aa9f856f3eaafe6455141cc1198a4"
ENTRY_SHA = "bc3b589a84a633083547a0da369a922dce57c50087df58376ea95a2bbea577de"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def require(value, message):
    if not value:
        raise ValueError(message)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--compact-transport", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    analysis_bytes = args.analysis.read_bytes()
    compact_bytes = args.compact_transport.read_bytes()
    a, t = json.loads(analysis_bytes), json.loads(compact_bytes)
    require(a["source_manifest_sha256"] == PERFORMANCE_SHA and a["pack_sha256"] == PACK_SHA,
            "verified source binding")
    require(a["arrays_checked"] == 36 and a["array_elements_checked"] == 1123704
            and a["array_differences"] == 0 and len(a["runs"]) == 12, "verified array extent")
    require(t["reconstruction_complete"] is True and t["original_executed"] is True
            and t["original_completed"] is True and t["original_benchmark_requested"] is True
            and t["compact_verification_only"] is False
            and t["original_verify_only_requested"] is False, "actual compact execution")
    require(t["pack_sha256"] == PACK_SHA and t["original_entry_sha256"] == ENTRY_SHA
            and t["pack_bytes"] == 383420 and t["original_entry_bytes"] == 293995
            and t["checked_pack_members"] == 32 and t["npz_members"] == 3
            and t["checked_zip_members"] == 12, "compact original identity/extent")
    by_width = {}
    for width in (8, 256):
        arms = {}
        for arm in ("DIRECT_A", "TIERED_GATE"):
            rows = [r for r in a["runs"] if r["width"] == width and r["arm"] == arm]
            require(len(rows) == 3, "arm repeat count")
            online = sum(r["metrics"]["cpu_ns"] for r in rows)
            boundary = sum(r["metrics"]["boundary_cpu_ns"] for r in rows)
            keys = sorted({key for r in rows for key in r["online_cost_ns"]})
            costs = {key: sum(r["online_cost_ns"].get(key, 0) for r in rows) for key in keys}
            costs["measured_other_cpu_ns"] = sum(r["online_other_ns"] for r in rows)
            require(sum(costs.values()) == online, "disjoint pooled online costs")
            phases = {key: sum(r["boundary_cpu_phases"][key] for r in rows)
                      for key in ("input_prepare_ns", "driver_total_ns", "output_verify_serialize_ns")}
            require(sum(phases.values()) == boundary, "disjoint pooled boundary costs")
            details = {key: sum(r["gate_detail_cpu_ns"].get(key, 0) for r in rows)
                       for key in sorted({k for r in rows for k in r["gate_detail_cpu_ns"]})}
            if arm == "TIERED_GATE":
                require(details["norm_build_ns"] <= costs["candidate_witness_ns"], "nested norm cost")
                require(details["coarse_gate_ns"] + details.get("frozen_fallback_ns", 0)
                        <= costs["candidate_decision_ns"], "nested gate/fallback costs")
            arms[arm] = {
                "identities": [r["identity"] for r in rows],
                "aggregate_online_cpu_ns": online,
                "aggregate_boundary_cpu_ns": boundary,
                "aggregate_boundary_phases_ns": phases,
                "aggregate_driver_outside_online_cpu_ns": phases["driver_total_ns"]-online,
                "aggregate_online_cost_ns": costs,
                "online_cost_fractions": {key: value/online for key, value in costs.items()},
                "aggregate_gate_detail_cpu_ns_nested": details,
                "gate_counts_each_run": [r["gate_counts"] for r in rows],
            }
        paired = []
        for repeat in range(3):
            pair = {r["arm"]: r for r in a["runs"] if r["width"] == width and r["repeat"] == repeat}
            old, new = pair["DIRECT_A"], pair["TIERED_GATE"]
            changes = {key: old["online_cost_ns"].get(key, 0)-new["online_cost_ns"].get(key, 0)
                       for key in sorted(set(old["online_cost_ns"]) | set(new["online_cost_ns"]))}
            changes["measured_other_cpu_ns"] = old["online_other_ns"]-new["online_other_ns"]
            delta = old["metrics"]["cpu_ns"]-new["metrics"]["cpu_ns"]
            require(sum(changes.values()) == delta, "paired stage decomposition")
            decision = old["online_cost_ns"]["candidate_decision_ns"]
            online, boundary = old["metrics"]["cpu_ns"], old["metrics"]["boundary_cpu_ns"]
            paired.append({
                "repeat": repeat, "identities": [old["identity"], new["identity"]],
                "online_saved_cpu_ns_signed": delta,
                "boundary_saved_cpu_ns_signed": boundary-new["metrics"]["boundary_cpu_ns"],
                "stage_saved_cpu_ns_signed": changes,
                "baseline_decision_fraction_online": decision/online,
                "baseline_decision_fraction_boundary": decision/boundary,
                "optimistic_decision_only_amdahl_online": online/(online-decision),
                "optimistic_decision_only_amdahl_boundary": boundary/(boundary-decision),
            })
        by_width[str(width)] = {"arms": arms, "paired_decomposition": paired}
    out = {
        "schema": "r18-gate-complete-cost-decomposition-v1",
        "analysis_sha256": sha(analysis_bytes),
        "compact_transport_receipt_sha256": sha(compact_bytes),
        "widths": by_width,
        "observed_lifecycle": {
            "complete_child_cpu_seconds": a["complete_child_cpu_seconds"],
            "complete_child_wall_ns": a["complete_child_wall_ns"],
            "original_wrapper_self_cpu_ns": a["outer_observed_cpu_ns"],
            "original_wrapper_wall_ns": a["outer_wall_ns"],
            "compact_reconstruction_cpu_seconds": t["reconstruction_cpu_seconds"],
            "compact_reconstruction_wall_seconds": t["reconstruction_wall_seconds"],
            "compact_outer_self_cpu_seconds": t["outer_self_cpu_seconds"],
            "compact_outer_wall_seconds": t["outer_wall_seconds"],
            "child_plus_outer_self_observed_cpu_seconds":
                a["complete_child_cpu_seconds"] + t["outer_self_cpu_seconds"],
        },
        "scope": [
            "Each pooled cost is a sum of all three frozen runs; medians of stages are not added.",
            "Positive signed savings mean DIRECT_A used more measured CPU in that paired run.",
            "Gate detail timers are nested and must not be added again to original online stages.",
            "The decision-only Amdahl calculation sets the old decision cost to zero while holding every other measured baseline cost fixed, including zero added cache cost. It is conditional per baseline run, not a universal cap.",
            "Paired changes in other stages include runtime variability and are not separately proved causal.",
            "Compact outer self CPU already contains original-wrapper self CPU; do not add both.",
            "The observed aggregate adds child CPU to compact outer self CPU. Interpreter startup/source compilation, final compact receipt serialization and provider/router/provisioning costs are not measured by that sum.",
            "No shadow timing, sparse-state change, cross-environment ratio, new floating baseline or generalization claim.",
        ],
    }
    with args.output.open("x") as handle:
        json.dump(out, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"widths": list(by_width), "runs": 12, "cost_partitions_exact": True}))

if __name__ == "__main__":
    main()
