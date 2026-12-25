"""Nine-gate conjunction; the original five-gate decision remains a separate value."""
from e96_search import CHECKS
from staged_decision import validate_decision
from saved_error_budget import need

ROBUST_CHECKS = ("robust_root_strict_increase", "robust_quality_nondecrease",
                 "robust_pixel_error_nonincrease", "robust_MAC_nonincrease")
SIGNS = ("negative_quality_delta", "pixel_delta", "MAC_delta")


def combine(original, certificate):
    need(type(original) is dict and set(original["checks"]) == CHECKS,
         "original_five_gate_record")
    validate_decision(original)
    need(certificate["epsilon"] == [1, 512] and certificate["eta"] == 5
         and certificate["context_count"] == 512
         and certificate["context_set"] == "(511/512)*uniform_512+(1/512)*simplex_512"
         and certificate["TV_ball_substitution"] is False
         and certificate["new_exp_log_calls"] == 0 and set(certificate["hard"]) == set(SIGNS),
         "same_fixed_context_polytope_not_a_TV_ball")
    hard = [certificate["hard"][name]["nonincrease"] for name in SIGNS]
    need(all(type(v) is bool for v in hard), "three_complete_robust_cheap_gates")
    status, root = certificate["root_status"], certificate["root"]
    if status == "not_evaluated":
        need(root is None and original["disposition"] == "cheap_rejected",
             "skipped_root_is_unknown_not_zero")
        strict = None
    else:
        need(status in ("certified_strict", "certified_not_strict", "unresolved_enclosure")
             and type(root) is dict, "evaluated_robust_root_certificate")
        strict = root["strict"]
        need(strict is (True if status == "certified_strict" else
                        False if status == "certified_not_strict" else None),
             "exact_robust_root_status")
    checks = dict(zip(ROBUST_CHECKS, [strict, *hard]))
    expected = False if any(v is False for v in checks.values()) else (
        True if all(v is True for v in checks.values()) else None)
    need(certificate["all_four_conditions"] is expected, "consistent_four_gate_conjunction")
    original_ok = original["accepted"] is True
    accepted = original_ok and expected is True
    unresolved = original_ok and expected is None
    return dict(schema="hepta.e96.robust-first-feasible.decision.v1",
        original_five_decision=original, robust_checks=checks, accepted=accepted,
        disposition="accepted" if accepted else "robust_unresolved" if unresolved else "rejected",
        comparison_scope="Original five gates AND fixed-epsilon four gates on the same512 contexts",
        robust_Armijo_claimed=False, selection_is_provisional_until_parent_and_actual_H=True,
        production_adopted=False, real_holdout_qualified=False)
