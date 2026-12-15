"""Compare actual full/subset development runs; audit merge tests use marked fixtures."""
import copy
import hashlib
import json
import pathlib
import time

from experiment import CONDITIONS, LESIONS, select
from merge import merge_audit, merge_selection
from model import operation_bounds


def erase_seconds(value):
    if isinstance(value, dict):
        return {k: erase_seconds(v) for k, v in value.items() if k != "seconds"}
    if isinstance(value, list):
        return [erase_seconds(v) for v in value]
    return value


def main():
    started = time.perf_counter()
    allowed = CONDITIONS + LESIONS
    full = select("CartPole-v1", 0, "development", include_lesions=True)
    parts = [{"phase": "selection", "complete": True,
              "result": select("CartPole-v1", 0, "development", conditions=allowed[i:i+2])}
             for i in range(0, len(allowed), 2)]
    merged = merge_selection(parts)
    for key in ("conditions", "selection_records", "root_snapshot_digest", "seed_namespace"):
        assert erase_seconds(merged[key]) == erase_seconds(full[key]), key
    folder = pathlib.Path(__file__).resolve().parent
    old = json.loads((folder / "development-bundled-cartpole.json").read_text())["result"]
    for condition, item in old["conditions"].items():
        assert full["conditions"][condition]["snapshot_digest"] == item["snapshot_digest"]
    assert [r for r in full["selection_records"] if r["condition"] in old["conditions"]] == old["selection_records"]
    overhead = merged["execution_overhead"]
    assert overhead["extra_root_executions"] == 5
    assert overhead["repeated_root_cost"]["env_steps"] == 5 * full["root_cost"]["env_steps"]
    rejected = 0
    for bad in ([parts[0], *parts], parts[:-1]):
        try:
            merge_selection(bad)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("overlap or omission accepted")
    controls = [c for c in allowed if c != "adaptive"]
    plan = {"trials": [{"episode_id": f"CartPole-v1/0/{c}/{i}", "comparison": c,
                         "coin": i % 2, "seed": i * 16 + j}
                        for i in range(512) for j, c in enumerate(controls)]}
    total = len(plan["trials"])
    def part(start, stop, observed, complete):
        rows = copy.deepcopy(plan["trials"][start:start+observed])
        for row in rows:
            row["op_counts"] = dict.fromkeys(operation_bounds("CartPole-v1"), 0)
            row["op_counts"]["env_steps"] = 1
        return {"phase": "audit", "complete": complete, "execution_id": f"FIXTURE-{start}", "elapsed_seconds": 1., "result": {
            "task": "CartPole-v1", "replicate": 0, "n_per_comparison": 512,
            "selection_sha256": "FIXTURE-NOT-AUDIT", "plan_sha256": "FIXTURE-NOT-AUDIT",
            "episode_operation_bounds": operation_bounds("CartPole-v1"),
            "plan_total_trials": total, "trial_interval": [start, stop],
            "rows": rows}}
    left, right = part(0, 8, 8, True), part(8, 16, 4, False)
    joined, complete = merge_audit([right, left], plan)
    assert not complete and joined["missing_planned_trials"] == total - 12
    assert joined["n_per_comparison"] == 512 and [r["episode_id"] for r in joined["rows"]] == [r["episode_id"] for r in plan["trials"][:12]]
    duplicate = copy.deepcopy(left)
    duplicate["execution_id"] = "FIXTURE-REPLAY"
    resumed = part(12, 16, 4, True)
    restored, _ = merge_audit([right, left, left, duplicate, resumed], plan)
    assert len(restored["rows"]) == 16 and restored["physical_cost_lower"]["env_steps"] == 24
    assert restored["physical_cost_upper"]["env_steps"] == 24 + 4*500
    assert restored["execution_overhead"]["input_checkpoints"] == 5
    assert restored["execution_overhead"]["physical_execution_count"] == 4
    tampered = copy.deepcopy(right)
    tampered["result"]["rows"][0]["seed"] += 1
    conflict = copy.deepcopy(duplicate)
    conflict["result"]["rows"][0]["op_counts"]["env_steps"] += 1
    for bad in ([left, conflict], [left, tampered]):
        try:
            merge_audit(bad, plan)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("overlap or changed assignment accepted")
    output = {"passed": True, "kind": "development_equivalence_and_synthetic_merge_checks",
        "exact_condition_snapshots": len(allowed), "exact_selection_records": len(full["selection_records"]),
        "unchanged_v1_condition_snapshots": len(old["conditions"]),
        "extra_root_executions": 5, "extra_root_env_steps": overhead["repeated_root_cost"]["env_steps"],
        "rejected_bad_batches": rejected, "synthetic_audit_missing": total - 12,
        "seconds": time.perf_counter() - started,
        "sources": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                    (folder / "model.py", folder / "experiment.py", folder / "merge.py")}}
    (folder / "batch_checks.json").write_text(json.dumps(output, sort_keys=True, indent=2) + "\n")
    print(json.dumps(output, sort_keys=True))


if __name__ == "__main__":
    main()
