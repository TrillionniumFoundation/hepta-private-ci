"""Independent finite-law error enumeration and weighted-NDU counterexample."""
from dataclasses import FrozenInstanceError
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import product
from math import comb
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import sys
import time
import ndu_task_constraint as s

HERE = Path(__file__).resolve().parent
D = Decimal
WEIGHTED_SHA = "12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd"


def dec(value):
    if isinstance(value, Fraction):
        return D(value.numerator)/D(value.denominator)
    return D.from_float(value) if isinstance(value, float) else D(value)


def candidates(ids, scores, work):
    return tuple(s.FrozenCandidate(k, score, bound, "frozen-policy:"+k, "known-all-path-bound:"+k)
                 for k, score, bound in zip(ids, scores, work))


def statistical_protocol(method):
    ids = ("baseline", "bad_high_rank", "good_low_rank", "bad_middle_rank")
    risk = s.calibration.FrozenProtocol(ids, ids[0], math.log(2.), 0., 1., .05, (32, 64), method=method)
    return s.FrozenSelectionProtocol(risk, candidates(ids, (0., 3., 1., 2.), (2,)*4),
                                     2, "fixed_ranking_scores", "predeclared-score-order-v1")


def row_types():
    low = Fraction(1, 2)+Fraction(1, 10**8)
    span = 1-low
    return tuple(tuple(float(x) for x in row) for row in
        ((1, low, low+span/5, 1), (low, 1, low, 1), (1, 1, low, low)))


def count_law(n):
    """Exact multinomial integer mass with common denominator 50**n."""
    rows = []
    for c0 in range(n+1):
        for c1 in range(n-c0+1):
            c2 = n-c0-c1
            weight = comb(n, c0)*comb(n-c0, c1)*19**c0*21**c1*10**c2
            rows.append(((c0, c1, c2), weight))
    assert sum(weight for _, weight in rows) == 50**n
    return rows


def independent_decision(protocol, counts, values):
    """Direct theorem equations; no imported radius or selection calls."""
    n, k, inspections = sum(counts), len(protocol.candidates), len(protocol.risk.sample_sizes)
    alpha, width = dec(protocol.risk.alpha), D("0.5")
    assert protocol.risk.floor == .5 and protocol.risk.width == .5
    single_tail = alpha/(2*(k-1)*inspections)
    log_inverse = -(single_tail.ln())
    supported, uppers = [True], [D(0)]
    for column in range(1, k):
        differences = [dec(row[column])-dec(row[0]) for row in values]
        mean = sum((D(count)*difference for count, difference in zip(counts, differences)), D(0))/n
        variance = sum((D(count)*(difference-mean)**2 for count, difference in zip(counts, differences)), D(0))/(n-1)
        if protocol.risk.method == "hoeffding":
            radius = 2*width*(log_inverse/(2*n)).sqrt()
        else:
            logarithm = log_inverse+D(2).ln()
            radius = (2*variance*logarithm/n).sqrt()+14*width*logarithm/(3*(n-1))
        upper = min(width, mean+radius)
        uppers.append(upper)
        supported.append(upper <= 0)
    eligible = [i for i in range(k) if supported[i] and protocol.candidates[i].max_work <= protocol.hard_work_cap]
    winner = max(eligible, key=lambda i: (protocol.candidates[i].ranking_value, -i))
    return winner, tuple(uppers)


def enumerate_statistical_errors():
    values = row_types()
    probabilities = (Fraction(19, 50), Fraction(21, 50), Fraction(1, 5))
    true_moments = tuple(sum((p*Fraction(row[j]) for p, row in zip(probabilities, values)), Fraction(0))
                         for j in range(4))
    differences = tuple(value-true_moments[0] for value in true_moments)
    assert differences[1] > 0 and differences[2] < 0 and differences[3] > 0
    bad, blocks, results = {1, 3}, count_law(32), []
    with localcontext() as context:
        context.prec = 100
        for method in ("hoeffding", "empirical_bernstein"):
            protocol = statistical_protocol(method)
            true_selection = s.select_known_population_moments(protocol, true_moments)
            assert true_selection["selected_id"] == "good_low_rank"
            tables, single_checks, dataset_count = {}, {}, 0
            maximum_upper_difference = 0.
            for n in protocol.risk.sample_sizes:
                table, false_mass, bound_failure_mass = {}, 0, 0
                selection_masses = [0]*4
                for counts, weight in count_law(n):
                    sample = [row for row, count in zip(values, counts) for _ in range(count)]
                    actual = s.evaluate_moment_rows(protocol, sample)
                    selected, independent_uppers = independent_decision(protocol, counts, values)
                    assert actual["selected_id"] == protocol.risk.candidate_ids[selected]
                    actual_uppers = [row["risk_witness"]["paired_moment_difference_upper"] for row in actual["candidates"]]
                    maximum_upper_difference = max(maximum_upper_difference,
                        max(abs(float(independent)-observed) for independent, observed in zip(independent_uppers, actual_uppers)))
                    violation = selected in bad
                    bound_failure = any(differences[i] > Fraction(actual_uppers[i]) for i in range(1, 4))
                    assert not violation or bound_failure
                    table[counts] = (violation, bound_failure, selected)
                    false_mass += weight*violation
                    bound_failure_mass += weight*bound_failure
                    selection_masses[selected] += weight
                    dataset_count += 1
                denominator = 50**n
                single_checks[str(n)] = {"false_adoption_probability": float(Fraction(false_mass, denominator)),
                    "paired_bound_failure_probability": float(Fraction(bound_failure_mass, denominator)),
                    "selection_probabilities": {k: float(Fraction(mass, denominator)) for k, mass in
                                                zip(protocol.risk.candidate_ids, selection_masses)}}
                tables[n] = table
            false_numerator = bound_numerator = pairs = 0
            for first, weight_first in blocks:
                for added, weight_added in blocks:
                    final = tuple(a+b for a, b in zip(first, added))
                    first_event, final_event = tables[32][first], tables[64][final]
                    weight = weight_first*weight_added
                    if first_event[0] or final_event[0]:
                        false_numerator += weight
                    if first_event[1] or final_event[1]:
                        bound_numerator += weight
                    pairs += 1
            denominator = 50**64
            false_probability = Fraction(false_numerator, denominator)
            bound_failure = Fraction(bound_numerator, denominator)
            assert false_probability <= bound_failure <= Fraction(protocol.risk.alpha)/2
            assert maximum_upper_difference < 2e-14
            results.append({"method": method, "candidate_count": 4, "sample_sizes": [32, 64],
                "alpha": protocol.risk.alpha, "paired_family_budget": protocol.risk.alpha/2,
                "independently_checked_count_datasets": dataset_count,
                "two_prefix_count_block_pairs": pairs,
                "maximum_upper_bound_difference": maximum_upper_difference,
                "false_adoption_over_any_inspection_exact": str(false_probability),
                "false_adoption_over_any_inspection": float(false_probability),
                "paired_bound_failure_over_any_inspection_exact": str(bound_failure),
                "paired_bound_failure_over_any_inspection": float(bound_failure),
                "single_inspections": single_checks,
                "true_population_moments": [str(x) for x in true_moments],
                "known_population_selected_id": true_selection["selected_id"]})
    return results


def load_weighted():
    path = HERE/"frozen_weighted_implicit_feedback.py"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == WEIGHTED_SHA
    name = "hepta_constraint_weighted_12ac94ca"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run_fixed_plan(plan, observations):
    queried = 0
    while plan[0] == "query":
        assert queried < len(observations)
        bit = observations[queried]
        queried += 1
        plan = plan[bit+1]
    return plan[1], queried+1


def weighted_counterexample():
    w = load_weighted()
    signal = w.SignalLaw(Fraction(1, 5), Fraction(4, 5))
    configurations = [w.FeedbackConfig(Fraction(1, 2), signal, budget, .02, .01, False)
                      for budget in (2, 3, 1)]
    decisions = [w.solve_feedback(config) for config in configurations]
    ids = ("query_once", "query_twice", "direct_stop")
    assert decisions[1].value > decisions[0].value > decisions[2].value
    query_fee, stop_fee = Fraction(.02), Fraction(.01)
    atoms = []
    for target, observations in product((0, 1), product((0, 1), repeat=2)):
        probability = Fraction(1, 2)
        for bit in observations:
            probability *= Fraction(4, 5) if bit == target else Fraction(1, 5)
        returns, work, correct = [], [], []
        for decision in decisions:
            output, steps = run_fixed_plan(decision.plan, observations)
            success = int(output == target)
            cost = stop_fee+(steps-1)*query_fee
            returns.append(Fraction(success)-cost)
            work.append(steps)
            correct.append(success)
        atoms.append((probability, tuple(returns), tuple(work), tuple(correct)))
    assert sum(row[0] for row in atoms) == 1
    all_path_bounds = tuple(max(row[2][i] for row in atoms) for i in range(3))
    assert all_path_bounds == (2, 3, 1)
    correctness = tuple(sum(row[0]*row[3][i] for row in atoms) for i in range(3))
    assert correctness == (Fraction(4, 5), Fraction(4, 5), Fraction(1, 2))
    risk = s.calibration.FrozenProtocol(ids, ids[0], 4., -.1, 1., .05, (32, 64))
    protocol = s.FrozenSelectionProtocol(risk,
        candidates(ids, tuple(d.value for d in decisions), all_path_bounds),
        3, "deterministic_recursive_values", "frozen-weighted-module:"+WEIGHTED_SHA)
    with localcontext() as context:
        context.prec = 120
        moments = tuple(sum((dec(prob)*(-4*(dec(ret[i])-dec(risk.lower))).exp()
                             for prob, ret, work, correct in atoms), D(0)) for i in range(3))
        ce = tuple(dec(risk.lower)-moment.ln()/4 for moment in moments)
        # Same Bernoulli correctness law, exactly one additional deterministic tariff.
        assert abs((ce[0]-ce[1])-dec(query_fee)) < D("1e-110")
        assert abs(moments[1]/moments[0]-(4*dec(query_fee)).exp()) < D("1e-110")
        selected = s.select_known_population_moments(protocol, tuple(Fraction(x) for x in moments))
        assert selected["selected_id"] == "query_once"
        assert selected["eligible_ids"] == ["query_once"]
    return {"source_sha256": WEIGHTED_SHA, "target_observation_atoms": len(atoms),
            "preference_features_frozen_to_zero": True,
            "unchanged_ndu_values": {k: d.value for k, d in zip(ids, decisions)},
            "physical_ce_eta4": {k: float(value) for k, value in zip(ids, ce)},
            "correctness_probabilities_exact": {k: str(value) for k, value in zip(ids, correctness)},
            "whole_path_work_bounds_from_complete_law": dict(zip(ids, all_path_bounds)),
            "risk_rejected_higher_ndu_candidate": "query_twice", "selected_id": selected["selected_id"],
            "additional_query_cost_exact_binary64_literal": str(query_fee),
            "analytic_order_certificate": "CE(query_twice) = CE(query_once) - query_fee < CE(query_once)",
            "population_moment_arithmetic": "120-digit Decimal; strict rejected-candidate order also follows from the exact cost-shift identity",
            "original_objective_or_dependencies_changed": False}


def preserve_ndu_order_and_budget():
    ids = ("baseline", "safe_high_ndu", "safe_best_ce", "over_budget")
    risk = s.calibration.FrozenProtocol(ids, ids[0], 1., 0., 1., .05, (4096,), method="hoeffding")
    protocol = s.FrozenSelectionProtocol(risk, candidates(ids, (0., 5., 2., 10.), (2, 2, 2, 4)),
                                       3, "fixed_ranking_scores", "fixed-score-order-for-purpose-test")
    moments = (.8, .6, .5, .4)
    known = s.select_known_population_moments(protocol, moments)
    sampled = s.evaluate_moment_rows(protocol, [moments]*4096)
    assert known["selected_id"] == sampled["selected_id"] == "safe_high_ndu"
    assert known["eligible_ids"] == sampled["eligible_ids"] == list(ids[:3])
    assert moments[2] < moments[1]
    return {"known_selected": known["selected_id"], "statistical_selected": sampled["selected_id"],
            "lower_risk_but_lower_objective_candidate": "safe_best_ce",
            "higher_objective_but_over_budget_candidate": "over_budget",
            "deterministic_full_path_work": dict(zip(ids, (2, 2, 2, 4))),
            "hard_cap": 3, "risk_certification_sample_count": 4096,
            "objective_preserved_as_frozen_ranking": True}


def small_session_protocol():
    ids = ("baseline", "improved")
    risk = s.calibration.FrozenProtocol(ids, ids[0], 1., 0., 1., .05, (32, 64), method="hoeffding")
    return s.FrozenSelectionProtocol(risk, candidates(ids, (0., 1.), (1, 2)),
                                     2, "fixed_ranking_scores", "deterministic-session-fixture")


def session_checks():
    protocol = small_session_protocol()
    session = s.ConstrainedSession(protocol)
    session.add_net_returns(tuple("request-"+str(i) for i in range(31)), [(.2, .8)]*31, [(1, 2)]*31)
    try:
        session.inspect()
    except ValueError:
        pass
    else:
        raise AssertionError("unplanned 31-row inspection accepted")
    session.add_net_returns(("request-31",), [(.2, .8)], [(1, 2)])
    first = session.inspect()
    assert first["selected_id"] == "improved"
    first["selected_id"] = "tampered"
    assert session.inspect()["selected_id"] == "improved"
    session.add_net_returns(tuple("request-"+str(i) for i in range(32, 64)), [(.2, .8)]*32, [(1, 2)]*32)
    assert session.inspect()["selected_id"] == "improved"
    try:
        session.protocol = protocol
    except AttributeError:
        pass
    else:
        raise AssertionError("session frozen-protocol reference was mutable")
    try:
        session.add_net_returns(("request-0",), [(.2, .8)], [(1, 2)])
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate or excess sample accepted")
    try:
        session.inspect()
    except RuntimeError:
        pass
    else:
        raise AssertionError("invalidated session still issued a receipt")
    violated = s.ConstrainedSession(protocol)
    try:
        violated.add_net_returns(("work-breach",), [(.2, .8)], [(1, 3)])
    except ValueError:
        pass
    else:
        raise AssertionError("observed hard-bound violation accepted")
    try:
        violated.inspect()
    except RuntimeError:
        pass
    else:
        raise AssertionError("hard-bound breach was silently discarded")
    return {"planned_prefixes_checked": [32, 64], "extra_prefix_rejected": 31,
            "repeat_receipt_isolated": True, "protocol_reference_read_only": True,
            "duplicate_or_extra_rows_invalidate_session": True,
            "realized_work_breach_invalidates_session": True,
            "observed_maximum_used_as_all_path_certificate": False}


def rejection_checks():
    protocol = small_session_protocol()
    c = protocol.candidates
    ids = protocol.risk.candidate_ids
    recursive_risk = s.calibration.FrozenProtocol(ids, ids[0], 1., 0., 1., .05, (32,),
                                                 score_kind="exact_conditional_recursive_value")
    tests = [
        ("sampled_ndu_as_external_risk", lambda: s.FrozenSelectionProtocol(recursive_risk, c, 2, "fixed_ranking_scores", "x")),
        ("wrong_calibration_object", lambda: s.FrozenSelectionProtocol({}, c, 2, "fixed_ranking_scores", "x")),
        ("candidate_order_mismatch", lambda: s.FrozenSelectionProtocol(protocol.risk, c[::-1], 2, "fixed_ranking_scores", "x")),
        ("baseline_hard_budget_failure", lambda: s.FrozenSelectionProtocol(protocol.risk, candidates(ids, (0., 1.), (3, 2)), 2, "fixed_ranking_scores", "x")),
        ("boolean_hard_cap", lambda: s.FrozenSelectionProtocol(protocol.risk, c, True, "fixed_ranking_scores", "x")),
        ("noninteger_work_bound", lambda: s.FrozenCandidate("a", 1., 2., "policy", "bound")),
        ("negative_work_bound", lambda: s.FrozenCandidate("a", 1., -1, "policy", "bound")),
        ("missing_bound_identity", lambda: s.FrozenCandidate("a", 1., 2, "policy", "")),
        ("missing_policy_identity", lambda: s.FrozenCandidate("a", 1., 2, "", "bound")),
        ("nonfinite_frozen_rank", lambda: s.FrozenCandidate("a", float("nan"), 2, "policy", "bound")),
        ("boolean_rank", lambda: s.FrozenCandidate("a", True, 2, "policy", "bound")),
        ("unknown_rank_semantics", lambda: s.FrozenSelectionProtocol(protocol.risk, c, 2, "sampled_terminal_return_as_ndu", "x")),
        ("missing_rank_identity", lambda: s.FrozenSelectionProtocol(protocol.risk, c, 2, "fixed_ranking_scores", "")),
        ("unplanned_inspection", lambda: s.evaluate_moment_rows(protocol, [(.7, .5)]*33)),
        ("missing_moment_column", lambda: s.evaluate_moment_rows(protocol, [(.7,)]*32)),
        ("invalid_moment_value", lambda: s.evaluate_moment_rows(protocol, [(.7, -.1)]*32)),
        ("nonfinite_moment_value", lambda: s.evaluate_moment_rows(protocol, [(.7, float("nan"))]*32)),
        ("missing_population_moment", lambda: s.select_known_population_moments(protocol, (.7,))),
        ("invalid_population_moment", lambda: s.select_known_population_moments(protocol, (.7, -.1))),
        ("nonfinite_population_moment", lambda: s.select_known_population_moments(protocol, (.7, float("nan")))),
        ("change_frozen_rank", lambda: setattr(c[1], "ranking_value", 100.)),
        ("change_frozen_inspection_contract", lambda: setattr(protocol.risk, "sample_sizes", (32, 48, 64))),
    ]
    rejected = []
    for name, fn in tests:
        try:
            fn()
        except (ValueError, TypeError, FrozenInstanceError):
            rejected.append(name)
        else:
            raise AssertionError("invalid contract accepted: "+name)
    return rejected


def qualify():
    start = time.perf_counter()
    result = {"status": "passed", "profile": s.PROFILE, "benchmark_rows_read": 0,
              "real_media_training_performed": False,
              "weighted_known_law_counterexample": weighted_counterexample(),
              "objective_and_hard_budget_checks": preserve_ndu_order_and_budget(),
              "independent_exact_error_enumeration": enumerate_statistical_errors(),
              "session_contract_checks": session_checks(), "rejections": rejection_checks(),
              "scope": "conditional finite-policy population feasibility; no pointwise or general neural-training optimality claim"}
    names = ("ndu_task_constraint.py", "verify_ndu_task_constraint.py", "frozen_policy_moment_calibration.py",
             "frozen_weighted_implicit_feedback.py", "QUALIFICATION_PROTOCOL.json")
    result["source_sha256"] = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in names}
    assert result["source_sha256"]["frozen_policy_moment_calibration.py"] == s.CALIBRATION_SHA256
    assert result["source_sha256"]["frozen_weighted_implicit_feedback.py"] == WEIGHTED_SHA
    result["elapsed_seconds"] = time.perf_counter()-start
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(HERE/"qualification.json"))
    args = parser.parse_args()
    result = qualify()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({"status": result["status"], "methods": len(result["independent_exact_error_enumeration"]),
                      "rejections": len(result["rejections"]), "elapsed_seconds": result["elapsed_seconds"],
                      "output": str(output)}))


if __name__ == "__main__":
    main()
