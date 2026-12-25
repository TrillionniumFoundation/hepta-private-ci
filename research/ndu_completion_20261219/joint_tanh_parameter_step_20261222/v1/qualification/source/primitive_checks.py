"""Eight preregistered analytic/domain checks; no Float finite differences."""
from fractions import Fraction as F

import joint_global_bounds as gb
import joint_history_graph as hg
import joint_interval_primitives as jp
import step_math as sm


def run(ledger):
    cases = []

    def check(case, name, ok, evidence=None):
        ledger.check(case, name, ok, evidence)

    def save(case, evidence):
        row = sm.json_ready(dict(case=case, analytic_or_domain_check=True, evidence=evidence))
        ledger.case(row)
        cases.append(row)

    case = "primitive_sqrt_exact_dyadics"
    for value, answer, label in ((F(0), F(0), "zero"), (F(1, 4), F(1, 2), "quarter")):
        result = jp.sqrt_interval(jp.point(value))
        check(case, label, result.lower() == answer == result.upper(), sm.interval_record(result))
    save(case, dict(expected_checks=2))

    case = "primitive_zero_root_seven_chain_coordinates"
    variables = [jp.Jet.variable(F(0), i) for i in range(7)]
    probability = jp.Jet.constant(F(1, 2)) + variables[2]
    additive = variables[5] + jp.Jet.constant(2) * variables[6]
    result, evidence = jp.event(variables[0], variables[1], probability, F(1, 2),
                                variables[3], variables[4], additive, 1)
    check(case, "zero_unique_root", result.value.lower() == 0 == result.value.upper())
    expected = (F(1, 2), F(1, 2), F(0), F(0), F(0), F(1, 2), F(1))
    for i, answer in enumerate(expected):
        enclosure = result.gradient[i]
        check(case, "analytic_gradient_" + str(i), enclosure.lower() <= answer <= enclosure.upper(),
              dict(answer=sm.exact_record(answer), enclosure=sm.interval_record(enclosure)))
    check(case, "positive_uniform_denominator", jp.MIN_DENOMINATOR == F(8419, 10000)
          and evidence["denominator"] == jp.point(1).record())
    save(case, dict(value=sm.interval_record(result.value),
                    gradients=[sm.interval_record(v) for v in result.gradient], root=evidence))

    case = "global_coefficients_and_monotone_children"
    coef = gb.coefficients()
    check(case, "uniform_m", coef["m"] == 1 - F(51, 100) * F(31, 100))
    check(case, "six_nonnegative_first_bounds", len(coef["a"]) == 6 and all(v >= 0 for v in coef["a"]))
    check(case, "ordered_symmetric_second_bounds", len(coef["C"]) == 6 and
          all(len(row) == 6 for row in coef["C"]) and
          all(coef["C"][i][j] == coef["C"][j][i] >= 0 for i in range(6) for j in range(6)))
    # sqrt(h*p*(1-p)) <= sqrt(.51/4) < .36; thus positive physical edges remain monotone.
    margin = F(7, 50) - F(13, 100) * F(9, 25)
    check(case, "strict_common_domain_edge_margin", F(51, 100) / 4 < F(9, 25)**2
          and margin == F(233, 2500) > 0)
    save(case, dict(coefficients=coef, edge_margin_strict_lower=margin))

    case = "shared_alias_second_derivative"
    variable = gb.variable(F(1, 2), F(1, 64))
    product, square = variable * variable, variable.square()
    check(case, "same_positive_range", (product.lo, product.hi) == (square.lo, square.hi)
          == (F(31, 64)**2, F(33, 64)**2))
    check(case, "shared_first_bound", product.B == square.B == F(33, 32))
    check(case, "shared_second_bound", product.L == square.L == 2)
    save(case, dict(product=sm.bound_record(product), square=sm.bound_record(square)))

    def reject(case, function, expected):
        try:
            function()
        except ValueError as error:
            message = str(error)
        else:
            message = None
        check(case, "declared_domain_rejected", message is not None and expected in message,
              dict(actual_error=message, expected_fragment=expected))
        save(case, dict(rejection=message))

    C = jp.Jet.constant
    reject("reject_zero_event_probability",
           lambda: jp.event(C(0), C(0), C(0), F(1, 2), C(0), C(0), C(0), 1),
           "declared_domain:probability")
    reject("reject_short_event_duration",
           lambda: jp.event(C(0), C(0), C(F(1, 2)), F(1, 4), C(0), C(0), C(0), 1),
           "declared_domain:duration")
    reject("reject_child_outside_common_box",
           lambda: gb.implicit_lift(gb.constant(-2), gb.constant(0), gb.constant(F(1, 2)),
                                    gb.constant(0), gb.constant(0), gb.constant(0), F(1, 2)),
           "positive child")
    reject("reject_zero_domain_radius", lambda: hg.DomainAlgebra(F(0)), "positive_domain_radius")
    sm.require(len(cases) == 8, "eight_declared_primitive_cases")
    return cases

