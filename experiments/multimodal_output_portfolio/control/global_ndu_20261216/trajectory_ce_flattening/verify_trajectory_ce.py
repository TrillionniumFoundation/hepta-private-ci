"""Finite-tree oracles for one declared additive conditional-entropic profile.

Fraction supplies probabilities, partitions and polynomial identities; Decimal
independently evaluates nested/flat values and finite differences. No RNG, reset
law, model, training or scientific trial is executed.
"""
import argparse
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time


PROFILES = (("no_discount", (F(1), F(1))),
            ("half_half", (F(1, 2), F(1, 2))),
            ("half_one", (F(1, 2), F(1))))
POLICIES = tuple(itertools.product((0, 1), repeat=3))
THETAS = (F(1, 5), F(1, 2), F(4, 5))
PRECISIONS = (80, 120)


def dec(x):
    return D(x.numerator)/D(x.denominator) if isinstance(x, F) else D(x)


def encoded(x):
    if isinstance(x, F):
        return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
    if isinstance(x, D):
        return str(x)
    if isinstance(x, dict):
        return {str(k): encoded(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [encoded(v) for v in x]
    return x


def two_power(exponent):
    exponent = F(exponent)
    assert exponent.denominator == 1
    return F(2)**exponent.numerator


def bernoulli(bit, probability):
    return probability if bit else 1-probability


def paths(policy, beta):
    a0, a_left, a_right = policy
    rows = []
    for x, y in itertools.product((0, 1), repeat=2):
        a1 = a_right if x else a_left
        p = bernoulli(x, F(1+2*a0, 4))*bernoulli(y, F(1+x+a1, 4))
        stage = (F(x-a0), F(2*y-a1-x))
        terminal = F(x*y)
        total = 4*(stage[0]+beta[0]*stage[1]+beta[0]*beta[1]*terminal)
        rows.append({"x": x, "y": y, "probability": p, "stage_coefficients": stage,
                     "terminal_coefficient": terminal, "total_log2_coefficient": total,
                     "root_exponential": two_power(-total)})
    assert sum(r["probability"] for r in rows) == 1
    return rows


def ce(values, probabilities, eta):
    if eta == 0:
        return sum(dec(p)*v for p, v in zip(probabilities, values))
    return -sum(dec(p)*(-eta*v).exp() for p, v in zip(probabilities, values)).ln()/eta


def nested(policy, beta, eta):
    ln2, child = D(2).ln(), []
    for x in (0, 1):
        a1 = policy[1+x]
        values = [4*ln2*(2*y-a1-x)+dec(beta[1])*4*ln2*x*y for y in (0, 1)]
        p = F(1+x+a1, 4)
        child.append(ce(values, (1-p, p), eta*dec(beta[0])))
    p = F(1+2*policy[0], 4)
    values = [4*ln2*(x-policy[0])+dec(beta[0])*child[x] for x in (0, 1)]
    return ce(values, (1-p, p), eta)


def fixed_policy_values(tolerance):
    rows, errors = [], []
    for name, beta in PROFILES:
        for policy in POLICIES:
            atoms = paths(policy, beta)
            partition = sum(r["probability"]*r["root_exponential"] for r in atoms)
            exact_ce = -dec(partition).ln()
            direct = ce([dec(r["total_log2_coefficient"])*D(2).ln() for r in atoms],
                        [r["probability"] for r in atoms], D(1))
            recursive = nested(policy, beta, D(1))
            mean_coefficient = sum(r["probability"]*r["total_log2_coefficient"] for r in atoms)
            neutral = nested(policy, beta, D(0))
            error = max(abs(direct-exact_ce), abs(recursive-exact_ce),
                        abs(neutral-dec(mean_coefficient)*D(2).ln()))
            assert error < tolerance
            errors.append(error)
            rows.append({"profile": name, "beta": beta, "risk_schedule": (F(1), beta[0], beta[0]*beta[1]),
                         "policy": policy, "atoms": atoms, "exact_partition": partition,
                         "flat_ce": exact_ce, "recursive_ce": recursive,
                         "risk_neutral_mean": neutral, "maximum_decimal_error": error})
    terminal = dec(F(3, 7))
    assert abs(ce([terminal], [F(1)], D(1))-terminal) < tolerance
    assert ce([terminal], [F(1)], D(0)) == terminal
    # A two-atom correlated stage/continuation pair cannot be decorrelated.
    coupled_atoms = ((F(1, 2), F(1), F(1)), (F(1, 2), F(2), F(3)))
    joint = sum(p*a*b for p, a, b in coupled_atoms)
    product_of_means = sum(p*a for p, a, _ in coupled_atoms)*sum(p*b for p, _, b in coupled_atoms)
    assert joint-product_of_means == F(1, 2)
    return {"policy_profiles": rows, "H_zero_value": terminal, "maximum_error": max(errors),
            "correlated_factor_witness": {"probability_A_B_atoms": coupled_atoms,
                "joint_expectation": joint, "product_of_means": product_of_means}}


def polynomial_offset(mu, degree):
    return sum((F((-1)**k, k)*mu**k for k in range(1, degree+1)), F(0))


def optimal_control():
    rows = []
    normalizer = (two_power(12)+two_power(-16))/2
    for name, beta in PROFILES:
        children, actions = [], []
        for x in (0, 1):
            options = []
            for action in (0, 1):
                p = F(1+x+action, 4)
                options.append(sum(bernoulli(y, p)*two_power(-4*beta[0]*(2*y-action-x))
                    *two_power(-4*beta[0]*beta[1]*x*y) for y in (0, 1)))
            selected = min(range(2), key=lambda a: (options[a], a))
            actions.append(selected)
            children.append(options[selected])
        roots = [sum(bernoulli(x, F(1+2*a, 4))*two_power(-4*(x-a))*children[x]
                     for x in (0, 1)) for a in (0, 1)]
        a0 = min(range(2), key=lambda a: (roots[a], a))
        policy = (a0, *actions)
        values = {p: sum(a["probability"]*a["root_exponential"] for a in paths(p, beta)) for p in POLICIES}
        best = min(values.values())
        argmin = [p for p in POLICIES if values[p] == best]
        assert roots[a0] == values[policy] == best
        rankings = []
        for degree in (1, 2, 3, 4):
            mus = {p: z/normalizer-1 for p, z in values.items()}
            assert all(abs(mu) < 1 for mu in mus.values())
            polynomial = {p: polynomial_offset(mu, degree) for p, mu in mus.items()}
            maximum = max(polynomial.values())
            assert [p for p in POLICIES if polynomial[p] == maximum] == argmin
            factor = min(1-(-mu)**degree for mu in mus.values())
            assert factor > 0
            rankings.append({"degree": degree, "argmax": argmin, "minimum_positive_gradient_factor": factor})
        assert [p for p in POLICIES if 1-values[p] == max(1-z for z in values.values())] == argmin
        rows.append({"profile": name, "all_policy_partitions": [{"policy": p, "Z": z} for p, z in values.items()],
                     "partition_Bellman_policy": policy, "optimal_partition": best,
                     "root_polynomial_rankings": rankings, "affine_partition_surrogate_argmax": argmin})
    return {"common_reward_bounds_in_log2_units": (-12, 16), "normalizer": normalizer, "cases": rows}


def schedule_and_terminal(tolerance):
    reward = D(4).ln()
    matched_child = ce([D(0), reward], [F(1, 2)]*2, D(".5"))
    fixed_risk_child = ce([D(0), reward], [F(1, 2)]*2, D(1))
    matched, wrong = matched_child/2, fixed_risk_child/2
    flat = -dec(F(3, 4)).ln()
    gap = dec(F(10, 9)).ln()/2
    assert abs(matched-flat) < tolerance and abs(flat-wrong-gap) < tolerance and gap > 0
    assert F(3, 4)**2 < F(5, 8)
    terminal_root = nested((0, 0, 0), (F(1, 2), F(1, 2)), D(1))
    # A separate zero-stage deterministic tree isolates the terminal scale.
    scaled_terminal = ce([dec(F(1, 2))*ce([reward/2], [F(1)], D(".5"))], [F(1)], D(1))
    assert abs(scaled_terminal-reward/4) < tolerance
    return {"mismatch_beta": F(1, 2), "terminal_reward_atoms": (D(0), reward),
            "matched_risks": (F(1), F(1, 2)), "mismatched_risks": (F(1), F(1)),
            "matched_flat_ce": flat, "wrong_fixed_risk_recursive_ce": wrong,
            "strict_value_difference": gap, "terminal_only_gamma_H": F(1, 4),
            "correct_terminal_only_root_value": scaled_terminal, "nonzero_terminal_tree_value": terminal_root}


def prompt_counterexample():
    average_conditional_a = D(2).ln()/2
    za, zb = F(9, 8), F(1)
    assert average_conditional_a > 0 and 1-za < 1-zb
    weighted_a, weighted_b = (16*F(1, 4)+2)/2, F(17, 2)
    assert weighted_a < weighted_b
    return {"coupled_policy_class": ["A", "B"], "A_deterministic_rewards": (D(4).ln(), -D(2).ln()),
            "B_deterministic_rewards": (D(0), D(0)), "mean_conditional_CE_A": average_conditional_a,
            "mean_J_A": 1-za, "mean_J_B": 1-zb, "joint_root_CE_A": -dec(za).ln(),
            "mean_conditional_CE_choice": "A", "joint_root_or_mean_J_choice": "B",
            "prompt_specific_exp_center_weights": (16, 1),
            "weighted_partition_A": weighted_a, "weighted_partition_B": weighted_b,
            "prompt_specific_center_changes_joint_choice_to": "A"}


def differentiable_atoms(theta, beta):
    atoms = []
    for x, y in itertools.product((0, 1), repeat=2):
        child_p = (theta+x)/2
        first, second = bernoulli(x, theta), bernoulli(y, child_p)
        probability = first*second
        score = (x-theta)/(theta*(1-theta)) + (y-child_p)/(2*child_p*(1-child_p))
        derivative_probability = (2*x-1)*second + first*F(2*y-1, 2)
        assert probability*score == derivative_probability
        terminal_scale = beta*F(3, 4)
        derivative_reward = F(1+x, 10)+beta*F(2*y-1, 7)+terminal_scale/11
        total = F(x)-F(1, 3)+beta*(F(y)-F(x, 2))+terminal_scale*F(x*y, 5)+theta*derivative_reward
        atoms.append((probability, score, derivative_probability, total, derivative_reward))
    assert sum(a[0]*a[1] for a in atoms) == 0
    return atoms


def trajectory_gradient(theta, beta, eta):
    value, gradient, direct_gradient, partition = D(0), D(0), D(0), D(0)
    for p, score, dp, reward, dr in differentiable_atoms(theta, beta):
        centered = dec(reward-F(1, 7))
        h = (-eta*centered).exp() if eta else D(1)
        utility = -(h-1)/eta if eta else centered
        value += dec(p)*utility
        gradient += dec(p)*(h*dec(dr)+utility*dec(score))
        direct_gradient += dec(dp)*utility+dec(p)*h*dec(dr)
        partition += dec(p)*h
    true_ce = dec(F(1, 7))-partition.ln()/eta if eta else value+dec(F(1, 7))
    return value, true_ce, gradient, direct_gradient, partition


def gradients(tolerance):
    rows = []
    for theta, beta, eta_f in itertools.product(THETAS, (F(1), F(1, 2)), (F(0), F(3, 5))):
        eta = dec(eta_f)
        value, ce_value, gradient, direct, z = trajectory_gradient(theta, beta, eta)
        assert abs(gradient-direct) < tolerance
        differences = []
        for step in (F(1, 10**18), F(1, 2*10**18)):
            plus, minus = trajectory_gradient(theta+step, beta, eta), trajectory_gradient(theta-step, beta, eta)
            fd = (plus[0]-minus[0])/(2*dec(step))
            fd_ce = (plus[1]-minus[1])/(2*dec(step))
            error = max(abs(fd-gradient), abs(fd_ce-gradient/z))
            assert error < D("1e-30")
            differences.append({"step": step, "J_finite_difference": fd, "CE_finite_difference": fd_ce, "error": error})
        rows.append({"theta": theta, "beta_0": beta, "beta_1": F(3, 4), "root_eta": eta_f,
                     "fixed_center": F(1, 7), "J": value, "CE": ce_value, "Z_centered": z,
                     "joint_score_and_payoff_gradient": gradient, "direct_utility_expectation_derivative": direct,
                     "gradient_CE": gradient/z, "finite_differences": differences})
    return rows


def subset_polynomial(values, degree):
    m, estimate, weights = len(values), F(0), [F(0)]*len(values)
    for k in range(1, degree+1):
        coefficient = F((-1)**k, k*math.comb(m, k))
        for subset in itertools.combinations(range(m), k):
            estimate += coefficient*math.prod(values[i] for i in subset)
            for i in subset:
                weights[i] += coefficient*math.prod(values[j] for j in subset if j != i)
    return estimate, weights


def root_u_statistics():
    normalizer, radius, rows = F(33, 4), F(31, 33), []
    skeleton = paths((1, 0, 1), (F(1, 2), F(1, 2)))
    for theta, degree in itertools.product(THETAS, (1, 2, 3)):
        atoms = [(bernoulli(a["x"], theta)*bernoulli(a["y"], F(1+2*a["x"], 4)),
                  a["root_exponential"]/normalizer-1,
                  (a["x"]-theta)/(theta*(1-theta))) for a in skeleton]
        assert all(abs(y) <= radius for _, y, _ in atoms)
        mu = sum(p*y for p, y, _ in atoms)
        mu_gradient = sum(p*y*s for p, y, s in atoms)
        value = polynomial_offset(mu, degree)
        gradient = sum((-1)**k*mu**(k-1) for k in range(1, degree+1))*mu_gradient
        empirical_mean, empirical_gradient, plugin_mean = F(0), F(0), F(0)
        for indices in itertools.product(range(4), repeat=3):
            sample = [atoms[i] for i in indices]
            p = math.prod(a[0] for a in sample)
            estimate, weights = subset_polynomial([a[1] for a in sample], degree)
            empirical_mean += p*estimate
            empirical_gradient += p*sum(w*a[1]*a[2] for w, a in zip(weights, sample))
            plugin_mean += p*polynomial_offset(sum(a[1] for a in sample)/3, degree)
        assert empirical_mean == value and empirical_gradient == gradient
        if degree == 2:
            assert plugin_mean > value
        true_ce = -(dec(normalizer)*(1+dec(mu))).ln()
        polynomial_ce = -dec(normalizer).ln()+dec(value)
        bound = radius**(degree+1)/(F(degree+1)*(1-radius))
        assert abs(polynomial_ce-true_ce) <= dec(bound)
        rows.append({"theta": theta, "degree": degree, "M_complete_trajectories": 3,
                     "enumerated_sample_worlds": 64, "mu": mu, "population_polynomial_offset": value,
                     "mean_Ustat_offset": empirical_mean, "population_gradient": gradient,
                     "mean_Ustat_joint_score_gradient": empirical_gradient, "plugin_value_bias": plugin_mean-value,
                     "true_CE": true_ce, "population_polynomial_CE": polynomial_ce, "value_remainder_bound": bound})
    return {"fixed_reward_bounds_in_log2_units": (-4, 1), "normalizer": normalizer, "radius": radius, "cases": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, runs = time.perf_counter(), []
    for precision in PRECISIONS:
        with localcontext() as context:
            context.prec = precision
            tolerance = D(10)**(-(precision-20))
            runs.append({"decimal_precision": precision, "fixed_policy": fixed_policy_values(tolerance),
                         "optimal_control": optimal_control(), "risk_schedule_and_terminal": schedule_and_terminal(tolerance),
                         "prompt_objective_counterexample": prompt_counterexample(), "joint_gradient": gradients(tolerance),
                         "root_distinct_index_moments": root_u_statistics()})
    with localcontext() as context:
        context.prec = 120
        differences = [abs(a["flat_ce"]-b["flat_ce"]) for a, b in zip(
            runs[0]["fixed_policy"]["policy_profiles"], runs[1]["fixed_policy"]["policy_profiles"])]
        differences += [abs(a["joint_score_and_payoff_gradient"]-b["joint_score_and_payoff_gradient"])
                        for a, b in zip(runs[0]["joint_gradient"], runs[1]["joint_gradient"])]
        assert max(differences) < D("1e-60")
    result = {"schema": "hepta-trajectory-entropic-tower-oracle-v1", "complete": True, "groups_passed": 6,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "python_version": platform.python_version(), "precisions": PRECISIONS, "runs": runs,
              "maximum_cross_precision_difference": max(differences),
              "ledger": {"random_draws": 0, "reset_law_calls": 0, "model_calls": 0,
                         "training_updates": 0, "scientific_trials": 0},
              "scope": "finite declared trees and exact enumeration; no learned-policy or modality validation",
              "elapsed_seconds_before_output_write": time.perf_counter()-started}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(encoded(result), indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"complete": True, "groups_passed": 6, "source_sha256": result["source_sha256"],
                      "output_bytes": args.output.stat().st_size, "elapsed_seconds": time.perf_counter()-started}))


if __name__ == "__main__":
    main()
