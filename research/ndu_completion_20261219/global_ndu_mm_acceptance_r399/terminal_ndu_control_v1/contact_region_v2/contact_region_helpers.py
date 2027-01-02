"""Internal exact helpers for contact regions; reuse the frozen finite-tree core."""
from contextlib import contextmanager
from fractions import Fraction as F
from finite_terminal_control import Terminal, bellman, induced_law, objective_band


@contextmanager
def arithmetic_scope(arithmetic, root, record, name):
    previous = arithmetic.journal
    record.update({"status": "ENTERED", "checked_before": arithmetic.operations})
    root["active_scope"] = name
    arithmetic.journal = record
    try:
        yield
    except BaseException as error:
        record["status"] = "FAILED"
        record["first_error"] = {"type": type(error).__name__, "message": str(error)}
        if root["first_error"] is None:
            root["first_error"] = record["first_error"]
        elif root["first_error"] != record["first_error"]:
            root["secondary_errors"].append(record["first_error"])
        raise
    else:
        record["status"] = "COMPLETE"
        root["active_scope"] = None
    finally:
        record["checked_after"] = arithmetic.operations
        record["maximum_fraction_bits"] = arithmetic.maximum_bits
        root["arithmetic_operations"] = arithmetic.operations
        root["maximum_fraction_bits"] = arithmetic.maximum_bits
        arithmetic.journal = previous


def moment_bellman(problem, kind, arithmetic, trace):
    if kind not in ("mean_min", "mean_max", "second_max"):
        raise ValueError("declared moment objective required")
    values = [None] * len(problem.nodes)
    choices = {}
    trace.update({"kind": kind, "node_values": values, "choices": choices,
                  "action_values": {}, "current_node": None, "current_action": None})
    for index in range(len(problem.nodes) - 1, -1, -1):
        trace["current_node"] = index
        node = problem.nodes[index]
        if type(node) is Terminal:
            trace["terminal_payoff"] = node.payoff
            values[index] = arithmetic.mul(node.payoff, node.payoff) if kind == "second_max" else node.payoff
            continue
        rows = []
        trace["action_values"][index] = rows
        best_value = best_action = None
        for ai, action in enumerate(node.actions):
            row = {"action_index": ai, "name": action.name, "partial_sums": []}
            rows.append(row)
            trace["current_action"] = row
            value = F(0)
            for ei, (probability, child) in enumerate(action.transitions):
                row["current_transition"] = (ei, probability, child)
                row["weighted_child"] = arithmetic.mul(probability, values[child])
                value = arithmetic.add(value, row["weighted_child"])
                row["partial_sums"].append(value)
            row.update({"returned_value": value, "current_transition": None})
            better = best_value is None or (value < best_value if kind == "mean_min" else value > best_value)
            if better:
                best_value, best_action = value, ai
        values[index], choices[index] = best_value, best_action
    trace.update({"value": values[0], "current_node": None, "current_action": None,
                  "status": "RETURNED"})
    return values[0]


def contact_domain(problem, moments, upper, arithmetic, trace):
    low, high, second = (moments[name]["value"] for name in
                         ("mean_min", "mean_max", "second_max"))
    trace.update({"mean_lower": low, "mean_upper": high, "second_upper": second,
                  "original_support": (problem.lower, problem.upper), "requested_lambda_upper": upper})
    arithmetic.checked(upper)
    if not F(1) <= upper <= F(64):
        raise ValueError("contact lambda domain [1,64]")
    if not problem.lower <= low <= high <= problem.upper:
        raise ValueError("moment mean enclosure")
    trace["lower_square"] = arithmetic.mul(low, low)
    trace["upper_square"] = arithmetic.mul(high, high)
    trace["minimum_mean_square"] = (F(0) if low <= 0 <= high else
                                    min(trace["lower_square"], trace["upper_square"]))
    trace["support_sum"] = arithmetic.add(problem.lower, problem.upper)
    trace["support_midpoint"] = arithmetic.div(trace["support_sum"], F(2))
    trace["maximizing_mean"] = min(high, max(low, trace["support_midpoint"]))
    trace["support_width"] = arithmetic.sub(problem.upper, problem.lower)
    trace["support_width_square"] = arithmetic.mul(trace["support_width"], trace["support_width"])
    trace["support_variance_bound"] = arithmetic.div(trace["support_width_square"], F(4))
    trace["left_distance"] = arithmetic.sub(trace["maximizing_mean"], problem.lower)
    trace["right_distance"] = arithmetic.sub(problem.upper, trace["maximizing_mean"])
    trace["mean_conditioned_variance_bound"] = arithmetic.mul(trace["left_distance"], trace["right_distance"])
    trace["second_moment_variance_bound"] = arithmetic.sub(second, trace["minimum_mean_square"])
    candidates = tuple(trace[name] for name in ("support_variance_bound",
                       "mean_conditioned_variance_bound", "second_moment_variance_bound"))
    trace["variance_bounds"] = candidates
    if min(candidates) < 0:
        raise ValueError("nonnegative attainable moment bounds")
    trace["variance_upper"] = min(candidates)
    trace["variance_over_delta"] = arithmetic.div(trace["variance_upper"], problem.delta)
    trace["root_square_target"] = arithmetic.add(F(1), trace["variance_over_delta"])
    trace["requested_upper_square"] = arithmetic.mul(upper, upper)
    if trace["requested_upper_square"] < trace["root_square_target"]:
        raise ValueError("contact lambda upper does not cover moments")
    trace["box"] = (low, high, F(1), upper)
    return trace["box"]


def evaluate_cell(problem, box, arithmetic, row, inherited_upper=None):
    eta_low, eta_high, lambda_low, lambda_high = box
    row.update({"box": box, "inherited_upper": inherited_upper, "center": {},
                "bellman": {}, "bounds": {}})
    center = row["center"]
    center["eta_sum"] = arithmetic.add(eta_low, eta_high)
    center["eta"] = arithmetic.div(center["eta_sum"], F(2))
    center["lambda_sum"] = arithmetic.add(lambda_low, lambda_high)
    center["lambda"] = arithmetic.div(center["lambda_sum"], F(2))
    center["eta_width"] = arithmetic.sub(eta_high, eta_low)
    center["h"] = arithmetic.div(center["eta_width"], F(2))
    center["lambda_width"] = arithmetic.sub(lambda_high, lambda_low)
    center["k"] = arithmetic.div(center["lambda_width"], F(2))
    returned = bellman(problem, center["eta"], center["lambda"], arithmetic, row["bellman"])
    row["bellman_return"] = returned
    value, choices, _values = returned
    row["M"] = value
    atoms, mean, second, variance = induced_law(problem, choices, arithmetic)
    row["law_return"] = (atoms, mean, second, variance)
    j_band, root_band = objective_band(mean, variance, problem, arithmetic)
    row["objective_return"] = (j_band, root_band)
    bounds = row["bounds"]
    bounds["h_square"] = arithmetic.mul(center["h"], center["h"])
    bounds["k_square"] = arithmetic.mul(center["k"], center["k"])
    bounds["scaled_k_square"] = arithmetic.mul(problem.delta, bounds["k_square"])
    bounds["square_sum"] = arithmetic.add(bounds["h_square"], bounds["scaled_k_square"])
    bounds["twice_lambda"] = arithmetic.mul(F(2), center["lambda"])
    bounds["coefficient"] = arithmetic.div(problem.beta, bounds["twice_lambda"])
    bounds["error"] = arithmetic.mul(bounds["coefficient"], bounds["square_sum"])
    bounds["raw_upper"] = arithmetic.add(value, bounds["error"])
    bounds["upper"] = (bounds["raw_upper"] if inherited_upper is None else
                       min(inherited_upper, bounds["raw_upper"]))
    bounds["policy_lower"] = max(value, j_band[0])
    if value > j_band[1]:
        raise ValueError("fixed-rho lower exceeds selected policy objective")
    row.update({"status": "RETURNED", "upper": bounds["upper"],
                "policy_lower": bounds["policy_lower"]})
    return row


def split_boxes(parent, problem, arithmetic, trace):
    low, high, rlow, rhigh = parent["box"]
    h, k = parent["center"]["h"], parent["center"]["k"]
    trace["h_square"] = arithmetic.mul(h, h)
    trace["k_square"] = arithmetic.mul(k, k)
    trace["scaled_k_square"] = arithmetic.mul(problem.delta, trace["k_square"])
    if h == 0 and k == 0:
        raise ValueError("a singleton contact region cannot be split")
    axis = "eta" if h != 0 and (k == 0 or trace["h_square"] >= trace["scaled_k_square"]) else "lambda"
    trace["axis"] = axis
    if axis == "eta":
        middle = parent["center"]["eta"]
        boxes = ((low, middle, rlow, rhigh), (middle, high, rlow, rhigh))
    else:
        middle = parent["center"]["lambda"]
        boxes = ((low, high, rlow, middle), (low, high, middle, rhigh))
    trace.update({"split_coordinate": middle, "children_boxes": boxes})
    if (axis == "eta" and not low < middle < high) or (axis == "lambda" and not rlow < middle < rhigh):
        raise ValueError("nondegenerate exact bisection")
    return boxes
