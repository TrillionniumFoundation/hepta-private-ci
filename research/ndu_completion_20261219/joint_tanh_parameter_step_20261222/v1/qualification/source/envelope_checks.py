"""Six fixed contract examples beyond the three original parameter cases."""
from fractions import Fraction as F

import joint_global_bounds as gb
import joint_interval_primitives as jp
import step_math as sm


def run(ledger):
    cases = []

    def check(case, name, ok, evidence=None):
        ledger.check(case, name, ok, evidence)

    def save(case, evidence):
        row = sm.json_ready(dict(case=case, contract_example=True, evidence=evidence))
        ledger.case(row)
        cases.append(row)

    case = "envelope_large_box_not_invariant"
    C = gb.constant
    root = F(9, 4) + F(1, 50)
    bound = gb.implicit_lift(C(F(9, 4)), C(F(9, 4)), C(F(1, 2)),
                             C(0), C(0), C(F(1, 25)), F(1, 2))
    check(case, "exact_root_retained_without_clipping", bound.lo <= root <= bound.hi
          and root > F(9, 4) and bound.hi > F(9, 4))
    try:
        gb.implicit_lift(bound, C(0), C(F(1, 2)), C(0), C(0), C(0), F(1, 2))
    except ValueError as error:
        rejection = str(error)
    else:
        rejection = None
    check(case, "following_child_domain_rejected", rejection is not None and "positive child" in rejection)
    save(case, dict(exact_root=root, bound=sm.bound_record(bound), rejection=rejection))

    case = "envelope_global_physical_text_ranking"
    rows = []
    literal = F.from_float
    for x in (F(-1), F(1)):
        seed = literal(.22) + literal(.05) * x
        positives = [literal(.62) + literal(-.01) * u + literal(.10) * x for u in range(3)]
        negatives = [literal(.12) + literal(.02) * u + literal(.10) * x for u in range(3)]
        for u in range(3):
            suffix = str(x.numerator) + "_" + str(u)
            check(case, "positive_seed_margin_" + suffix, positives[u] - seed >= F(329, 1000))
            check(case, "seed_negative_margin_" + suffix, seed - negatives[u] >= F(9, 1000))
            rows.append(dict(x=x, spent=u, positive=positives[u], seed=seed, negative=negatives[u]))
        for earlier, later in ((0, 1), (0, 2), (1, 2)):
            check(case, "earliest_positive_" + str(x.numerator) + "_" + str(earlier) + "_" + str(later),
                  positives[earlier] - positives[later] == -literal(-.01) * (later - earlier) > 0)
    save(case, dict(endpoint_rows=rows, interpolation="affine in x on [-1,1]; same x coefficient cancels"))

    case = "envelope_independent_six_slot_second_bounds"
    m, H, T = F(8419, 10000), F(51, 100), F(1581, 12500)
    r = (F(9263, 10000), F(9263, 10000), F(410333, 100000), H, H, H)
    w0, w1, w2, w3 = F(663, 12500), F(413761, 250000), F(26643981, 2500000), F(4641, 1000)
    zero = F(0)
    W = ((w0, w0, w1, zero, H, zero), (w0, w0, w1, zero, H, zero),
         (w1, w1, w2, zero, w3, zero), (zero,) * 6,
         (H, H, w3, zero, zero, zero), (zero,) * 6)
    ell = (zero, zero, zero, H, zero, zero)
    a = tuple(value / m for value in r)
    matrix = tuple(tuple((W[i][j] + ell[i] * a[j] + ell[j] * a[i] + T * a[i] * a[j]) / m
                         for j in range(6)) for i in range(6))
    actual = gb.coefficients()
    check(case, "independent_denominator_and_output_second", actual["m"] == m and actual["T"] == T)
    for i in range(6):
        check(case, "independent_first_slot_" + str(i), actual["r"][i] == r[i] and actual["a"][i] == a[i])
        for j in range(6):
            check(case, "independent_ordered_second_" + str(i) + "_" + str(j),
                  actual["W"][i][j] == W[i][j] and actual["C"][i][j] == matrix[i][j])
    check(case, "alpha_mixed_output_terms_are_strict", all(W[3][j] == 0 and matrix[3][j] > 0 for j in range(6))
          and matrix[3][0] > (W[3][0] + T * a[3] * a[0]) / m)
    save(case, dict(r=r, W=W, ell=ell, T=T, C=matrix))

    def point(value):
        return jp.point(value)

    case = "envelope_policy_switch_crossed"
    old, new, step = -F(1, 4), F(1, 4), F(1, 2)
    old_opt, new_opt, lower = max(old, -old), max(new, -new), -step
    transfer = sm.transfer(dict(LB=lower, actual_coordinates_changed=True),
                           point(-old), point(old_opt), point(-new), point(new), point(new_opt))
    check(case, "old_policy_two_new_policy_one", -old > old and new > -new)
    check(case, "fixed_policy_taylor_exact", (-new) - (-old) == lower == -F(1, 2))
    check(case, "optimal_gain_zero_across_switch", new_opt - old_opt == 0 and transfer["delta0"] == transfer["delta1"] == 0)
    check(case, "negative_bound_preserved", transfer["nonpositive_transfer_preserved"]
          and not transfer["certified_selected_improvement"])
    save(case, dict(old_t=old, new_t=new, transfer=transfer))

    case = "envelope_old_and_new_gap_omissions"
    lower = F(1, 2)
    old_gap = sm.transfer(dict(LB=lower, actual_coordinates_changed=True),
                         point(0), point(1), point(F(1, 2)), point(1), point(1))
    new_gap = sm.transfer(dict(LB=lower, actual_coordinates_changed=True),
                         point(0), point(0), point(F(1, 2)), point(-1), point(F(1, 2)))
    check(case, "old_gap_accounted", old_gap["delta0"] == 1 and old_gap["delta1"] == 0
          and old_gap["LB_minus_delta0_minus_delta1"] == -F(1, 2))
    check(case, "omitting_old_gap_is_false_bound", lower > 0
          and old_gap["new_selected_minus_old_optimal_interval"] == (F(0), F(0)))
    check(case, "new_gap_accounted", new_gap["delta0"] == 0 and new_gap["delta1"] == F(3, 2)
          and new_gap["LB_minus_delta0_minus_delta1"] == -1)
    check(case, "omitting_new_gap_is_false_bound", lower > 0
          and new_gap["new_selected_minus_old_optimal_interval"] == (F(-1), F(-1)))
    save(case, dict(old_gap_family="J0(t)=t,J1(t)=1; t:0 to 1/2; new chooses J1",
                    new_gap_family="J0(t)=t,J1(t)=-1; t:0 to 1/2; new chooses J1",
                    old_gap=old_gap, new_gap=new_gap))

    case = "envelope_preference_change_is_not_output_improvement"
    C, variable = jp.Jet.constant, jp.Jet.variable
    additive = variable(F(0), 6)
    old, old_evidence = jp.event(C(0), C(0), C(F(1, 2)), F(1, 2), C(F(1, 5)), C(0), additive, 1)
    new, new_evidence = jp.event(C(0), C(0), C(F(1, 2)), F(1, 2), C(F(1, 5)), C(0),
                                additive + C(F(1, 32)), 1)
    check(case, "analytic_positive_preference_derivative", old.gradient[6].lower() <= F(5, 9) <= old.gradient[6].upper()
          and old.gradient[6].lower() > 0)
    check(case, "utility_increases_without_changed_children", old.value.lower() <= 0 <= old.value.upper()
          and new.value.lower() > old.value.upper())
    check(case, "driver_cannot_rescue_primary_step", sm.MASK[4:] == (0, 0, 0))
    save(case, dict(old_root=old_evidence, new_root=new_evidence, physical_children=(F(0), F(0)),
                    changed_driver_additive=F(1, 32), not_a_primary_case_or_rescue=True))
    sm.require(len(cases) == 6, "six_contract_envelope_examples")
    return cases


