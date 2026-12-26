"""Independent 60-digit complete-path oracle; no Bayes/Bellman helper reuse."""
import argparse
from dataclasses import replace
from decimal import Decimal, localcontext
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from math import fsum
from pathlib import Path
import platform
import time

from observable_feedback import ObservationChannel, TerminalProfile, solve

TOLERANCE = 3e-12


def dec(value):
    return Decimal(str(value))


def close(actual, expected, message):
    error = abs(float(actual) - float(expected))
    if error > TOLERANCE:
        raise AssertionError(f"{message}: {actual!r} != {expected!r}; error={error}")
    return error


def rejects(function, exception, message):
    try:
        function()
    except exception:
        return {"case": message, "rejected": True, "exception": exception.__name__}
    raise AssertionError(message + " was accepted")


def all_trees(terminal, channels, horizon, budget):
    """Policies depend only on visible branches; enumerate impossible ones too."""
    @lru_cache(maxsize=None)
    def enumerate_at(depth, remaining):
        trees = [("emit", i) for i in range(len(terminal.decisions))]
        if depth:
            for i, channel in enumerate(channels):
                next_budget = remaining - channel.resource_units
                if next_budget >= terminal.decoder_units:
                    sub = enumerate_at(depth - 1, next_budget)
                    trees.extend(("observe", i, branches)
                                 for branches in product(sub, repeat=len(channel.observations)))
        return tuple(trees)
    return enumerate_at(horizon, budget)


def path_moment(tree, prior, terminal, channels):
    """Evaluate joint target/path law directly; fees enter once at the leaf."""
    eta, decoder_fee = dec(terminal.eta), dec(terminal.decoder_fee)
    def by_target(node, target, fees):
        if node[0] == "emit":
            net = dec(terminal.rewards[node[1]][target]) - decoder_fee - fees
            return (-eta * net).exp()
        channel = channels[node[1]]
        return sum((dec(channel.likelihood[target][j])
                    * by_target(child, target, fees + dec(channel.fee))
                    for j, child in enumerate(node[2])), Decimal(0))
    return sum((dec(mass) * by_target(tree, target, Decimal(0))
                for target, mass in enumerate(prior) if mass), Decimal(0))


def evaluate_plan(plan, prior, terminal, channels, horizon, budget):
    """Independently check selected paths, posterior, fees and hard budget."""
    channel_names = {c.name: c for c in channels}
    decision_names = {name: i for i, name in enumerate(terminal.decisions)}
    leaves, posterior_errors = [], []
    def visit(node, joint, fees, units, depth, observations):
        mass = sum(joint, Decimal(0))
        if mass <= 0:
            raise AssertionError("zero-probability path included")
        for i, value in enumerate(node.belief):
            posterior_errors.append(close(value, joint[i] / mass, "path posterior"))
        if node.action.startswith("emit:"):
            decision = decision_names[node.action[len("emit:"):]]
            if node.children or units + terminal.decoder_units > budget or observations > horizon:
                raise AssertionError("invalid terminal path or resource violation")
            for target, weight in enumerate(joint):
                if weight:
                    net = dec(terminal.rewards[decision][target]) - fees - dec(terminal.decoder_fee)
                    leaves.append((weight, net, units + terminal.decoder_units, observations))
            return
        if not node.action.startswith("observe:") or depth <= 0:
            raise AssertionError("invalid observation action")
        channel = channel_names[node.action[len("observe:"):]]
        next_units = units + channel.resource_units
        if next_units + terminal.decoder_units > budget:
            raise AssertionError("decoder reserve spent")
        branches = {visible: (probability, child) for visible, probability, child in node.children}
        if len(branches) != len(node.children):
            raise AssertionError("duplicate visible branch")
        expected_labels = set()
        for j, visible in enumerate(channel.observations):
            next_joint = tuple(weight * dec(channel.likelihood[target][j])
                               for target, weight in enumerate(joint))
            marginal = sum(next_joint, Decimal(0))
            if marginal:
                expected_labels.add(visible)
                probability, child = branches[visible]
                close(probability, marginal / mass, "branch probability")
                visit(child, next_joint, fees + dec(channel.fee), next_units, depth - 1, observations + 1)
        if set(branches) != expected_labels:
            raise AssertionError("impossible or missing visible branch")
    visit(plan, tuple(map(dec, prior)), Decimal(0), 0, horizon, 0)
    close(sum((x[0] for x in leaves), Decimal(0)), 1, "complete path mass")
    moment = sum((weight * (-dec(terminal.eta) * net).exp()
                  for weight, net, _, _ in leaves), Decimal(0))
    return moment, leaves, max(posterior_errors)


def terminal(**overrides):
    arguments = dict(decisions=("left", "right"), rewards=((1.0, 0.0), (0.0, 1.0)),
                     eta=2.0, decoder_fee=0.03, decoder_units=1)
    arguments.update(overrides)
    return TerminalProfile(**arguments)


def exhaustive_checks():
    models = [
        (terminal(), (
            ObservationChannel("accurate", ("left", "right"), ((0.8, 0.2), (0.2, 0.8)), 0.015, 1),
            ObservationChannel("weak", ("left", "right"), ((0.65, 0.35), (0.35, 0.65)), 0.005, 1))),
        (terminal(eta=0.3, decoder_fee=0.07, rewards=((1.2, -0.2), (-0.4, 1.4))), (
            ObservationChannel("asymmetric", ("a", "b"), ((0.9, 0.1), (0.35, 0.65)), 0.02, 1),
            ObservationChannel("expensive", ("a", "b"), ((0.97, 0.03), (0.12, 0.88)), 0.05, 2))),
        (terminal(eta=1.7, decoder_fee=0.1), (
            ObservationChannel("perfect", ("left", "right"), ((1.0, 0.0), (0.0, 1.0)), 0.04, 1),
            ObservationChannel("coin", ("heads", "tails"), ((0.37, 0.63), (0.37, 0.63)), 0.01, 1)))]
    priors = ((0.5, 0.5), (0.2, 0.8), (0.75, 0.25), (1.0, 0.0), (0.0, 1.0))
    records, errors, posterior_errors = [], [], []
    for model, (profile, channels) in enumerate(models):
        for prior, horizon, budget in product(priors, (0, 1, 2), (1, 2, 3)):
            trees = all_trees(profile, channels, horizon, budget)
            exact = min(path_moment(tree, prior, profile, channels) for tree in trees)
            plan, metadata = solve(prior, profile, channels, horizon=horizon, budget=budget)
            direct, leaves, posterior_error = evaluate_plan(plan, prior, profile, channels, horizon, budget)
            errors.extend((close(plan.log_moment, exact.ln(), "Bellman vs exhaustive optimum"),
                           close(direct.ln(), exact.ln(), "selected policy vs exhaustive optimum")))
            posterior_errors.append(posterior_error)
            if not metadata["full_tree_completed"]:
                raise AssertionError("partial optimum returned")
            if (budget == 1 or horizon == 0) and not plan.action.startswith("emit:"):
                raise AssertionError("decoder reserve or horizon violated")
            records.append({"model": model, "prior": prior, "horizon": horizon, "budget": budget,
                            "policy_count": len(trees), "action": plan.action,
                            "certainty_equivalent": -float(exact.ln()) / profile.eta,
                            "maximum_path_resource_units": max(x[2] for x in leaves)})
    return {"configurations": len(records), "deterministic_policy_evaluations": sum(r["policy_count"] for r in records),
            "decimal_precision": 60, "maximum_log_moment_error": max(errors),
            "maximum_posterior_error": max(posterior_errors), "records": records}


def sensor_checks():
    profile = terminal()
    eta = dec(profile.eta)
    baseline = -(Decimal("0.5") * (-eta).exp() + Decimal("0.5")).ln() / eta
    sensor = -(Decimal("0.8") * (-eta).exp() + Decimal("0.2")).ln() / eta
    threshold = sensor - baseline
    records = []
    for factor in (Decimal("0.25"), Decimal("0.75"), Decimal("1.25"), Decimal("2")):
        fee = float(threshold * factor)
        channel = ObservationChannel("sensor", ("left", "right"), ((0.8, 0.2), (0.2, 0.8)), fee, 1)
        plan, _ = solve((0.5, 0.5), profile, (channel,), horizon=1, budget=2)
        expected = max(baseline, sensor - dec(fee)) - dec(profile.decoder_fee)
        close(-plan.log_moment / profile.eta, expected, "0.8 sensor closed-form CE")
        if plan.action.startswith("observe:") != (factor < 1):
            raise AssertionError("wrong fee-threshold action")
        records.append({"threshold_factor": float(factor), "fee": fee, "action": plan.action,
                        "certainty_equivalent": float(expected)})
    return {"accuracy": 0.8, "eta": profile.eta, "fee_threshold": float(threshold),
            "baseline_gross_ce": float(baseline), "sensor_gross_ce": float(sensor),
            "floating_point_tie_at_threshold_not_claimed": True, "records": records}


def information_checks():
    profile, records = terminal(), []
    for prior, fee in product(((0.5, 0.5), (0.2, 0.8), (1.0, 0.0)), (0.001, 0.05, 0.2)):
        coin = ObservationChannel("independent_coin", ("heads", "tails"), ((0.37, 0.63), (0.37, 0.63)), fee, 1)
        for _, _, posterior in coin.outcomes(prior):
            for got, expected in zip(posterior, prior):
                close(got, expected, "independent coin posterior")
        plan, _ = solve(prior, profile, (coin,), horizon=2, budget=3)
        if not plan.action.startswith("emit:"):
            raise AssertionError("costly independent randomness caused a query")
        records.append({"prior": prior, "fee": fee, "action": plan.action})
    flat = ObservationChannel.from_atoms("flat", (
        (("flat", 0.8), ("flat", 0.2)), (("flat", 0.1), ("flat", 0.9))), fee=0.02, resource_units=1)
    if flat.observations != ("flat",) or flat.likelihood != ((1.0,), (1.0,)):
        raise AssertionError("latent atoms not grouped by actual visible payload")
    flat_plan, _ = solve((0.5, 0.5), profile, (flat,), horizon=2, budget=3)
    if not flat_plan.action.startswith("emit:"):
        raise AssertionError("flat payload revealed hidden atom identity")
    leaked = ObservationChannel.from_atoms("invalid_hidden_identity", (
        (("target0_atom0", 0.8), ("target0_atom1", 0.2)),
        (("target1_atom0", 0.1), ("target1_atom1", 0.9))), fee=0.02, resource_units=1)
    leak_plan, _ = solve((0.5, 0.5), profile, (leaked,), horizon=1, budget=2)
    leaked_ce, flat_ce = -leak_plan.log_moment / profile.eta, -flat_plan.log_moment / profile.eta
    close(leaked_ce, 1 - profile.decoder_fee - leaked.fee, "invalid identity gives perfect prediction")
    if leaked_ce <= flat_ce or not leak_plan.action.startswith("observe:"):
        raise AssertionError("latent-information negative control failed")
    return {"coin_cases": records, "flat_visible_class_count": 1, "flat_action": flat_plan.action,
            "flat_ce": flat_ce, "invalid_identity_action": leak_plan.action,
            "invalid_identity_ce": leaked_ce, "invalid_information_gain": leaked_ce - flat_ce,
            "leaked_channel_is_not_an_admissible_physical_sensor": True}


def martingale_fee_rejection_checks():
    profile = terminal()
    channels = (
        ObservationChannel("sensor", ("a", "b"), ((0.8, 0.2), (0.2, 0.8)), 0.01, 1),
        ObservationChannel("perfect", ("a", "b"), ((1.0, 0.0), (0.0, 1.0)), 0.04, 1),
        ObservationChannel("coin", ("a", "b"), ((0.37, 0.63), (0.37, 0.63)), 0.01, 1))
    errors = []
    for prior, channel in product(((0.5, 0.5), (0.2, 0.8), (1.0, 0.0), (0.0, 1.0)), channels):
        outcomes = channel.outcomes(prior)
        close(fsum(mass for _, mass, _ in outcomes), 1, "outcome mass")
        for target, expected in enumerate(prior):
            errors.append(close(fsum(mass * posterior[target] for _, mass, posterior in outcomes),
                                expected, "posterior martingale"))
    perfect, fees = channels[1], []
    for decoder_fee in (0.0, 0.03, 0.15):
        p = replace(profile, decoder_fee=decoder_fee)
        plan, _ = solve((0.5, 0.5), p, (perfect,), horizon=2, budget=3)
        expected = 1.0 - decoder_fee - perfect.fee
        close(-plan.log_moment / p.eta, expected, "exactly once observation/decoder fees")
        _, leaves, _ = evaluate_plan(plan, (0.5, 0.5), p, (perfect,), 2, 3)
        if any(x[3] != 1 or x[2] != 2 for x in leaves):
            raise AssertionError("perfect information caused redundant paid queries")
        fees.append({"decoder_fee": decoder_fee, "observation_fee": perfect.fee,
                     "certainty_equivalent": expected, "observations_per_path": 1})
    refused = [
        rejects(lambda: perfect.condition((1.0, 0.0), "b"), ValueError, "zero-probability observation"),
        rejects(lambda: perfect.condition((0.5, 0.5), "missing"), ValueError, "undeclared observation"),
        rejects(lambda: solve((0.5, 0.5), profile, channels, horizon=2, budget=0), ValueError, "missing decoder reserve"),
        rejects(lambda: solve((0.5, 0.5), profile, channels, horizon=2, budget=3, max_nodes=1), RuntimeError, "search node budget exhaustion"),
        rejects(lambda: solve((0.5, 0.5), profile, channels, horizon=9, budget=3), ValueError, "horizon outside reference domain"),
        rejects(lambda: solve((0.5, 0.5), profile, channels, horizon=2, budget=True), ValueError, "boolean budget"),
        rejects(lambda: ObservationChannel("bad", ("a", "b"), ((0.8, 0.3), (0.2, 0.8)), 0.0, 1), ValueError, "non-normalized likelihood"),
        rejects(lambda: ObservationChannel("bad", ("a", "b"), ((0.8, 0.2), (0.2, 0.8)), -0.01, 1), ValueError, "negative fee"),
        rejects(lambda: solve((0.5, 0.5), profile, (perfect, perfect), horizon=1, budget=2), ValueError, "duplicate channel"),
        rejects(lambda: replace(profile, eta=0), ValueError, "zero eta outside declared domain")]
    return {"martingale_cases": 12, "martingale_maximum_error": max(errors),
            "exactly_once_fee_cases": fees, "rejections": refused}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("QUALIFICATION.json"))
    args = parser.parse_args()
    started = time.perf_counter()
    with localcontext() as context:
        context.prec = 60
        result = {"schema": "hepta-observable-feedback-independent-qualification-v1", "passed": True,
                  "exhaustive_policy_oracle": exhaustive_checks(), "sensor_closed_form": sensor_checks(),
                  "information_controls": information_checks(), "martingale_fees_rejections": martingale_fee_rejection_checks()}
    result["source_sha256"] = {name: sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                               for name in ("observable_feedback.py", "verify_observable_feedback.py")}
    result["environment"] = {"python": platform.python_version(), "implementation": platform.python_implementation()}
    result["verification_wall_seconds"] = time.perf_counter() - started
    result["scope"] = {"objective": "finite terminal entropic certainty equivalent",
                       "reference": "60-digit Decimal complete joint path expectation",
                       "observation_assumption": "fresh conditionally independent measurements given a static target",
                       "general_recursive_NDU_information_timing_preference": False,
                       "learned_model_or_natural_media": False, "uniform_float_error_proof": False,
                       "speed_or_training_advantage_claim": False}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    summary = result["exhaustive_policy_oracle"]
    print(json.dumps({"passed": True, "configurations": summary["configurations"],
                      "policy_evaluations": summary["deterministic_policy_evaluations"],
                      "max_log_moment_error": summary["maximum_log_moment_error"],
                      "output": str(args.output)}, sort_keys=True))


if __name__ == "__main__":
    main()
