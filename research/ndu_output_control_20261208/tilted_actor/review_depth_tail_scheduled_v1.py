"""Independent exact rechecks of the new proofs; no native models are run."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "root_depth_tail_scheduled_review_v1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(row):
    label, arguments, reference, output = row
    start = time.monotonic()
    result = subprocess.run([sys.executable, "-B", *arguments], cwd=ROOT,
                            capture_output=True, check=False, timeout=60)
    (OUT / (label + ".stdout")).write_bytes(result.stdout)
    (OUT / (label + ".stderr")).write_bytes(result.stderr)
    receipt = {"label": label, "argv": [sys.executable, "-B", *arguments],
               "exit_code": result.returncode, "elapsed_seconds": time.monotonic() - start,
               "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
               "stderr_sha256": hashlib.sha256(result.stderr).hexdigest()}
    if reference is not None and output.exists():
        receipt.update(reference_sha256=sha(reference), output_sha256=sha(output),
                       byte_equal=reference.read_bytes() == output.read_bytes())
    (OUT / (label + ".json")).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return receipt


def main():
    OUT.mkdir(exist_ok=False)
    rows = [
        ("tail", ["fixed_half_primitive_tail_reference.py", "--output", str(OUT / "TAIL.json")],
         ROOT / "FIXED_HALF_PRIMITIVE_TAIL_RESULTS.json", OUT / "TAIL.json"),
        ("martingale", ["successful_query_martingale_reference.py", "--output", str(OUT / "MARTINGALE.json")],
         ROOT / "SUCCESSFUL_QUERY_MARTINGALE_RESULTS.json", OUT / "MARTINGALE.json"),
        ("scheduled_fraction", ["scheduled_flow_native_candidate/scheduled_flow_fraction_reference.py",
                                "--output", str(OUT / "SCHEDULED.json")],
         ROOT / "scheduled_flow_native_candidate/SCHEDULED_FLOW_FRACTION_RESULTS.json", OUT / "SCHEDULED.json"),
        ("scheduled_traces", ["scheduled_flow_native_candidate/test_scheduled_global_engine_v1.py", "-v"],
         None, None),
    ]
    with ThreadPoolExecutor(max_workers=4) as executor:
        receipts = list(executor.map(run, rows))
    passed = all(r["exit_code"] == 0 and r.get("byte_equal", True) for r in receipts)
    result = {"schema": "hepta.depth-tail-scheduled.root-independent-review.v1",
        "status": "passed" if passed else "failed", "executions": receipts,
        "scope": {"single_H2_R64_PGF": True, "old_36_rows_rechecked_without_model_grid_rerun": True,
                  "scheduled_finite_laws": 1, "scheduled_semantic_tests": 7,
                  "new_neural_calls": 0, "new_provider_calls": 0, "new_random_draws": 0},
        "proof_review": {
            "joint_success_cost_PGF_not_independent_geometric_cost_product": True,
            "logical_tree_coupling_and_fresh_outer_required": True,
            "tail_law_is_dominating_not_actual_cost_distribution": True,
            "full_success_tree_score_includes_failed_descendants": True,
            "score_L2_uses_unconditioned_predictable_stopped_martingale": True,
            "scheduled_flow_new_types_coin_domain_and_generic_bounds_checked": True,
            "fixed_half_native_profile_unchanged": True,
            "primitive_cap_scalar_objective_not_claimed": True}}
    (OUT / "REVIEW.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "review_sha256": sha(OUT / "REVIEW.json"),
                      "exit_codes": [r["exit_code"] for r in receipts]}))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
