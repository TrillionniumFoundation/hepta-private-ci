"""Scalar replay of the frozen recursion and full physical path mixture."""
import math
from sp_contract import (ALL_PATHS, INTERNAL, ETA, PRICE, INIT, EMIT, MASS_TOLERANCE,
                         RETURN_RESERVE, MAX_EVENT_BYTES)
from sp_tables import policy_for

def ce(log_weights, values):
    if len(log_weights) != len(values) or not values:
        raise ValueError("A complete finite weighted law is required")
    scores = []
    for log_weight, value in zip(log_weights, values):
        if not math.isfinite(value) or (not math.isfinite(log_weight) and log_weight != -math.inf):
            raise ValueError("Nonfinite utility or invalid probability")
        if log_weight != -math.inf:
            scores.append(log_weight - ETA * value)
    if not scores:
        raise ValueError("Empty possible support")
    maximum = max(scores)
    log_moment = maximum + math.log(math.fsum(math.exp(x - maximum) for x in scores))
    return -log_moment / ETA

def aggregate(results):
    if len(results) != 2:
        raise ValueError("The fixed equal-prior two-context cohort is required")
    logs = (-math.log(2),) * 2
    return {"ndu": ce(logs, tuple(x["ndu"] for x in results)),
            "ce": ce(logs, tuple(x["ce"] for x in results)),
            "mean_work": math.fsum(x["mean_work"] for x in results) / 2}

def evaluate(context, coefficients, mode, table, kernel, journal, label, ordinal):
    if mode not in ("current", "deterministic19", "floor243"):
        raise ValueError("Unknown fixed policy class")
    journal.check(10 * (RETURN_RESERVE + (1 << 14)) + 2 * MAX_EVENT_BYTES)
    nodes = context["nodes"]
    internal = {x["history"]: x for x in context["internal"]}
    policies = ({path: (nodes[path]["policy"], nodes[path]["logs"]) for path in INTERNAL}
                if mode == "current" else dict(zip(INTERNAL, policy_for(table, mode == "floor243"))))
    identity = {"snapshot": label, "context": context["context"], "mode": mode,
                "ordinal": ordinal, "table": table}
    journal.event("before_context_policy", identity)
    values, actions, steps = {}, {}, []
    for path in reversed(ALL_PATHS):
        gross = nodes[path]["gross"]
        action_values = [gross - EMIT * PRICE, 0., 0.]
        if len(path) < 2:
            for action in (1, 2):
                minus, plus = path + ((action, -1),), path + ((action, 1),)
                children = (values[minus], values[plus])
                signal, coefficient = internal[path]["signals"][action], coefficients[path]
                arguments = dict(identity, history=path, action=action, children=children,
                    probability_plus=signal["p"], coefficients=coefficient,
                    continuation_box=(-.35, 1.), current_fee=signal["fee"])
                step = journal.call("implicit_bernoulli", arguments,
                    lambda children=children, signal=signal, coefficient=coefficient:
                    kernel.implicit_bernoulli(children, signal["p"], coefficient,
                                              kernel.ContinuationBox(-.35, 1.)))
                action_values[action] = kernel.subtract_current_fee(step, signal["fee"])
                steps.append({"history": path, "action": action, "value": step.value,
                              "residual": step.residual, "margin": step.monotonicity_margin})
            probabilities, logs = policies[path]
        else:
            probabilities, logs = (1., 0., 0.), (0., -math.inf, -math.inf)
        values[path] = ce(logs, action_values)
        actions[path] = tuple(action_values)
    log_reach = {(): 0.}
    terminal_paths = []
    for path in ALL_PATHS:
        probabilities, logs = policies[path] if len(path) < 2 else (
            (1., 0., 0.), (0., -math.inf, -math.inf))
        log_mass = log_reach[path] + logs[0]
        mass = math.exp(log_mass) if log_mass != -math.inf else 0.
        work = 4 + 18 * len(path)
        terminal_paths.append({"history": path, "log_mass": log_mass, "mass": mass,
            "gross": nodes[path]["gross"], "net": nodes[path]["gross"] - PRICE * work,
            "work": work})
        if len(path) < 2:
            for action in (1, 2):
                p = internal[path]["signals"][action]["p"]
                for sign, weight in ((-1, 1 - p), (1, p)):
                    log_reach[path + ((action, sign),)] = log_reach[path] + logs[action] + math.log(weight)
    result = dict(identity, ndu=values[()] - INIT * PRICE,
        ce=ce(tuple(x["log_mass"] for x in terminal_paths), tuple(x["net"] for x in terminal_paths)),
        mean_work=math.fsum(x["mass"] * x["work"] for x in terminal_paths),
        mass=math.fsum(x["mass"] for x in terminal_paths),
        possible_max_work=max(x["work"] for x in terminal_paths if x["mass"] > 0),
        nodes=[{"history": path, "value": values[path], "actions": actions[path],
                "policy": policies[path][0] if len(path) < 2 else (1., 0., 0.),
                "logs": policies[path][1] if len(path) < 2 else (0., -math.inf, -math.inf)}
               for path in ALL_PATHS], terminal_paths=terminal_paths, steps=steps)
    # Preserve the complete arithmetic return before its validation.
    journal.event("returned_context_policy", result)
    if (not math.isfinite(result["ndu"]) or not math.isfinite(result["ce"])
            or abs(result["mass"] - 1) > MASS_TOLERANCE
            or result["possible_max_work"] > 40 or len(steps) != 10
            or any(not -.0200 - 1e-12 <= x["value"] <= 1 + 1e-12 for x in result["nodes"])):
        raise FloatingPointError("Fixed profile value, support, or fee validation failed")
    return result

def fresh_coefficients(snapshot, kernel, journal):
    result = []
    for context in snapshot["contexts"]:
        rows = {}
        for node in context["internal"]:
            features = node["features"]
            coefficient = journal.call("coefficient_map", {
                "snapshot": snapshot["label"], "parameter_id": snapshot["parameter_id"],
                "context": context["context"], "history": node["history"],
                "features": features, "historical_coefficient_recovery": False},
                lambda features=features: kernel.coefficients_from_features(features))
            rows[node["history"]] = coefficient
        result.append(rows)
    return result
