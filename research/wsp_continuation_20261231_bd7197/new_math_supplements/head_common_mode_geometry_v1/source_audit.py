"""Metadata-only source/old-qualification audit; no audited imports or arrays.

Draft: not compiled or executed when authored. No edit or execution admission.
Only stdout is written. --repository-root must contain the pinned source files.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

EXPECTED = json.loads(r'''[
  {
    "role": "contract",
    "path": "research/wsp_continuation_20261231_bd7197/fresh_validation_original_source/tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/contract.py",
    "bytes": 9909,
    "sha256": "351152703c89f5717cb44c02b0c3e3331918baae0fca2132a016319d9042bbe0"
  },
  {
    "role": "admission",
    "path": "research/wsp_continuation_20261231_bd7197/fresh_validation_original_source/tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/admission.py",
    "bytes": 10881,
    "sha256": "8cd4dc223fdc80552e4a317d4eeddec5577a19210ed5d5a1393453ce1b3cb419"
  },
  {
    "role": "source_freeze",
    "path": "research/wsp_continuation_20261231_bd7197/fresh_validation_original_source/tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/SOURCE_FREEZE.json",
    "bytes": 7439,
    "sha256": "e96353ebd4d1bfd0827a2dd044996b892b168192393637ba0f8b74d5b9d4491a"
  },
  {
    "role": "posterior_guard",
    "path": "research/wsp_continuation_20261231_bd7197/positive_belief_residual/joint_positive_v1/recovery_v1/posterior_guard.py",
    "bytes": 5385,
    "sha256": "4ffbc05df2e4cce7a350ba621ca1617214dfad37a6978bac0944b8f11187f54f"
  },
  {
    "role": "stored_ops",
    "path": "research/wsp_continuation_20261231_bd7197/positive_belief_residual/joint_positive_v1/recovery_v1/frozen_stored_ops.py",
    "bytes": 2563,
    "sha256": "7549086fe53de2d1aa2db226efcc5269c607f4277912d54be1591de99b535b00"
  },
  {
    "role": "hcsn_qualification",
    "path": "research/wsp_continuation_20261231_bd7197/positive_belief_residual/joint_positive_v1/recovery_v1/actual_once/hcsn_consumer/QUALIFICATION.json",
    "bytes": 4855,
    "sha256": "1dffabd57ef13895019ec3f790645689165c9f943f471781757e81cc1f2eec8e"
  },
  {
    "role": "ewma_qualification",
    "path": "research/wsp_continuation_20261231_bd7197/positive_belief_residual/joint_positive_v1/recovery_v1/actual_once/ewma_consumer/QUALIFICATION.json",
    "bytes": 4945,
    "sha256": "ef997fcdeaf0c88562ef22b57c72023291049b0438084cf184eb3341c9cd95e6"
  }
]''')
FIXED_COMMIT = "6b10376f5497738146388dbca5a7d4df130cf185"

def need(condition, message):
    if not condition:
        raise ValueError(message)

def classify_certified_transfer(saved_score_hex, total_difference_bound_exact):
    """Apply a previously proved |new-old| bound; do not construct it.

    This is not a readout, bound validation or execution authorization. The caller
    must bind both stored fields, the saved feature row and arithmetic model.
    """
    old = Fraction.from_float(float.fromhex(saved_score_hex))
    bound = Fraction(total_difference_bound_exact)
    need(bound >= 0, "A nonnegative proven total bound is required")
    if old-bound > 0:
        return {"classification": 1, "status": "CONDITIONAL_ON_VALID_BOUND"}
    if old+bound <= 0:
        return {"classification": -1, "status": "CONDITIONAL_ON_VALID_BOUND"}
    return {"classification": None, "status": "UNRESOLVED_MARGIN"}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository-root", required=True)
    args = parser.parse_args()
    root = Path(args.repository_root).resolve()
    contents, readback = {}, []
    for item in EXPECTED:
        path = root/item["path"]
        need(path.is_file() and not path.is_symlink(), "Regular source/JSON file required")
        with path.open("rb") as stream:
            raw = stream.read(item["bytes"]+1)
        need(len(raw) == item["bytes"], "Source/JSON size changed: "+item["role"])
        digest = hashlib.sha256(raw).hexdigest()
        need(digest == item["sha256"], "Source/JSON hash changed: "+item["role"])
        contents[item["role"]] = raw.decode("utf-8")
        readback.append(dict(item, actual_path=str(path)))
    score_literal = ("def score(field, h):\n"
        "    values = np.asarray(h, dtype=np.float64) @ field.astype(np.float64).T\n"
        "    return float(values[1]-values[0])")
    need(score_literal in contents["contract"], "Pinned two-dot consumer is absent")
    freeze = json.loads(contents["source_freeze"])
    prefix = "tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/"
    need(freeze["source_sha256"][prefix+"contract.py"] == EXPECTED[0]["sha256"]
         and freeze["source_sha256"][prefix+"admission.py"] == EXPECTED[1]["sha256"],
         "Original source freeze does not bind contract and admission")
    historical = {}
    for rep in ("hcsn", "ewma"):
        old = json.loads(contents[rep+"_qualification"])
        guard, stored = old["original_guard_check"], old["stored_check"]
        need(old["representation"] == rep and old["status"] == "completed"
             and old["accepted"] is True and old["head_readout_rows_completed"] == 354,
             "Historical qualification role changed")
        need(guard["protected_rows"] == 354 and guard["stored_metric_budget"] == 4
             and guard["accepted"] is True and guard["failed_margin_rows"] == [],
             "Historical guard fields changed")
        need(all(stored[k] is True for k in (
             "accepted", "stored_budget_pass", "new_and_parent_rows_centered",
             "effective_q_a_nonnegative", "q_pair_antisymmetric",
             "original_guard_metric_matches_two_row_cost")),
             "Historical subspace/cost declaration changed")
        cost = Fraction(stored["actual_two_output_absolute_cost_exact"])
        need(0 <= cost <= 4, "Historical reported cost is outside its stated budget")
        historical[rep] = {
            "bound_historical_qualification_accepted": True,
            "reported_exact_cost": str(cost),
            "candidate_array_sha256": old["candidate_array_sha256"],
            "actual_new_array_or_guard_recheck": False,
        }
    result = {
        "schema": "hepta.two-row-head.metadata-source-diagnostic.v1",
        "source_identity_checks_pass": True,
        "fixed_commit_for_source_paths": FIXED_COMMIT,
        "bindings_read": readback,
        "consumer": "two promoted-F32 F64 row dots, then row1-row0",
        "prediction": "+1 iff score>0; otherwise -1",
        "universal_real_score_kernel": "same added vector in both rows",
        "admitted_fields_already_centered": True,
        "common_mode_edit_allowed_by_existing_contract": False,
        "actual_budget": "sum_j original_RMS_j * abs(delta_effective_j) <= 4",
        "equals_two_row_absolute_cost_only_under_proved_constraints": True,
        "primary_nonnegativity": "effective q plus coefficients a>=0 with paired -a",
        "nonnegativity_is_not_on_full_W_or_delta_W": True,
        "frobenius_minimum_is_not_the_existing_budget": True,
        "historic_records": historical,
        "raw_rows_proven_to_be_financial_call_put_values": False,
        "new_stored_budget_qualification": False,
        "new_354_row_qualification": False,
        "new_task_quality_qualification": None,
        "parameter_write_authorized": False,
        "scientific_execution_admitted": False,
        "new_weight_array_reads": 0, "model_calls": 0, "head_calls": 0,
        "native_calls": 0, "optimization_calls": 0, "training_steps": 0,
        "production_adoption_count": 0,
    }
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))

if __name__ == "__main__":
    main()
