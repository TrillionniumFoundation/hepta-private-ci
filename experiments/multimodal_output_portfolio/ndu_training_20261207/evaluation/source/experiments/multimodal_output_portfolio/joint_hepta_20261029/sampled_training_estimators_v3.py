"""Finite two-step stochastic-graph checks for the sampled training theory.

This 128-outcome fixture is not a Hepta-kernel implementation, a quadrature
certificate, a trained model, or a physical-cost simulation. Its purpose is to
make score/pathwise composition, omitted chains, and double counting exactly
enumerable independently of Torch/autograd.
"""

from itertools import product
import math


def sigmoid(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    exponential = math.exp(value)
    return exponential / (1 + exponential)


def moment(return_value, gamma=2.):
    return math.expm1(-gamma * return_value) / gamma if gamma else -return_value


def two_step_population(theta, *, gamma=2., full_return="proxy"):
    """Shared theta controls both actors, both events, continuous states and text.

    epsilon1/2 are independent equal-mass +/-1 innovations with no parameter
    score. Continuous states are deterministic functions of those innovations
    conditional on realized event bits. Full returns depend on terminal text
    and realized discrete histories, not directly on the continuous states.
    """
    if (not math.isfinite(theta) or not math.isfinite(gamma) or gamma < 0
            or full_return not in {"proxy", "late_failure", "zero"}):
        raise ValueError("Finite theta, nonnegative gamma and a registered finite return required")
    rows = []
    for a0, h1, e1, a1, h2, e2, text in product((0, 1), repeat=7):
        epsilon1, epsilon2 = 2 * e1 - 1, 2 * e2 - 1
        pa0 = sigmoid(.7 * theta - .1)
        ph1 = sigmoid(1.1 * theta + .3 * a0 - .2)
        v1 = -.2 * theta if h1 else .8 * theta + .25 * a0 + .3 * epsilon1
        j1 = -.2 if h1 else .8
        pa1 = sigmoid(-.4 * theta + .6 * v1 + .1)
        ph2 = sigmoid(.5 * theta + .7 * v1 - .2 * a1)
        v2 = .1 * theta if h2 else .65 * v1 + .45 * theta + .2 * a1 + .25 * epsilon2
        j2 = .1 if h2 else .65 * j1 + .45
        pe = sigmoid(.9 * theta + 1.2 * v2 - .1 * a0 + .15 * a1)
        je = .9 + 1.2 * j2
        probabilities = (pa0, ph1, pa1, ph2, pe)
        discrete = (a0, h1, a1, h2, text)
        probability = .25 * math.prod(p if event else 1 - p for event, p in zip(discrete, probabilities))
        scores = {"actor0": (a0 - pa0) * .7, "kernel1": (h1 - ph1) * 1.1,
                  "actor1": (a1 - pa1) * (-.4 + .6 * j1),
                  "kernel2": (h2 - ph2) * (.5 + .7 * j1),
                  "emission": (text - pe) * je}
        service = .02 + .03 * a0 + .04 * a1
        proxy_return = text - service
        late_failed = full_return == "late_failure" and a0 == 1 and text == 0
        if full_return == "zero":
            actual_return = 0.
        elif full_return == "late_failure":
            actual_return = (-1. - service - .04 if late_failed else
                             proxy_return - .07 * text * (1 + a1) - .05 * (1 - h2))
        else:
            actual_return = proxy_return
        low, high = moment(-service, gamma), moment(1 - service, gamma)
        conditional_proxy = (1 - pe) * low + pe * high
        conditional_proxy_derivative = pe * (1 - pe) * je * (high - low)
        anchor = (v2 - .4) ** 2 + .15 * theta ** 2 + .05 * v1 ** 2
        anchor_derivative = 2 * (v2 - .4) * j2 + .3 * theta + .1 * v1 * j1
        baselines = {"actor0": .2, "kernel1": .1 + .03 * a0,
            "actor1": .2 + .1 * v1, "kernel2": .1 + .05 * v1 + .03 * a1,
            "emission": .03 + .1 * v2}
        rows.append({"probability": probability, "history": list(discrete),
            "innovations": [epsilon1, epsilon2], "states": [v1, v2], "tangents": [j1, j2],
            "scores": scores, "baselines": baselines,
            "kernel2_direct_only_score": (h2 - ph2) * .5,
            "actual_return": actual_return, "late_failed": late_failed,
            "full_moment": moment(actual_return, gamma), "proxy_moment": moment(proxy_return, gamma),
            "conditional_proxy_moment": conditional_proxy,
            "conditional_proxy_derivative": conditional_proxy_derivative,
            "emission_probability": pe, "emission_logit_tangent": je,
            "anchor": anchor, "anchor_direct_derivative": anchor_derivative})
    return rows


def mean(rows, function):
    return math.fsum(row["probability"] * function(row) for row in rows)


def exact_objective(theta, *, gamma=2., full_return="proxy", anchor=False):
    rows = two_step_population(theta, gamma=gamma, full_return=full_return)
    return mean(rows, lambda row: row["anchor"] if anchor else row["full_moment"])


def estimator_values(row, *, proxy_weight=1.):
    """Numerical values of each scalar autograd-surrogate derivative."""
    score = row["scores"]
    actor = score["actor0"] + score["actor1"]
    kernel = score["kernel1"] + score["kernel2"]
    prefix, emission = actor + kernel, score["emission"]
    full, proxy, conditional = (row[key] for key in ("full_moment", "proxy_moment", "conditional_proxy_moment"))
    conditional_derivative = row["conditional_proxy_derivative"]
    baseline = math.fsum(row["baselines"][key] * value for key, value in score.items())
    full_score = full * (prefix + emission)
    hybrid = ((full - proxy_weight * proxy + proxy_weight * conditional) * prefix
              + (full - proxy_weight * proxy) * emission + proxy_weight * conditional_derivative)
    return {"score": full_score, "predictable_baseline_score": full_score - baseline,
            "hybrid": hybrid, "hybrid_predictable_baseline": hybrid - baseline,
            "proxy_conditional": conditional * prefix + conditional_derivative,
            "wrong_omit_kernel_scores": full * (actor + emission),
            "wrong_detach_first_state_in_future_H_score": full_score
                + full * (row["kernel2_direct_only_score"] - score["kernel2"]),
            "wrong_add_proxy_path_without_removing_proxy_score": full_score + conditional_derivative,
            "anchor": row["anchor_direct_derivative"] + row["anchor"] * prefix,
            "wrong_action_only_anchor": row["anchor_direct_derivative"] + row["anchor"] * actor,
            "noisy_anchor_with_irrelevant_emission_score": row["anchor_direct_derivative"]
                + row["anchor"] * (prefix + emission),
            "baseline_score_correction": baseline}


def summarize(theta=.3, *, gamma=2., full_return="proxy", proxy_weight=1., difference_step=1e-5):
    rows = two_step_population(theta, gamma=gamma, full_return=full_return)
    names = tuple(estimator_values(rows[0]))
    values = [estimator_values(row, proxy_weight=proxy_weight) for row in rows]
    statistics = {}
    for name in names:
        expectation = math.fsum(row["probability"] * value[name] for row, value in zip(rows, values))
        variance = math.fsum(row["probability"] * (value[name] - expectation) ** 2
                             for row, value in zip(rows, values))
        statistics[name] = {"mean": expectation, "variance": variance}
    difference = (exact_objective(theta + difference_step, gamma=gamma, full_return=full_return)
                  - exact_objective(theta - difference_step, gamma=gamma, full_return=full_return)) / (2 * difference_step)
    anchor_difference = (exact_objective(theta + difference_step, anchor=True)
                         - exact_objective(theta - difference_step, anchor=True)) / (2 * difference_step)
    return {"theta": theta, "gamma": gamma, "full_return": full_return, "proxy_weight": proxy_weight,
            "outcomes": len(rows), "total_mass": math.fsum(row["probability"] for row in rows),
            "failure_mass": mean(rows, lambda row: float(row["late_failed"])),
            "objective": exact_objective(theta, gamma=gamma, full_return=full_return),
            "objective_central_difference": difference, "anchor_central_difference": anchor_difference,
            "estimators": statistics,
            "scope": "exact finite-outcome sums with ordinary float arithmetic; no Hepta or hardware simulation"}


def presampled_uniform_baseline(theta):
    """H=1{U<p}, U~Uniform(0,1); sampling U early does not license baseline U.

    The integral is analytic, not Monte Carlo. S_H=H-p for logit parameter theta.
    E[U*S_H]=-p(1-p)/2 even if the same U was allocated before earlier kernels.
    """
    if not math.isfinite(theta):
        raise ValueError("Finite logit required")
    probability = sigmoid(theta)
    return {"probability": probability, "mean_score": 0.,
            "mean_uniform_times_score": -.5 * probability * (1 - probability),
            "bias_from_subtracting_uniform_baseline": .5 * probability * (1 - probability)}


def quantized_media_text_rb(theta=.3, *, gamma=2., text_dependent_failure=False,
                            difference_step=1e-5):
    """Two exact text heads and a Gaussian latent with a discontinuous codec.

    Media reward is .4*I(Normal(mu,.7**2)>0). Gaussian score expectations
    within its two quantization bins are analytic truncated-normal moments.
    Only gradient MEANS are reported: these integrated-bin scores are not the
    actual per-draw Gaussian scores and cannot certify their variance.
    """
    def evaluate(parameter):
        rows = []
        # Remove the fixture's original terminal text node analytically; the
        # retained prefixes below are its 64 distinct six-bit histories.
        for prefix in two_step_population(parameter, gamma=gamma):
            a0, h1, a1, h2, old_text = prefix["history"]
            if old_text:
                continue
            p1 = prefix["emission_probability"]
            if not 0 < p1 < 1:
                raise ArithmeticError("Finite reference categorical probability saturated")
            prefix_mass = prefix["probability"] / (1 - p1)
            v1, v2 = prefix["states"]; j1, j2 = prefix["tangents"]
            p2 = sigmoid(-.35 * parameter + .4 * v1 + .8 * v2 - .2 * a1)
            t1 = prefix["emission_logit_tangent"]; t2 = -.35 + .4 * j1 + .8 * j2
            mu, mu_tangent, sigma = .3 * parameter + .5 * v2 - .1 * a0, .3 + .5 * j2, .7
            normalized = mu / sigma
            media_probability = .5 * math.erfc(-normalized / math.sqrt(2))
            media_probability_tangent = math.exp(-.5 * normalized ** 2) / math.sqrt(2 * math.pi) * mu_tangent / sigma
            if not 0 < media_probability < 1:
                raise ArithmeticError("Finite reference Gaussian-bin probability saturated")
            prefix_score = math.fsum(value for name, value in prefix["scores"].items() if name != "emission")
            service = .02 + .03 * a0 + .04 * a1
            delta = math.expm1(-gamma * .175) if gamma else 0.
            for media_bit, c1, c2 in product((0, 1), repeat=3):
                mass = prefix_mass * (media_probability if media_bit else 1 - media_probability)
                mass *= (p1 if c1 else 1 - p1) * (p2 if c2 else 1 - p2)
                # E[normal LR | quantization bin], exactly in real arithmetic.
                media_score = (media_probability_tangent / media_probability if media_bit else
                               -media_probability_tangent / (1 - media_probability))
                text_score = (c1 - p1) * t1 + (c2 - p2) * t2
                media_utility = .4 * media_bit
                failed = text_dependent_failure and a0 == 1 and c1 == 0
                actual_return = -1. - service if failed else media_utility + .175 * (c1 + c2) - service
                h = moment(actual_return, gamma)
                if gamma:
                    first, second = 1 + delta * p1, 1 + delta * p2
                    exponential = math.exp(gamma * (service - media_utility))
                    rb = (exponential * first * second - 1) / gamma
                    direct = exponential * delta / gamma * (
                        second * p1 * (1 - p1) * t1 + first * p2 * (1 - p2) * t2)
                else:
                    rb = service - media_utility - .175 * (p1 + p2)
                    direct = -.175 * (p1 * (1 - p1) * t1 + p2 * (1 - p2) * t2)
                rows.append({"mass": mass, "moment": h, "failure": failed,
                    "full_score": h * (prefix_score + media_score + text_score),
                    "text_rb": rb * (prefix_score + media_score) + direct,
                    "wrong_detach_text_probabilities": rb * (prefix_score + media_score),
                    "wrong_keep_text_score_after_rb": rb * (prefix_score + media_score) + direct + h * text_score,
                    "wrong_codec_pathwise_drop_media_score": rb * prefix_score + direct})
        return rows

    rows = evaluate(theta)
    objective = lambda population: math.fsum(row["mass"] * row["moment"] for row in population)
    difference = (objective(evaluate(theta + difference_step)) - objective(evaluate(theta - difference_step))) / (2 * difference_step)
    names = ("full_score", "text_rb", "wrong_detach_text_probabilities", "wrong_keep_text_score_after_rb",
             "wrong_codec_pathwise_drop_media_score")
    return {"theta": theta, "gamma": gamma, "quantized_bin_text_combinations": len(rows),
            "total_mass": math.fsum(row["mass"] for row in rows),
            "failure_mass": math.fsum(row["mass"] * row["failure"] for row in rows),
            "objective": objective(rows), "objective_central_difference": difference,
            "mean_gradients": {name: math.fsum(row["mass"] * row[name] for row in rows) for name in names},
            "gaussian_bin_score_expectations_integrated_analytically": True,
            "variance_claimed": False,
            "text_rb_failure_law_supported": not text_dependent_failure}
