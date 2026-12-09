"""Exact finite components, not neural qualification or simulated training."""

from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import tempfile

from joint_gate import (
    PROFILE, ROOT_LOWER, ROOT_UPPER, DIFFERENCE_WIDTH, CAP_BIAS,
    Bindings, Proposal, JointPlan, Capital, RootRecord, Block, digest,
    root_id, evaluate_block, reserve_candidate, decision_receipt, selected_model_if_current,
)
from positive_rr import draw_shape
from proper_kernel import Interval
from risk import four_particle_risk, known_finite_law_risk, deterministic_baseline_risk


def kernel(x, y):
    return Interval.point(int(x == y))


def broad_kernel(x, y):
    value = F(int(x == y))
    return Interval(max(F(), value - F(1, 1000)), min(F(1), value + F(1, 1000)))


def rejected(call):
    try:
        call()
    except (ValueError, TypeError, FileExistsError):
        return 1
    raise AssertionError("An invalid scientific binding or arithmetic contract was accepted")


def proper_risk_component():
    atoms, law = (0, 1, 2, 3), (F(1, 2), F(1, 4), F(1, 8), F(1, 8))
    targets, weights = (0, 1), (F(1, 3), F(2, 3))
    expected, worlds = F(), 0
    true, _ = known_finite_law_risk(atoms, law, targets, weights, kernel)
    for observations in product(atoms, repeat=4):
        probability = F(1)
        for y in observations:
            probability *= law[y]
        exact, _ = four_particle_risk(observations, targets, weights, kernel)
        enclosed, _ = four_particle_risk(observations, targets, weights, broad_kernel)
        assert exact.lower == exact.upper and enclosed.lower <= exact.lower <= enclosed.upper
        expected += probability * exact.lower
        worlds += 1
    assert expected == true.lower == true.upper
    lower, _ = four_particle_risk((0, 1, 2, 3), atoms, (F(1, 4),) * 4, kernel)
    upper, upper_evidence = four_particle_risk((1,) * 4, (0,), (F(1),), kernel)
    assert lower.lower == lower.upper == F(-1, 4) and upper.lower == upper.upper == 2
    fixed, _ = deterministic_baseline_risk(3, targets, weights, kernel)
    safe, _ = deterministic_baseline_risk(0, (0,), (F(1),), kernel)
    assert fixed.lower == fixed.upper == 1 + F(5, 9) and safe.lower == safe.upper == 0
    wrong_without_qq = F(upper_evidence["proper_student_term"]["lower"])
    assert wrong_without_qq == 1 < F(3, 2) < upper.lower
    return {"complete_four_particle_worlds": worlds, "risk_expectation": str(expected),
            "known_finite_population_risk": true.json(), "sharp_negative_sample": lower.json(),
            "sample_attaining_two": upper.json(), "deterministic_baseline_risk": fixed.json(),
            "known_feasible_deterministic_baseline": safe.json(),
            "omitting_QQ_falsely_passes_cap_3_over_2": str(wrong_without_qq),
            "negative_controls": ["sample_risk_assumed_nonnegative", "absolute_risk_upper_assumed_one", "QQ_omitted"]}


def exact_stopped_null(law, upper, alpha, horizon, fractions=(F(1),), weights=(F(1),), bits=32):
    """Enumerate a bounded-null process until crossing, zero, or finite horizon."""
    assert sum(p for _, p in law) == 1 and sum(x * p for x, p in law) == 0
    bets = tuple(f / upper for f in fractions)
    scale = 1 << bits
    false_crossing = expected_stopped_lower = expected_stopped_ideal = F()
    leaves = prefix_count = 0

    def visit(values, ideal, probability, depth):
        nonlocal false_crossing, expected_stopped_lower, expected_stopped_ideal, leaves, prefix_count
        value = sum(w * F(c, scale) for w, c in zip(weights, values, strict=True))
        true_value = sum(w * c for w, c in zip(weights, ideal, strict=True))
        assert value <= true_value and all(F(c, scale) <= v for c, v in zip(values, ideal, strict=True))
        crossed = value >= 1 / alpha
        if crossed or depth == horizon or not any(values):
            leaves += 1
            false_crossing += probability * crossed
            expected_stopped_lower += probability * value
            expected_stopped_ideal += probability * true_value
            return
        for x, p in law:
            prefix_count += 1
            factors = tuple(1 - bet * x for bet in bets)
            following = tuple(c * f.numerator // f.denominator for c, f in zip(values, factors, strict=True))
            visit(following, tuple(a * b for a, b in zip(ideal, factors, strict=True)), probability * p, depth + 1)

    visit((scale,) * len(bets), (F(1),) * len(bets), F(1), 0)
    assert false_crossing <= alpha and expected_stopped_lower <= expected_stopped_ideal == 1
    return {"horizon": horizon, "expanded_prefixes": prefix_count, "terminal_prefixes": leaves,
            "false_crossing_probability": str(false_crossing), "alpha": str(alpha),
            "expected_stopped_ideal_capital": str(expected_stopped_ideal),
            "expected_stopped_lower_capital": str(expected_stopped_lower),
            "all_pathwise_rounding_bounds_verified": True}


def null_components():
    h = DIFFERENCE_WIDTH / 2
    ndu = exact_stopped_null(((-h, F(1, 2)), (h, F(1, 2))), DIFFERENCE_WIDTH + CAP_BIAS,
                             F(1, 8), 12, (F(1), F(1, 2)), (F(1, 2), F(1, 2)))
    # Four IID Bernoulli(1/2) delivered paths against deterministic target 0:
    # U-stat risk=j(j-1)/6, so E[risk]=1/2 exactly. This is an actual proper-risk null.
    risk_law = ((F(-1, 2), F(5, 16)), (F(-1, 6), F(6, 16)),
                (F(1, 2), F(4, 16)), (F(3, 2), F(1, 16)))
    risk = exact_stopped_null(risk_law, F(3, 2), F(1, 8), 8)
    capital = Capital(F(1), (F(1),), (F(1),), 8)
    ideal = F(1)
    for _ in range(128):
        capital.advance(F(-1, 200))  # Upper endpoint for a true -1/100 increment.
        ideal *= F(101, 100)
        assert capital.value() <= ideal
    rounded_up_one_step = F(3, 2)
    exact_one_step = F(9, 8)
    assert rounded_up_one_step > exact_one_step
    # Seven favorable masks then eight unfavorable masks: deterministic cycling
    # can reject a true GLOBAL null before the second stratum is ever read.
    wrong_cycle = Capital(F(1), (F(1),), (F(1),), 64)
    for _ in range(7):
        wrong_cycle.advance(F(-1))
    assert wrong_cycle.crossed(F(1, 100)) and F(8, 15) * 2 >= 1
    return {"ndu_bounded_null": ndu, "actual_four_path_risk_null": risk,
            "upper_interval_and_dyadic_lower": {"calculated_lower": str(capital.value()), "ideal_true_increment_capital": str(ideal)},
            "negative_round_up_capital": {"incorrect": str(rounded_up_one_step), "ideal": str(exact_one_step)},
            "negative_cyclic_15_mask_example": {"global_risk": "16/15", "risk_cap": "1", "first_7_masks_risk": "0",
                                                   "capital_after_first_7": str(wrong_cycle.value()), "alpha": "1/100",
                                                   "claimed_IID_crossing_probability_would_be_one": True}}


def fixture():
    pin = lambda label: hashlib.sha256(label.encode()).hexdigest()
    bindings = Bindings(pin("old"), pin("new"), pin("population"), pin("kernel"), pin("Q"),
                        pin("ndu"), pin("proper-risk"), pin("registered-generation-contract"), digest(PROFILE.specification()))
    proposal = Proposal(1, bindings, pin("preproposal-history"))
    plan = JointPlan(F(1, 20), F(1, 2), F(), F(1, 2), F(1), 100, maximum_candidates=4)
    # A deliberately fixed component address, not a claim to a fresh experiment.
    case = {"freeze_sha256": pin("fixture-freeze"), "block_index": 1, "component_only": True}
    shape = draw_shape(PROFILE, lambda a, t, r: (False, {"component_only": True}))
    public = pin("public")
    roots = {}
    for arm, model, output, inverse in (("incumbent", bindings.incumbent_model_sha256, 1, ROOT_UPPER),
                                        ("candidate", bindings.candidate_model_sha256, 0, ROOT_LOWER)):
        roots[arm] = tuple(RootRecord(root_id(case, arm, i), model, public, bindings.target_law_sha256,
                                      bindings.ndu_objective_sha256, bindings.generation_contract_sha256,
                                      bindings.rr_profile_sha256, shape,
                                      Interval.point(inverse), output, (0, 0, 0),
                                      pin(f"delivery-{arm}-{i}"), pin(f"root-{arm}-{i}")) for i in range(4))
    block = Block(bindings, digest(case), public, roots["incumbent"], roots["candidate"], (0,), (F(1),))
    return plan, proposal, case, block


def binding_and_gate_components():
    plan, proposal, case, block = fixture()
    difference, risk, receipt = evaluate_block(plan, proposal, case, block, kernel)
    assert difference.lower == difference.upper == -DIFFERENCE_WIDTH and risk.lower == risk.upper == 0
    assert receipt["shape_declared_complete_outputs"] == 8 and receipt["shape_declared_core"] == 24
    failures = 0
    failures += rejected(lambda: evaluate_block(plan, proposal, case, replace(block, role="TEST"), kernel))
    failures += rejected(lambda: evaluate_block(plan, proposal, case, replace(block, issued_case_sha256="f" * 64), kernel))
    for field in ("model_sha256", "public_sha256", "target_law_sha256", "ndu_objective_sha256",
                  "generation_contract_sha256", "profile_sha256", "root_id"):
        row = replace(block.candidate_roots[0], **{field: "f" * 64})
        changed = replace(block, candidate_roots=(row, *block.candidate_roots[1:]))
        failures += rejected(lambda b=changed: evaluate_block(plan, proposal, case, b, kernel))
    row = replace(block.candidate_roots[0], designated_first_address=(0, 0, 1))
    failures += rejected(lambda: evaluate_block(plan, proposal, case, replace(block, candidate_roots=(row, *block.candidate_roots[1:])), kernel))
    failures += rejected(lambda: evaluate_block(replace(plan, uniform_QQ_upper=F(1, 2)), proposal, case, block, kernel))
    failures += rejected(lambda: JointPlan(F(1, 20), F(1, 2), F(), F(1, 2), F(1), 10, role="DEV"))
    alpha = plan.alpha(1)
    ndu = Capital(DIFFERENCE_WIDTH + CAP_BIAS, (F(1),), (F(1),), 64)
    risk_capital = Capital(F(3, 2), (F(1),), (F(1),), 64)
    failures += rejected(lambda: decision_receipt(proposal, "admitted_both_conditions", 1, ndu, risk_capital, alpha, "c" * 64))
    retained = decision_receipt(proposal, "retained_budget_exhausted", 0, ndu, risk_capital, alpha, "c" * 64)
    assert selected_model_if_current(retained, proposal.bindings) == proposal.bindings.incumbent_model_sha256
    # This deterministic possible observation sequence checks state transitions;
    # it is not claimed to be an actual IID measurement or acceptance experiment.
    count = 0
    while not (ndu.crossed(alpha[1]) and risk_capital.crossed(alpha[2])):
        if not ndu.crossed(alpha[1]):
            ndu.advance(difference.upper + CAP_BIAS)
        if not risk_capital.crossed(alpha[2]):
            risk_capital.advance(risk.upper - plan.risk_cap)
        count += 1
        assert count < 100
    admitted = decision_receipt(proposal, "admitted_both_conditions", count, ndu, risk_capital, alpha, "c" * 64)
    assert selected_model_if_current(admitted, proposal.bindings) == proposal.bindings.candidate_model_sha256
    for name in ("incumbent_model_sha256", "candidate_model_sha256", "population_sha256", "kernel_sha256",
                 "target_law_sha256", "ndu_objective_sha256", "risk_objective_sha256", "generation_contract_sha256"):
        changed = replace(proposal.bindings, **{name: "f" * 64})
        failures += rejected(lambda b=changed: selected_model_if_current(admitted, b))
    with tempfile.TemporaryDirectory(prefix="hepta-joint-gate-component-") as temporary:
        reserve_candidate(temporary, plan, proposal)
        failures += rejected(lambda: reserve_candidate(temporary, plan, proposal))
        failures += rejected(lambda: reserve_candidate(temporary, replace(plan, ndu_alpha_fraction=F(1, 3)), replace(proposal, candidate_index=2)))
        changed = replace(proposal, candidate_index=2, bindings=replace(proposal.bindings, population_sha256="f" * 64))
        failures += rejected(lambda: reserve_candidate(temporary, plan, changed))
    finite_sum = sum(plan.alpha(i)[0] for i in range(1, 5))
    anytime = replace(plan, maximum_candidates=None)
    anytime_sum = sum(anytime.alpha(i)[0] for i in range(1, 1001))
    assert finite_sum == plan.family_alpha and anytime_sum == plan.family_alpha * F(1000, 1001)
    return {"bound_forest_values": receipt, "invalid_bindings_and_decisions_rejected": failures,
            "retained_when_budget_exhausted": retained["selected_model_sha256"],
            "synthetic_possible_observation_sequence_crossing_blocks": count,
            "both_conditions_required": True, "finite_family_spend": str(finite_sum),
            "first_1000_anytime_candidate_spend": str(anytime_sum), "formal_TEST_selection_rejected": True,
            "neural_execution_or_statistical_acceptance_experiment": False}


def constant_path_budget():
    # Favorable constant observations give arithmetic cost illustrations only.
    # They neither bound sample size under variance nor guarantee convergence.
    alpha = F(1, 20 * 32 * 2)
    rows = []
    for gain in (F(1, 10), F(1, 100), F(1, 1000)):
        for kind, upper, offset in (("ndu", DIFFERENCE_WIDTH + CAP_BIAS, CAP_BIAS),
                                    ("risk_cap", F(19, 10), F())):
            for mode, fractions, weights in (("one_maximum_bet", (F(1),), (F(1),)),
                                             ("fixed_13_bet_mixture", tuple(F(1, 2**j) for j in range(13)), (F(1, 13),) * 13)):
                process = Capital(upper, fractions, weights, 64)
                while not process.crossed(alpha):
                    process.advance(-gain + offset)
                    assert process.count < 100000
                rows.append({"condition": kind, "constant_observed_margin": str(gain), "mode": mode,
                             "test_alpha": str(alpha), "blocks_to_cross_on_this_constant_path": process.count,
                             "maximum_complete_outputs_if_both_models_always_evaluated": 1000 * process.count,
                             "maximum_core_if_both_models_always_evaluated": 1240 * process.count})
    return {"rows": rows, "not_a_uniform_sample_complexity_bound": True,
            "fixed_candidate_count": 32, "family_alpha": "1/20", "two_equal_test_allocations": True,
            "risk_example_cap": "1/10", "risk_example_uniform_QQ_upper": "1"}


def main():
    root = Path(__file__).resolve().parent
    result = {"schema": "hepta.joint-ndu-risk-gate.exact-components.v1", "status": "passed",
              "proper_risk": proper_risk_component(), "null_processes": null_components(),
              "bindings_and_gate": binding_and_gate_components(), "constant_path_planning": constant_path_budget(),
              "rr_profile": PROFILE.specification(), "exact_cap_bias": str(CAP_BIAS),
              "neural_paths": 0, "optimizer_updates": 0, "actual_new_candidate_accepted": False,
              "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                                 for name in ("joint_gate.py", "risk.py", "components.py", "proper_kernel.py", "positive_rr.py")}}
    (root / "COMPONENT_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "passed", "risk_worlds": result["proper_risk"]["complete_four_particle_worlds"],
                      "rejected_invalid_bindings": result["bindings_and_gate"]["invalid_bindings_and_decisions_rejected"],
                      "neural_paths": 0, "optimizer_updates": 0}))


if __name__ == "__main__":
    main()
