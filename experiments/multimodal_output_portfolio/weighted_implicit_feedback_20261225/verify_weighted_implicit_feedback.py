"""Independent Decimal roots, derivatives and complete-policy qualification.

Newton solves are independent of the implementation's binary64 bisection.
Policy values use the complete joint target/history law, not its Bayes helper.
The unchanged old pair kernel runs with its extracted mathematical helpers;
this is explicitly NOT execution of the full all8 physical dependency closure.
"""
import argparse
import ast
from dataclasses import asdict
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import time
from types import SimpleNamespace
import weighted_implicit_feedback as w

HERE = Path(__file__).resolve().parent
D = Decimal


def dec(value):
    if isinstance(value, Fraction):
        return D(value.numerator)/D(value.denominator)
    if isinstance(value, float):
        return D.from_float(value)
    return D(value)


def tanh_dec(z):
    if abs(z) < D("1e-15"):
        return z-z**3/3+2*z**5/15-17*z**7/315+62*z**9/2835
    e = (2*z).exp()
    return (e-1)/(e+1)


def oracle(children, p_exact, coefficients):
    p, q = dec(p_exact), dec(1-p_exact)
    values = tuple(None if v is None else dec(v) for v in children)
    delta = D(0) if p_exact in (0, 1) else values[1]-values[0]
    z = p.sqrt()*q.sqrt()*delta
    mean = sum((mass*value for mass, value in zip((q, p), values) if value is not None), D(0))
    rho, cubic, amplitude = map(dec, coefficients)
    rhs = mean-amplitude*tanh_dec(z)**2
    linear = 1+rho
    y = rhs/linear
    for _ in range(160):
        following = y-(linear*y+cubic*y**3-rhs)/(linear+3*cubic*y*y)
        if following == y:
            break
        if abs(following-y) <= D("1e-90")*max(abs(y), D("1e-400")):
            y = following
            break
        y = following
    assert abs(linear*y+cubic*y**3-rhs) <= D("1e-85")*max(abs(rhs), D("1e-400"))
    return y


def oracle_coefficients(features):
    raw = [sum((dec(features[i])*dec(w.WEIGHT[i][j]) for i in range(8)), dec(w.BIAS[j]))
           for j in range(3)]
    return tuple(dec(w.BASE[j])+dec(w.SCALE[j])/(1+(-raw[j]).exp()) for j in range(3))


def old_kernel():
    import numpy as np
    source = (HERE/"upstream_innovation_driver.py").read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(source)).encode()+b"\0"+source).hexdigest()
    assert blob == "85a7ef46a0bb1e24f5753a4d8eefbaa7c3ee5f23"
    snippets = json.loads((HERE/"upstream_math_sources.json").read_text())
    q_namespace = {"np": np}
    exec(compile(snippets["qvi"]["code"], "frozen_qvi_math_excerpt", "exec"), q_namespace)
    q = SimpleNamespace(**{name: q_namespace[name] for name in ("sigmoid", "sigmoid_derivative")})
    model_namespace = {"np": np, "q": q}
    exec(compile(snippets["controlled_qvi"]["code"], "frozen_model_math_excerpt", "exec"), model_namespace)
    tree = ast.parse(source)
    tree.body = [node for node in tree.body if not
                 (isinstance(node, ast.ImportFrom) and node.module == "innovation_dependencies")]
    namespace = {"np": np, "q": q,
                 "model": SimpleNamespace(tanh_derivative=model_namespace["tanh_derivative"])}
    exec(compile(tree, "unchanged_upstream_math_without_dependency_loader", "exec"), namespace)
    return namespace, np


def _coeff_tuple(c):
    return c.rho, c.cubic, c.amplitude


def driver_checks():
    feature_rows = [(0.0,)*8, tuple((2*i-7)/7 for i in range(8)), (1., -1.)*4]
    rare = Fraction(1, 10**300)
    probabilities = [Fraction(0), Fraction(1), Fraction(1, 2), Fraction(1, 10),
                     Fraction(9, 10), Fraction(1, 1000), Fraction(999, 1000), rare, 1-rare]
    pairs = [(-.2, .9), (.1, .2), (.8, .2), (.5, .5), (0., 1.), (-.2, -.1)]
    cases, roots, relative_roots, derivative_sums, smallest_credit = 0, 0., 0., 0., 1.
    rare_rows = []
    old, np = old_kernel()
    parity, parity_count = 0., 0
    for features, p, pair in product(feature_rows, probabilities, pairs):
        c = w.coefficients_from_features(features)
        children = (pair[0] if p != 1 else None, pair[1] if p != 0 else None)
        step = w.implicit_bernoulli(children, p, c, w.REFERENCE_BOX)
        if p in (0, 1):
            assert step.probability_derivative is None
            assert w.pullback(step, -2.)["probability_plus"] is None
        with localcontext() as context:
            context.prec = 400 if min(p, 1-p) == rare else 100
            true = oracle(children, p, _coeff_tuple(c))
            error = abs(dec(step.value)-true)
            roots = max(roots, float(error))
            if true:
                relative_roots = max(relative_roots, float(error/abs(true)))
        assert float(error) <= 2e-15
        derivative_sums = max(derivative_sums,
                             abs(math.fsum(step.child_derivatives)-1/step.denominator))
        assert derivative_sums <= 5e-16
        for weight, derivative in zip(step.weights, step.child_derivatives):
            if weight:
                smallest_credit = min(smallest_credit, derivative)
                assert derivative >= weight*step.monotonicity_margin/step.denominator*(1-1e-14)
            else:
                assert derivative == 0
        if p == Fraction(1, 2):
            original = old["implicit_pair"](np.array([pair]), np.array([features]))
            parity = max(parity, abs(float(original.value[0])-step.value),
                         max(abs(float(a)-b) for a, b in zip(original.child_derivatives[0], step.child_derivatives)),
                         max(abs(float(a)-b) for a, b in zip(original.coefficient_derivatives[0], step.coefficient_derivatives)))
            assert parity < 3e-15
            parity_count += 1
        if min(p, 1-p) == rare and features == feature_rows[0] and pair == (0., 1.):
            rare_rows.append({"probability_plus_exact": str(p), "value": step.value,
                              "child_derivatives": step.child_derivatives,
                              "probability_derivative": step.probability_derivative})
        cases += 1
    assert relative_roots < 2e-14
    differences, maximum_difference = 0, 0.
    with localcontext() as context:
        context.prec = 100
        h = D("1e-20")
        for features, p, pair in product(feature_rows, (Fraction(1, 10), Fraction(1, 2), Fraction(9, 10)),
                                         ((.2, .8), (.8, .2))):
            c = w.coefficients_from_features(features)
            ct = tuple(map(dec, _coeff_tuple(c)))
            step = w.implicit_bernoulli(pair, p, c, w.REFERENCE_BOX)
            for i in range(2):
                plus, minus = list(map(dec, pair)), list(map(dec, pair))
                plus[i] += h
                minus[i] -= h
                fd = (oracle(plus, p, ct)-oracle(minus, p, ct))/(2*h)
                maximum_difference = max(maximum_difference, abs(float(fd)-step.child_derivatives[i]))
                differences += 1
            ph = Fraction(h)
            fd = (oracle(pair, p+ph, ct)-oracle(pair, p-ph, ct))/(2*h)
            maximum_difference = max(maximum_difference, abs(float(fd)-step.probability_derivative))
            differences += 1
            for i in range(3):
                plus, minus = list(ct), list(ct)
                plus[i] += h
                minus[i] -= h
                fd = (oracle(pair, p, plus)-oracle(pair, p, minus))/(2*h)
                maximum_difference = max(maximum_difference, abs(float(fd)-step.coefficient_derivatives[i]))
                differences += 1
            for i in range(8):
                plus, minus = list(map(dec, features)), list(map(dec, features))
                plus[i] += h
                minus[i] -= h
                fd = (oracle(pair, p, oracle_coefficients(plus))-
                      oracle(pair, p, oracle_coefficients(minus)))/(2*h)
                maximum_difference = max(maximum_difference, abs(float(fd)-step.feature_derivatives[i]))
                differences += 1
        assert maximum_difference < 2e-14
    rare_fd = []
    with localcontext() as context:
        context.prec = 400
        c = w.coefficients_from_features(feature_rows[0])
        for p in (rare, 1-rare):
            ph = rare/Fraction(10**15)
            step = w.implicit_bernoulli((.2, .8), p, c, w.REFERENCE_BOX)
            fd = (oracle((.2, .8), p+ph, _coeff_tuple(c))-
                  oracle((.2, .8), p-ph, _coeff_tuple(c)))/(2*dec(ph))
            error = abs(float(fd)-step.probability_derivative)
            assert error < 2e-14
            rare_fd.append({"probability_plus_exact": str(p), "absolute_error": error})
    c = w.coefficients_from_features((0.,)*8)
    p, delta = .001, 20.
    z = math.sqrt(p*(1-p))*delta
    gz = -2*c.amplitude*math.tanh(z)/math.cosh(z)**2
    unnormalized_positive_credit = p+gz*math.sqrt(p*(1-p))
    assert abs(gz) < 1 and unnormalized_positive_credit < 0
    same = w.implicit_bernoulli((.7, .7), Fraction(37, 100), c, w.REFERENCE_BOX)
    single = w.implicit_bernoulli((.7, None), Fraction(0), c, w.REFERENCE_BOX)
    assert same.value == single.value and same.z == 0 and same.probability_derivative == 0
    fee = .08
    outside = w.subtract_current_fee(same, fee)
    inside = w.implicit_bernoulli((.7-fee, .7-fee), Fraction(37, 100), c, w.REFERENCE_BOX).value
    assert abs(outside-inside) > 1e-5
    return {"root_cases": cases, "maximum_root_absolute_error": roots,
            "maximum_root_relative_error": relative_roots,
            "maximum_credit_sum_error": derivative_sums, "smallest_positive_credit": smallest_credit,
            "half_probability_original_math_parity_cases": parity_count,
            "maximum_original_math_parity_error": parity,
            "derivative_finite_difference_cases": differences,
            "maximum_derivative_error": maximum_difference,
            "rare_probability_400_digit_difference_checks": rare_fd,
            "rare_probability_rows": rare_rows,
            "outside_domain_negative_credit_counterexample": {"p": p, "child_difference": delta,
                "A": c.amplitude, "g_z": gz, "unnormalized_plus_credit": unnormalized_positive_credit},
            "visible_collision_value": same.value,
            "fee_timing_counterexample": {"fee_outside_driver": outside,
                "incorrectly_moved_fee_inside_driver": inside, "difference": inside-outside}}


def history_masses(config, history):
    result = [1-config.prior_one, config.prior_one]
    for target in (0, 1):
        likelihood_plus = (config.signal.plus_given_zero, config.signal.plus_given_one)[target]
        for bit in history:
            result[target] *= likelihood_plus if bit else 1-likelihood_plus
    return tuple(result)


def oracle_plan(plan, config, history=(), remaining=None):
    remaining = config.budget if remaining is None else remaining
    masses = history_masses(config, history)
    total = sum(masses)
    assert total > 0
    prior = masses[1]/total
    if plan[0] == "stop":
        correct = prior if plan[1] else 1-prior
        moment = dec(1-correct)+dec(correct)*D(-4).exp()
        return -moment.ln()/4-dec(config.stop_fee)
    assert remaining > 1
    children, pplus = [None, None], Fraction(0)
    for bit in (0, 1):
        child_mass = sum(history_masses(config, history+(bit,)))
        if child_mass:
            children[bit] = oracle_plan(plan[1+bit], config, history+(bit,), remaining-1)
            if bit:
                pplus = child_mass/total
    features = ((float(2*prior-1), 0. if not history else float(2*history[-1]-1),
                 len(history)/2, remaining/3, 0., 0., 0., 0.)
                if config.evolve_visible_features else (0.,)*8)
    return oracle(children, pplus, oracle_coefficients(features))-dec(config.query_fee)


def physical_statistics(plan, config):
    atoms = []
    def visit(node, target, mass, work, fee):
        if node[0] == "stop":
            atoms.append((mass, int(node[1] == target), work+1, fee+config.stop_fee))
            return
        probability_plus = (config.signal.plus_given_zero, config.signal.plus_given_one)[target]
        for bit, weight in enumerate((1-probability_plus, probability_plus)):
            if weight:
                visit(node[1+bit], target, mass*weight, work+1, fee+config.query_fee)
    for target, mass in enumerate((1-config.prior_one, config.prior_one)):
        if mass:
            visit(plan, target, mass, 0, 0.)
    assert sum(row[0] for row in atoms) == 1
    moment = sum((dec(mass)*(-4*(dec(correct)-dec(fee))).exp()
                  for mass, correct, work, fee in atoms), D(0))
    return {"correct_probability": float(sum(mass*correct for mass, correct, _, _ in atoms)),
            "mean_work": float(sum(mass*work for mass, _, work, _ in atoms)),
            "mean_total_fee": float(sum(float(mass)*fee for mass, _, _, fee in atoms)),
            "physical_flat_net_ce_eta4": float(-moment.ln()/4), "terminal_atoms": len(atoms)}


def feedback_checks():
    signals = [w.SignalLaw(Fraction(1, 2), Fraction(1, 2)),
               w.SignalLaw(Fraction(1, 5), Fraction(4, 5)),
               w.SignalLaw(Fraction(0), Fraction(1))]
    configurations = [w.FeedbackConfig(prior, signal, budget, qfee, .01, mode)
        for prior, signal, budget, qfee, mode in product(
            (Fraction(1, 10), Fraction(1, 2), Fraction(9, 10)), signals,
            (1, 2, 3), (0., .02, .1), (False, True))]
    configurations += [w.FeedbackConfig(prior, signal, 3, .02, .01, True)
        for prior, signal in product((Fraction(0), Fraction(1, 2), Fraction(1)),
            (w.SignalLaw(Fraction(0), Fraction(0)), w.SignalLaw(Fraction(1), Fraction(1)),
             w.SignalLaw(Fraction(1, 10), Fraction(4, 5))))]
    maximum_value_error, maximum_policy_gap, policies = 0., 0., 0
    examples = []
    with localcontext() as context:
        context.prec = 100
        for config in configurations:
            solved = w.solve_feedback(config)
            candidates = [oracle_plan(plan, config) for plan in w.all_plans(config.budget)]
            optimum = max(candidates)
            chosen = oracle_plan(solved.plan, config)
            value_error = abs(dec(solved.value)-optimum)
            policy_gap = optimum-chosen
            assert value_error < D("3e-14") and policy_gap < D("3e-14")
            maximum_value_error = max(maximum_value_error, float(value_error))
            maximum_policy_gap = max(maximum_policy_gap, float(policy_gap))
            policies += len(candidates)
            if config.signal.plus_given_zero == config.signal.plus_given_one:
                assert solved.plan[0] == "stop"
                assert all(b.posterior_one == config.prior_one for b in w.visible_branches(config.prior_one, config.signal))
            if config.prior_one == Fraction(1, 2) and config.budget in (2, 3) and config.query_fee == .02:
                examples.append({"prior_one": str(config.prior_one),
                    "signal_plus_given_zero": str(config.signal.plus_given_zero),
                    "signal_plus_given_one": str(config.signal.plus_given_one),
                    "budget": config.budget, "evolve_visible_features": config.evolve_visible_features,
                    "root_recursive_value": solved.value, "plan": solved.plan,
                    **physical_statistics(solved.plan, config)})
    return {"configurations": len(configurations), "independent_full_policies": policies,
            "maximum_bellman_value_error": maximum_value_error,
            "maximum_selected_policy_gap": maximum_policy_gap,
            "examples": examples,
            "unknown_target_stop_example": {"prior_one": "1/2", "fixed_output_ce": w.terminal_unknown_target(Fraction(1, 2), 0),
                "incorrect_hidden_target_oracle_value": 1.0},
            "endpoints": {"all_zero_signal": [asdict(b) for b in w.visible_branches(Fraction(1, 2), w.SignalLaw(0, 0))],
                          "all_one_signal": [asdict(b) for b in w.visible_branches(Fraction(1, 2), w.SignalLaw(1, 1))]}}


def rejection_checks():
    c = w.coefficients_from_features((0.,)*8)
    fn = w.implicit_bernoulli
    tests = [
        ("probability_negative", lambda: w.probability(-.1)),
        ("probability_above_one", lambda: w.probability(1.1)),
        ("probability_nan", lambda: w.probability(float("nan"))),
        ("boolean_probability", lambda: w.probability(True)),
        ("positive_probability_underflow", lambda: w.probability(Fraction(1, 10**1000))),
        ("nonfinite_feature", lambda: w.coefficients_from_features((float("inf"),)+(0.,)*7)),
        ("feature_count", lambda: w.coefficients_from_features((0.,)*7)),
        ("original_rho_domain", lambda: w.Coefficients(.2, .04, .2)),
        ("original_kappa_domain", lambda: w.Coefficients(.1, 0., .2)),
        ("original_amplitude_domain", lambda: w.Coefficients(.1, .04, .3)),
        ("false_preference_raw", lambda: w.Coefficients(.1, .04, .2, (0., 0., 0.))),
        ("empty_bound", lambda: w.ContinuationBox(1., 1.)),
        ("nonfinite_bound", lambda: w.ContinuationBox(0., float("inf"))),
        ("monotonicity_boundary", lambda: fn((0., 1.), .5, w.Coefficients(.1, .04, .25), w.ContinuationBox(0., 2.))),
        ("unbalanced_negative_credit_domain", lambda: fn((0., 20.), .001, w.Coefficients(.1, .04, .25), w.ContinuationBox(0., 20.))),
        ("child_outside_bounds", lambda: fn((0., 2.), .5, c, w.REFERENCE_BOX)),
        ("missing_possible_child", lambda: fn((None, .5), .5, c, w.REFERENCE_BOX)),
        ("fabricated_zero_probability_child", lambda: fn((.2, .8), 0, c, w.REFERENCE_BOX)),
        ("fabricated_one_probability_child", lambda: fn((.2, .8), 1, c, w.REFERENCE_BOX)),
        ("random_current_fee", lambda: w.subtract_current_fee(fn((.2, .8), .5, c, w.REFERENCE_BOX), (.1, .2))),
        ("negative_fee", lambda: w.subtract_current_fee(fn((.2, .8), .5, c, w.REFERENCE_BOX), -.1)),
        ("nonfinite_cotangent", lambda: w.pullback(fn((.2, .8), .5, c, w.REFERENCE_BOX), float("inf"))),
        ("oracle_target_as_terminal_output", lambda: w.terminal_unknown_target(.5, "hidden_target")),
        ("boolean_terminal_output", lambda: w.terminal_unknown_target(.5, True)),
        ("missing_stop_reserve", lambda: w.FeedbackConfig(.5, w.SignalLaw(.2, .8), 0)),
        ("unqualified_horizon", lambda: w.FeedbackConfig(.5, w.SignalLaw(.2, .8), 4)),
        ("unqualified_fee_range", lambda: w.FeedbackConfig(.5, w.SignalLaw(.2, .8), 2, .2)),
    ]
    rejected = []
    for name, test in tests:
        try:
            test()
        except (ValueError, FloatingPointError):
            rejected.append(name)
        else:
            raise AssertionError("invalid input was accepted: "+name)
    return rejected


def qualify():
    start = time.perf_counter()
    result = {"status": "passed", "profile": w.PROFILE, "source_sha256": {},
              "upstream_commit": "887c7e8139cacac1f154e58485311b3a47608164",
              "benchmark_rows_read": 0, "real_media_training_performed": False,
              "full_upstream_physical_kernel_executed": False,
              "driver": driver_checks(), "feedback": feedback_checks(),
              "rejected_invalid_inputs": rejection_checks(),
              "arithmetic_scope": "binary64 implementation; independent Decimal 100/400 digits, not directed-rounding certification"}
    for name in ("weighted_implicit_feedback.py", "verify_weighted_implicit_feedback.py",
                 "upstream_innovation_driver.py", "upstream_math_sources.json"):
        result["source_sha256"][name] = hashlib.sha256((HERE/name).read_bytes()).hexdigest()
    result["elapsed_seconds"] = time.perf_counter()-start
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(HERE/"qualification.json"))
    args = parser.parse_args()
    result = qualify()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str)+"\n")
    print(json.dumps({"status": result["status"], "profile": result["profile"],
                      "driver_cases": result["driver"]["root_cases"],
                      "feedback_configurations": result["feedback"]["configurations"],
                      "independent_policies": result["feedback"]["independent_full_policies"],
                      "elapsed_seconds": result["elapsed_seconds"], "output": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
