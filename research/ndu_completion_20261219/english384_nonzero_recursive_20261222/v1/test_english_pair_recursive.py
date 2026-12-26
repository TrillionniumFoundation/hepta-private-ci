"""Frozen source-only checks. Root may invoke run_fixed_checks once after review.
No NumPy, encoder, learned weights, dataset, host, network or training is used.
"""
from fractions import Fraction as F
from english_pair_math import HISTORIES, Q32, nominal_budget
from english_pair_recursive import (actor_controls, compare_catalogues, phi,
                                    recursive_catalogue, work_new)


def two_atoms():
    zero, one = [0] * 384, [1] + [0] * 383
    rows = [
        {"episode_id": e, "sides": [
            {"prefix": "left hidden", "full": "left " + word},
            {"prefix": "right zero", "full": "right zero"}]}
        for e, word in (("a", "zero"), ("b", "one"))]
    labels = {"a": [0, 0], "b": [1, 0]}
    features = {"a": [[list(zero), list(zero)], [list(zero), list(zero)]],
                "b": [[list(zero), list(one)], [list(zero), list(zero)]]}
    scores = {"a": [[0, 0], [0, 0]], "b": [[0, 1], [0, 0]]}
    stop = {e: {str(h): 0 for h in HISTORIES} for e in ("a", "b")}
    left = {e: {str(h): (1 if not h else 0) for h in HISTORIES} for e in ("a", "b")}
    return rows, labels, scores, features, stop, left


def as_fraction(pair):
    return F(int(pair[0]), int(pair[1]))


def run_fixed_checks():
    out = {"schema": "hepta.english-pair.recursive-fixed-checks.v1",
           "complete": False, "passed": False, "cases": [], "first_error": None,
           "checks_started": 0, "checks_passed": 0, "catalogue_calls": [],
           "comparisons": [], "operator_work": work_new(),
           "actual_model_calls": 0, "fits": 0}
    current = None

    def start(name):
        nonlocal current
        current = {"case": name, "complete": False, "checks": []}
        out["cases"].append(current)

    def check(name, condition):
        out["checks_started"] += 1
        record = {"name": name, "passed": bool(condition)}
        current["checks"].append(record)
        if not condition:
            raise AssertionError(name)
        out["checks_passed"] += 1

    def call(*args, **kwargs):
        result = recursive_catalogue(*args, **kwargs)
        out["catalogue_calls"].append(result)
        return result

    def compare(a, b):
        result = compare_catalogues(a, b)
        out["comparisons"].append(result)
        return result

    try:
        work = out["operator_work"]
        start("C1_nonzero_invariant_map")
        check("phi_minus1", phi(work, [0, 0], F(-1)) == F(-67, 64))
        check("lower_fixed", phi(work, [0, 0], F(-4)) == -4)
        check("upper_fixed", phi(work, [0, 0], F(0)) == 0)
        check("f0_distinct", phi(work, [0, 0], F(-1), "f0") == -1)
        current["complete"] = True

        start("C2_reveal_and_joint_correlation")
        early = (phi(work, [0, 0], F(0)) + phi(work, [0, 0], F(-2))) / 2
        late = phi(work, [0, 0], F(-1))
        correlated = (phi(work, [0, 0], F(-1, 16)) +
                      phi(work, [0, 0], F(-33, 16))) / 2
        anticorrelated = phi(work, [0, 0], F(-17, 16))
        current["values"] = {k: [str(v.numerator), str(v.denominator)]
                             for k, v in (("early", early), ("late", late),
                                          ("correlated", correlated),
                                          ("anticorrelated", anticorrelated))}
        check("early", early == F(-33, 32))
        check("late", late == F(-67, 64))
        check("reveal_gap", early - late == F(1, 64))
        check("correlated", correlated == F(-17951, 16384))
        check("anticorrelated", anticorrelated == F(-18207, 16384))
        check("same_marginals_gap", correlated - anticorrelated == F(1, 64))
        current["complete"] = True

        start("C3_true_P_and_representation")
        check("positive_P", phi(work, [Q32 // 8] * 2, F(-1)) == F(-1069, 1024))
        check("negative_P", phi(work, [-Q32 // 8] * 2, F(-1)) == F(-1075, 1024))
        p = [Q32 // 8, -Q32 // 8]
        true = actor_controls((0,), p, nominal_budget((0,)), 1)
        masked = actor_controls((0,), p, nominal_budget((0,)), 1, "mask-P")
        check("only_two_coordinates", masked[1:3] == [0, 0] and
              masked[:1] + masked[3:] == true[:1] + true[3:])
        check("true_P_unchanged", p == [Q32 // 8, -Q32 // 8])
        current["complete"] = True

        start("C4_complete_two_atom_oracle")
        rows, labels, scores, features, stop, left = two_atoms()
        oracle = call(rows, labels, scores, features, None)
        check("complete", oracle["complete"] and oracle["first_error"] is None)
        check("nonlinear_root", as_fraction(oracle["root"]["value"]) ==
              F(-109862535, 1073741824))
        check("risk", oracle["root"]["risk"] == [["0", "1"], ["0", "1"]])
        check("mean_G", as_fraction(oracle["root"]["mean_terminal_utility"]) == F(-395, 4096))
        check("groups", oracle["work"]["groups"] == 8)
        check("all_atom_work", (oracle["work"]["terminal_atoms"],
              oracle["work"]["refine_atoms"], oracle["work"]["phi_calls"],
              oracle["work"]["target_slots"], oracle["work"]["feature_words"]) ==
              (10, 8, 8, 28, 3072))
        current["complete"] = True

        start("C5_one_fixed_policy_same_law_gain")
        candidate = call(rows, labels, scores, features, None, selected=left)
        baseline = call(rows, labels, scores, features, None, selected=stop)
        comparison = compare(candidate, baseline)
        check("two_fixed_complete", candidate["complete"] and baseline["complete"])
        check("same_fixed_value", candidate["root"]["value"] == oracle["root"]["value"])
        check("baseline_value", as_fraction(baseline["root"]["value"]) == F(-2313, 4096))
        check("gain", as_fraction(comparison["same_mu_gain"]) == F(496476537, 1073741824))
        check("risk_delta", comparison["risk_delta"] == [["-1", "2"], ["0", "1"]])
        check("mean_G_gain", as_fraction(comparison["mean_terminal_utility_gain"]) == F(959, 2048))
        check("arithmetic_only", comparison["complete"] and
              comparison["arithmetic_quality_gate_passed"] and
              comparison["production_adopted"] is False and
              comparison["physical_resource_gate"] is None)
        current["complete"] = True

        start("C6_information_and_head_join_reject")
        bad = {e: dict(stop[e]) for e in stop}
        bad["b"][str(())] = 1
        bad_policy = call(rows, labels, scores, features, None, selected=bad)
        rows2, labels2, scores2, features2, _, _ = two_atoms()
        scores2["b"][1][0] = 1
        bad_head = call(rows2, labels2, scores2, features2, None)
        check("hidden_id_rejected", not bad_policy["complete"] and
              bad_policy["first_error"]["message"] == "policy may use only the observed group")
        check("hidden_prefix_retained", len(bad_policy["work"]["prefix"]) == 1 and
              bad_policy["work"]["prefix"][0]["stage"] == "admitted")
        check("head_rejected", not bad_head["complete"] and
              bad_head["first_error"]["message"] ==
              "shared task head is a function of visible full384")
        current["complete"] = True

        start("C7_physical_P_intervention_not_representation")
        changed_p = {e: {str(h): ([0, 0] if not h else [Q32 // 8] * 2)
                         for h in HISTORIES} for e in ("a", "b")}
        changed = call(rows, labels, scores, features, changed_p, selected=left)
        mismatch = compare(changed, candidate)
        check("new_system_computed", changed["complete"])
        check("comparison_rejected", not mismatch["complete"] and
              mismatch["first_error"]["message"] == "same common_input_pin required")
        check("no_adoption", not mismatch["arithmetic_quality_gate_passed"] and
              not mismatch["production_adopted"])
        current["complete"] = True

        start("C8_domain_scope_and_operator_identity")
        rejections = []
        for p, y in (([0, 0], F(1)), ([Q32 + 1, 0], F(-1))):
            try:
                phi(work, p, y)
                rejections.append(None)
            except ValueError as exc:
                rejections.append(str(exc))
        scope = call(rows, labels, scores, features, None,
                     source_scope="production_failure_law")
        mismatch = compare(dict(candidate, mode="f0"), candidate)
        check("domain_rejects", rejections ==
              ["invariant continuation box", "bounded P2"])
        check("unknown_failure_law_rejected", not scope["complete"] and
              scope["first_error"]["message"] ==
              "failure-inclusive production law not supplied")
        check("cross_operator_rejected", not mismatch["complete"] and
              mismatch["first_error"]["message"] == "same mode required")
        check("scope_no_value", scope["root"] is None and scope["groups"] == [])
        current["complete"] = True

        out["complete"] = True
        out["passed"] = True
    except Exception as exc:
        out["complete"] = False
        out["passed"] = False
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc),
                              "case": None if current is None else current["case"]}
    return out
