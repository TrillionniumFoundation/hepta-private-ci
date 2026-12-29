"""Exact arithmetic for supplied finite antichain replacement records.

This module does not authenticate a graph, checkpoint, forward, or law. Its
results are conditional arithmetic statements; no output grants adoption.
"""
from fractions import Fraction

TAU = Fraction(1, 20)
BETA = Fraction(1, 4)
CALL_COST = Fraction(1, 100)
MAX_ATOMS = 512
MAX_NODES = 32
MAX_TOTAL_ATOMS = 4096
MAX_RATIONAL_BITS = 32768


class ContractError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ContractError(message)


def rational(value, label):
    require(type(value) in (int, Fraction), label + ": exact int/Fraction required")
    value = Fraction(value)
    require(value.numerator.bit_length() <= MAX_RATIONAL_BITS
            and value.denominator.bit_length() <= MAX_RATIONAL_BITS,
            label + ": rational extent")
    return value


def read_pmf(raw):
    """Canonical tuple of (reward, calls, positive mass), ordered by first two."""
    require(type(raw) is tuple and 1 <= len(raw) <= MAX_ATOMS, "PMF extent/type")
    result = {}
    previous = None
    for entry in raw:
        require(type(entry) is tuple and len(entry) == 3, "PMF atom")
        reward = rational(entry[0], "reward")
        calls = entry[1]
        mass = rational(entry[2], "mass")
        require(Fraction(-3) <= reward <= Fraction(1), "reward range")
        require(type(calls) is int and 1 <= calls <= 7, "calls range/type")
        require(Fraction(0) < mass <= Fraction(1), "positive mass")
        key = (reward, calls)
        require(previous is None or previous < key, "canonical distinct atom order")
        previous = key
        result[key] = mass
    require(sum(result.values(), Fraction()) == 1, "PMF total mass")
    return result


def pmf_tuple(distribution):
    return tuple((reward, calls, mass)
                 for (reward, calls), mass in sorted(distribution.items())
                 if mass)


def expectation(distribution, function):
    return sum((mass * function(reward, calls)
                for (reward, calls), mass in distribution.items()), Fraction())


def hinge(distribution, eta):
    return expectation(distribution, lambda reward, calls: max(Fraction(), -reward - eta))


def threshold_value(distribution, eta):
    return eta + hinge(distribution, eta) / TAU


def metrics(distribution):
    thresholds = sorted({-reward for reward, calls in distribution})
    risk = min(threshold_value(distribution, eta) for eta in thresholds)
    mean = expectation(distribution, lambda reward, calls: reward)
    calls = expectation(distribution, lambda reward, calls: Fraction(calls))
    return {"mean": mean, "risk": risk, "calls": calls,
            "J": mean - BETA * risk - CALL_COST * calls}


def conditional_plan_report(baseline, nodes, selected, anchor_eta):
    """Check supplied records without model access or source-origin authority.

    nodes: tuple of dictionaries with node_id, reach, parent_action, suffixes.
           suffixes maps action integers 0..5 to canonical PMF tuples.
    selected: exactly one declared action for every node.
    anchor_eta: an exact threshold, not assumed optimal.
    """
    old = read_pmf(baseline)
    require(type(nodes) is tuple and len(nodes) <= MAX_NODES, "node extent/type")
    require(type(selected) is dict, "selected mapping")
    eta = rational(anchor_eta, "anchor eta")
    require(Fraction(-1) <= eta <= Fraction(3), "anchor eta range")
    parsed = []
    identifiers = set()
    atom_count = len(old)
    thresholds = {-reward for reward, calls in old}
    for node in nodes:
        require(type(node) is dict and set(node) ==
                {"node_id", "reach", "parent_action", "suffixes"}, "node fields")
        identifier = node["node_id"]
        require(type(identifier) is str and 1 <= len(identifier) <= 128
                and identifier.isascii() and identifier.isprintable(), "node identifier")
        require(identifier not in identifiers, "duplicate node")
        identifiers.add(identifier)
        reach = rational(node["reach"], "reach")
        require(Fraction() <= reach <= 1, "reach range")
        parent = node["parent_action"]
        raw_menu = node["suffixes"]
        require(type(parent) is int and 0 <= parent <= 5, "parent action")
        require(type(raw_menu) is dict and 1 <= len(raw_menu) <= 6, "action menu")
        menu = {}
        for action, raw in raw_menu.items():
            require(type(action) is int and 0 <= action <= 5, "menu action")
            menu[action] = read_pmf(raw)
            atom_count += len(menu[action])
            require(atom_count <= MAX_TOTAL_ATOMS, "aggregate atom extent")
            thresholds.update(-reward for reward, calls in menu[action])
        require(parent in menu, "parent absent from menu")
        require(identifier in selected, "missing selected node")
        action = selected[identifier]
        require(type(action) is int and action in menu, "selected action absent/type")
        parsed.append((identifier, reach, parent, action, menu))
    require(set(selected) == identifiers, "extra selected node")
    reach_sum = sum((entry[1] for entry in parsed), Fraction())
    require(reach_sum <= 1, "reach sum exceeds antichain necessary bound")

    rest = dict(old)
    for identifier, reach, parent, action, menu in parsed:
        for atom, mass in menu[parent].items():
            rest[atom] = rest.get(atom, Fraction()) - reach * mass
    require(all(mass >= 0 for mass in rest.values()), "negative residual measure")
    rest = {atom: mass for atom, mass in rest.items() if mass}
    require(sum(rest.values(), Fraction()) == 1 - reach_sum, "residual total")

    candidate = dict(rest)
    for identifier, reach, parent, action, menu in parsed:
        for atom, mass in menu[action].items():
            candidate[atom] = candidate.get(atom, Fraction()) + reach * mass
    candidate = read_pmf(pmf_tuple(candidate))
    before, after = metrics(old), metrics(candidate)
    difference = {key: after[key] - before[key] for key in before}

    contributions = []
    for identifier, reach, parent, action, menu in parsed:
        prior, chosen = menu[parent], menu[action]
        contributions.append({
            "node_id": identifier, "reach": reach,
            "parent_action": parent, "selected_action": action,
            "mean": reach * (expectation(chosen, lambda x, n: x) -
                             expectation(prior, lambda x, n: x)),
            "calls": reach * (expectation(chosen, lambda x, n: Fraction(n)) -
                              expectation(prior, lambda x, n: Fraction(n))),
        })
    require(sum((c["mean"] for c in contributions), Fraction()) == difference["mean"],
            "internal mean identity")
    require(sum((c["calls"] for c in contributions), Fraction()) == difference["calls"],
            "internal call identity")

    def branch(threshold):
        change = sum((reach * (hinge(menu[action], threshold) -
                               hinge(menu[parent], threshold))
                      for identifier, reach, parent, action, menu in parsed), Fraction())
        require(change == hinge(candidate, threshold) - hinge(old, threshold),
                "internal hinge identity")
        slack = threshold_value(old, threshold) - before["risk"]
        require(slack >= 0, "internal nonnegative slack")
        risk_upper = slack + change / TAU
        gain_lower = difference["mean"] - CALL_COST * difference["calls"] - BETA * risk_upper
        require(risk_upper >= difference["risk"], "internal risk upper bound")
        require(gain_lower <= difference["J"], "internal objective lower bound")
        return {"eta": threshold, "baseline_slack": slack,
                "hinge_change": change, "risk_change_upper": risk_upper,
                "J_change_lower": gain_lower}

    envelope = tuple(branch(threshold) for threshold in sorted(thresholds))
    anchor = branch(eta)
    require(min(row["risk_change_upper"] for row in envelope) == difference["risk"],
            "internal complete risk envelope")
    require(max(row["J_change_lower"] for row in envelope) == difference["J"],
            "internal complete objective envelope")
    gates = {
        "mean_nondecrease": difference["mean"] >= 0,
        "risk_nonincrease": difference["risk"] <= 0,
        "calls_nonincrease": difference["calls"] <= 0,
        "J_strict_increase": difference["J"] > 0,
    }
    anchor_gates = {
        "mean_nondecrease": difference["mean"] >= 0,
        "calls_nonincrease": difference["calls"] <= 0,
        "risk_upper_nonpositive": anchor["risk_change_upper"] <= 0,
        "J_lower_strictly_positive": anchor["J_change_lower"] > 0,
    }
    return {
        "schema": "hepta.ndu-antichain.conditional-exact-record.v1",
        "status": "conditional_exact_record_arithmetic",
        "decision": None, "adoption": None, "production_qualified": False,
        "model_quality_qualified": False, "graph_and_antichain_verified": False,
        "parameter_implementation_verified": False, "external_origin_verified": False,
        "baseline": before, "candidate": after, "difference": difference,
        "reach_sum": reach_sum, "residual_measure": pmf_tuple(rest),
        "candidate_pmf": pmf_tuple(candidate), "contributions": tuple(contributions),
        "anchor": anchor, "complete_threshold_envelope": envelope,
        "record_gates": gates, "all_record_gates_pass": all(gates.values()),
        "anchor_sufficient_gates": anchor_gates,
        "all_anchor_sufficient_gates_pass": all(anchor_gates.values()),
        "external_antecedents": (
            "complete source-bound finite DAG and law",
            "true complete-support antichain and true baseline reach probabilities",
            "all suffix measures include common prefix reward and calls",
            "same original policy at every other full-support node",
            "actual saved parameter words implement the specified actions",
        ),
    }
