#!/usr/bin/env python3
"""Artifact-only arithmetic/scope audit; no model, DP, optimizer or provider calls."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import time
from fractions import Fraction

ROOT = Path("/home/qian-qi/.local/share/hepta-wsp/workloads/neuron3fa-b49-sign-then-q-v1/original4324_single_row_execution_v1")
INPUT = ROOT / "planning_v1"
OUT = ROOT / "planning_independent_runtime_review_v1"
PINS = {
    "RESULT.json": "8fddfb28684b200841a8534ae23a0528c9b074a693ef4afc5b5cadc768db9873",
    "ROW_SELECTION.private.json": "a9304b6562c4bfc400f6325dd4bfe55065773b6b73e7f9636fe992bab900ff4f",
    "ACTUAL_BETA_ZERO_INFLUENCE.private.json": "c93acf018837d15f9df71dbc9380449d55511226f9dcc33a60400ba599e12b49",
    "BIAS_PLAN.private.json": "6664df93d13fadfed9ab053772c75ae18b25867bd23c8dc7c0a2fe58e63dda8d",
    "BASELINE_ARITHMETIC_LEDGER.json": "62674752244e778a6e07a2293333c4f9930af66d26bb7c6707f47037a521dcb4",
}


def read(name):
    p = INPUT / name
    assert p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PINS[name]
    return raw, json.loads(raw)


def words(text, count):
    raw = bytes.fromhex(text)
    assert len(raw) == count * 8
    vals = struct.unpack("<" + "d" * count, raw)
    assert all(math.isfinite(x) for x in vals)
    return vals


def main():
    cpu0, wall0 = time.process_time(), time.monotonic()
    raw = {}
    data = {}
    for name in PINS:
        raw[name], data[name] = read(name)
    result = data["RESULT.json"]
    select = data["ROW_SELECTION.private.json"]
    influence = data["ACTUAL_BETA_ZERO_INFLUENCE.private.json"]
    plan = data["BIAS_PLAN.private.json"]
    ledger = data["BASELINE_ARITHMETIC_LEDGER.json"]
    assert result["detail"] == plan
    assert result["status"] == plan["status"] == "EXACT_SELECTED_ROW_OUTER_EMPTY"
    assert result["selected_row"] == select["selected_row"] == 11
    assert select["row_count"] == 48
    bounds = words(select["interference_upper_f64_le_hex"], 48)
    heads = words(select["per_head_upper_f64_le_hex"], 144)
    assert all(x >= 0 for x in bounds + heads)
    assert all(bounds[j] == max(heads[j], heads[48 + j], heads[96 + j]) for j in range(48))
    displacements = [Fraction(x) for x in select["exact_body_belief_displacement_squared"]]
    assert len(displacements) == 48 and all(x >= 0 for x in displacements)
    selection = min(range(48), key=lambda j: (bounds[j], displacements[j], j))
    assert selection == 11 and bounds[selection] == select["selected_interference_upper"]
    assert select["all_48_rows_considered_before_any_row_readout"] is True
    assert select["neural_head_dot_calls_in_this_function"] == 0
    actual = Fraction(influence["maximum_absolute_difference_exact"])
    limit = Fraction(influence["certified_limit_exact"])
    assert 0 <= actual <= limit
    assert limit == Fraction.from_float(bounds[selection])
    assert influence["pass"] is True and influence["violations"] == 0
    active = [x["active_states"] for x in select["fold_proofs"]]
    assert active == [28758, 9831, 6252]
    assert sum(active) == influence["exact_rows"] == plan["statistics"]["rational_eta_rows"] == 44841
    for proof in select["fold_proofs"]:
        assert Fraction.from_float(words(proof["two_fold_error_upper_f64_le_hex"], 1)[0]) >= Fraction(proof["two_fold_error_exact"])
    outer, inner = plan["outer"], plan["inner"]
    lower, upper = Fraction(outer["lower_exact"]), Fraction(outer["upper_exact"])
    ilower, iupper = Fraction(inner["lower_exact"]), Fraction(inner["upper_exact"])
    assert lower > upper and lower > Fraction(1, 8) and upper < -Fraction(1, 8)
    assert ilower >= lower and iupper <= upper
    assert Fraction(outer["lower_witness"]["value"]) == lower
    assert Fraction(outer["upper_witness"]["value"]) == upper
    assert outer["empty"] is True and inner["empty"] is True
    assert plan["candidate_beta"] is None and result["candidate"] is None
    stats = plan["statistics"]
    assert sum(stats[k] for k in ("two_possible_safe_sides", "only_fixed_possible_safe",
        "only_continuation_possible_safe", "neither_possible_safe", "no_legal_continuation")) == stats["states"] == 59256
    assert stats["neither_possible_safe"] == 110
    assert stats["states"] - stats["no_legal_continuation"] == active[0]
    assert select["array_subtractions"] == 48 * 59256
    assert select["array_absolute_products"] == 48 * 44841
    assert ledger == {"baseline_value_DP_states": 59256,
                      "exact_one_step_advantage_rows": 222609,
                      "uncertain_advantages_retained_possible": 769}
    phases = result["phase_reports"]
    assert len(phases) == result["actual_requests"] == 2
    assert [x["operation"]["phase"] for x in phases] == ["hidden", "readouts"]
    for phase in phases:
        assert phase["status"] == "PARTIAL_CALCULATION_COMPLETE"
        assert phase["rows_requested"] == phase["rows_returned"] == phase["parsed_rows"] == 59256
        assert phase["full_encoder_calls"] == phase["new_worlds"] == phase["candidate_checkpoint_files_created"] == 0
        assert phase["effect_authority"] is False and phase["all_state_noninferiority_established"] is False
    hidden = phases[0]["actual_partial_primitive_counts"]
    readouts = phases[1]["actual_partial_primitive_counts"]
    assert hidden["hidden_dot_requested"] == hidden["hidden_dot_returned"] == hidden["tanh_returned"] == 59256
    assert hidden["head_dot_requested"] == hidden["head_dot_returned"] == 0
    assert readouts["head_dot_requested"] == readouts["head_dot_returned"] == readouts["head_bias_additions"] == 8 * 59256
    assert readouts["sigmoid_requested"] == readouts["sigmoid_returned"] == 2 * 59256
    assert readouts["parameter_bias_additions"] == 3
    assert all(phases[1][k] == 0 for k in ("baseline_action_mismatches",
        "baseline_head_word_mismatches", "baseline_score_word_mismatches"))
    assert result["full_body_forwards"] == result["new_worlds"] == result["gradient_calls"] == result["optimizer_calls"] == 0
    assert result["source_changes"] == result["runtime_changes"] == result["input_changes"] == []
    assert result["process_cleanup_unresolved"] is False and result["final_resource_gate"]["passed"] is True
    assert result["fresh512_accessed"] is False and result["final1024_accessed"] is False
    assert result["NDU_status"] == "Unpriced"
    for name in PINS:
        assert (INPUT / name).read_bytes() == raw[name]
    report = {
        "schema": "hepta.original4324.single-row.independent-record-arithmetic-review.v1",
        "status": "RECORDED_ARITHMETIC_COUNTS_AND_SCOPE_PASS",
        "input_sha256": PINS,
        "selected_row": selection,
        "selection_48_rows_and_tie_rule_checked": True,
        "per_head_to_max_bound_mapping_checked": True,
        "maximum_actual_difference_exact": str(actual),
        "certified_limit_exact": str(limit),
        "certified_slack_exact": str(limit - actual),
        "outer_lower_exact": str(lower), "outer_upper_exact": str(upper),
        "outer_contradiction_gap_exact": str(lower - upper),
        "inner_interval_is_subset_checked": True,
        "complete_state_partition_count": 59256,
        "active_legal_q_rows": 44841, "retained_uncertain_advantage_rows": 769,
        "recorded_partial_requests": 2, "recorded_full_encoder_calls": 0,
        "recorded_readout_folds": 474048, "recorded_sigmoid_calls": 118512,
        "recorded_hidden_row_folds_and_tanh": 59256,
        "recorded_candidate_and_owner_effects": 0,
        "scope": [
            "Independent exact arithmetic and counter consistency of five immutable recorded summaries.",
            "The necessary outer interval is empty for the selected row and declared local-safe/functional-score family.",
            "This is not an infeasibility theorem for all rows, all 4324-weight edits, or full end-to-end noninferiority.",
            "Negative one-step advantage can be offset by future candidate value; the declared local-safe family is a sufficient restriction.",
            "Baseline word/action parity is producer evidence from the readouts phase; no new neural computation was performed here.",
            "Per-state witness derivation and original DP were not independently recomputed in this review."
        ],
        "new_partial_or_full_neural_calls": 0, "new_DP_calls": 0, "new_optimizer_calls": 0,
        "input_files_unchanged": True, "cost_scope": "after standard-library imports through final input reread",
        "cpu_seconds": time.process_time() - cpu0, "wall_seconds": time.monotonic() - wall0,
    }
    payload = (json.dumps(report, indent=2, allow_nan=False) + "\n").encode()
    fd = os.open(OUT / "REVIEW.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(payload); f.flush(); os.fsync(f.fileno())
    print(json.dumps({"status": report["status"], "bytes": len(payload),
                      "sha256": hashlib.sha256(payload).hexdigest(),
                      "new_neural_calls": 0, "new_DP_calls": 0}), flush=True)


if __name__ == "__main__":
    main()
