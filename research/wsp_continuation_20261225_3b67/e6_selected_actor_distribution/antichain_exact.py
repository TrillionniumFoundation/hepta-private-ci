"""Exact joint distributions and same-tick plans for the fixed cached E6 policy."""
from bisect import bisect_left
from fractions import Fraction as F
from source_graph import need

LOCAL_BITS = 16384
POOL_BITS = 262144
MAX_PMF_ATOMS = 32768
MAX_POOL_ATOMS = 65536
MAX_KERNEL_ATOMS = 1000000
TAU = F(1, 20)
BETA = F(1, 4)
CALL_COST = F(1, 100)


def bounded(value, bits=LOCAL_BITS):
    need(type(value) is F and value.numerator.bit_length() <= bits
         and value.denominator.bit_length() <= bits, "ARITHMETIC_FRACTION_EXTENT")
    return value


def accumulate(out, atom, value, counts, tag, bits=LOCAL_BITS, cap=MAX_PMF_ATOMS):
    value = bounded(out.get(atom, F()) + value, bits)
    if value:
        out[atom] = value
    else:
        out.pop(atom, None)
    need(len(out) <= cap, "DISTRIBUTION_ATOM_EXTENT")
    counts[tag + "_atom_accumulations"] += 1


def checked_pmf(pmf, bits=LOCAL_BITS, cap=MAX_PMF_ATOMS):
    need(type(pmf) is dict and 1 <= len(pmf) <= cap, "PMF_EXTENT")
    total = F()
    for (reward, calls), mass in pmf.items():
        need(type(reward) is F and F(-3) <= reward <= 1
             and type(calls) is int and 1 <= calls <= 7
             and type(mass) is F and 0 < mass <= 1, "PMF_ATOM_DOMAIN")
        bounded(reward, bits); bounded(mass, bits)
        total = bounded(total + mass, bits)
    need(total == 1, "PMF_UNIT_MASS")
    return pmf


def pmf_rows(pmf):
    return [[str(x), n, str(p)] for (x, n), p in sorted(pmf.items())]


def rows_pmf(rows, bits=LOCAL_BITS, cap=MAX_PMF_ATOMS):
    need(type(rows) is list and 1 <= len(rows) <= cap, "SAVED_PMF_EXTENT")
    result = {}
    previous = None
    for row in rows:
        need(type(row) is list and len(row) == 3 and type(row[0]) is str
             and type(row[1]) is int and type(row[2]) is str, "SAVED_PMF_ROW")
        x, n, p = F(row[0]), row[1], F(row[2])
        need(str(x) == row[0] and str(p) == row[2], "SAVED_PMF_CANONICAL")
        key = (x, n)
        need(previous is None or previous < key, "SAVED_PMF_ORDER")
        previous = key
        result[key] = p
    return checked_pmf(result, bits, cap)


def vector(pmf, eta, bits=LOCAL_BITS):
    mean = calls = hinge = F()
    for (x, n), p in pmf.items():
        mean = bounded(mean + p * x, bits)
        calls = bounded(calls + p * n, bits)
        if -x > eta:
            hinge = bounded(hinge + p * (-x - eta), bits)
    return {"mean": mean, "calls": calls, "hinge": hinge}


def tail_metrics(pmf, counts, bits=LOCAL_BITS, cap=MAX_PMF_ATOMS):
    """One descending loss-tail pass; no quadratic threshold enumeration."""
    checked_pmf(pmf, bits, cap)
    losses = {}
    for (x, _n), p in pmf.items():
        losses[-x] = bounded(losses.get(-x, F()) + p, bits)
    remaining, tail, eta = TAU, F(), None
    for loss, mass in sorted(losses.items(), reverse=True):
        taken = min(remaining, mass)
        tail = bounded(tail + taken * loss, bits)
        remaining -= taken
        eta = loss
        counts["tail_atoms_visited"] += 1
        if remaining == 0:
            break
    need(remaining == 0 and eta is not None, "TAIL_MASS")
    risk = bounded(tail / TAU, bits)
    v = vector(pmf, eta, bits)
    greater = bounded(sum((p for loss, p in losses.items() if loss > eta), F()), bits)
    greater_equal = bounded(greater + losses[eta], bits)
    need(greater <= TAU <= greater_equal, "ETA_OPTIMAL_SUBGRADIENT")
    need(risk == eta + v["hinge"] / TAU, "TAIL_HINGE_IDENTITY")
    counts["tail_metric_evaluations"] += 1
    return {**v, "eta": eta, "risk": risk,
            "J": bounded(v["mean"] - BETA * risk - CALL_COST * v["calls"], bits),
            "tail_mass_strict": greater, "tail_mass_weak": greater_equal}


def forward(graph, choices, counts, tag):
    """Independent forward flow on complete augmented fees; never reads a suffix."""
    need(type(choices) is dict, "CHOICE_MAPPING")
    size = len(graph["keys"])
    for k, a in choices.items():
        need(type(k) is int and 0 <= k < size and type(a) is int
             and 0 <= a <= 5 and graph["masks"][graph["keys"][k][0]][a],
             "OVERRIDE_LEGAL_ACTION")
    mass = [F()] * size
    mass[0] = F(1)
    payoff, visits = {}, F()
    for k, (physical, fee) in enumerate(graph["keys"]):
        p = mass[k]
        if not p:
            continue
        need(0 < p <= 1, "FORWARD_OCCUPANCY")
        tick = graph["ticks"][physical]
        action = choices.get(k, graph["actions"][physical])
        need(graph["masks"][physical][action], "FORWARD_LEGAL_ACTION")
        visits = bounded(visits + p)
        counts[tag + "_positive_decisions"] += 1
        if action == 0:
            accumulate(payoff, (-fee, tick + 1), p, counts, tag)
        elif action in (4, 5):
            correct = graph["posterior"][physical]
            if action == 4:
                correct = 1 - correct
            for gross, chance in ((F(1), correct), (F(-1), 1 - correct)):
                if chance:
                    accumulate(payoff, (gross - fee, tick + 1), p * chance, counts, tag)
        else:
            need(tick < 6, "FORWARD_DEADLINE")
            for chance, child in graph["aug_edges"][k][action]:
                counts[tag + "_edge_visits"] += 1
                if chance:
                    mass[child] = bounded(mass[child] + p * chance)
                else:
                    counts[tag + "_zero_edges_skipped"] += 1
    checked_pmf(payoff)
    need(sum((p * n for (_x, n), p in payoff.items()), F()) == visits,
         "INCLUSIVE_CALLS_OCCUPANCY_IDENTITY")
    counts[tag + "_root_pmfs"] += 1
    return payoff, tuple(mass)


def relative_suffixes(graph, counts):
    """All legal first actions, then cached E6; Y excludes the incoming fee."""
    tables = [None] * graph["n"]
    total_atoms = 0
    for i in range(graph["n"] - 1, -1, -1):
        tick = graph["ticks"][i]
        menu = {}
        for action, legal in enumerate(graph["masks"][i]):
            if not legal:
                continue
            distribution = {}
            if action == 0:
                distribution[F(), tick + 1] = F(1)
            elif action in (4, 5):
                correct = graph["posterior"][i]
                if action == 4:
                    correct = 1 - correct
                if correct:
                    distribution[F(1), tick + 1] = correct
                if correct < 1:
                    distribution[F(-1), tick + 1] = 1 - correct
            else:
                need(tick < 6, "SUFFIX_DEADLINE")
                for chance, child, cost in graph["edges"][i][action]:
                    counts["suffix_physical_edge_visits"] += 1
                    if not chance:
                        counts["suffix_zero_edges_skipped"] += 1
                        continue
                    downstream = tables[child][graph["actions"][child]]
                    for (y, n), mass in downstream.items():
                        accumulate(distribution, (y - cost, n), chance * mass,
                                   counts, "suffix")
            checked_pmf(distribution)
            need(all(n >= tick + 1 + int(action in (1, 2, 3))
                     for _y, n in distribution), "SUFFIX_GLOBAL_CALLS")
            menu[action] = distribution
            total_atoms += len(distribution)
            need(total_atoms <= MAX_KERNEL_ATOMS, "PER_WORLD_KERNEL_ATOMS")
            counts["physical_action_suffix_pmfs"] += 1
        tables[i] = menu
    for i, fee in graph["keys"]:
        for distribution in tables[i].values():
            need(all(-3 <= y - fee <= 1 for y, _n in distribution),
                 "TRANSLATED_KERNEL_REWARD_RANGE")
            counts["represented_augmented_action_suffixes"] += 1
            counts["represented_augmented_suffix_atoms"] += len(distribution)
    counts["stored_relative_suffix_atoms"] += total_atoms
    return tables


class SuffixIndex:
    """A lossless K plus an exact prefix-sum hinge index, never a truncated tail."""
    def __init__(self, distribution, counts=None):
        self.counts = counts
        if counts is not None:
            counts["hinge_indices_built"] += 1
        marginal = {}
        self.mean_y = self.calls = F()
        for (y, n), p in distribution.items():
            marginal[y] = bounded(marginal.get(y, F()) + p)
            self.mean_y = bounded(self.mean_y + y * p)
            self.calls = bounded(self.calls + n * p)
        self.ys = sorted(marginal)
        self.mass, self.weighted_y = [F()], [F()]
        for y in self.ys:
            p = marginal[y]
            self.mass.append(bounded(self.mass[-1] + p))
            self.weighted_y.append(bounded(self.weighted_y[-1] + y * p))
        need(self.mass[-1] == 1, "SUFFIX_INDEX_MASS")

    def at(self, fee, eta):
        if self.counts is not None:
            self.counts["hinge_index_queries"] += 1
        threshold = fee - eta
        k = bisect_left(self.ys, threshold)
        return {"mean": bounded(self.mean_y - fee), "calls": self.calls,
                "hinge": bounded(threshold * self.mass[k] - self.weighted_y[k])}


def difference(after, before):
    return {name: bounded(after[name] - before[name])
            for name in ("mean", "calls", "hinge")}


def lower_gain(delta):
    return bounded(delta["mean"] - 5 * delta["hinge"] - CALL_COST * delta["calls"])


def locally_safe(delta):
    return (delta["mean"] >= 0 and delta["calls"] <= 0 and delta["hinge"] <= 0
            and lower_gain(delta) > 0)


def select_local(graph, kernels, occupancy, eta, counts):
    need(type(occupancy) is tuple and len(occupancy) == len(graph["keys"]),
         "OCCUPANCY_AXIS")
    indices = [{a: SuffixIndex(k, counts) for a, k in menu.items()} for menu in kernels]
    selected, records = {}, []
    for k, ((i, fee), reach) in enumerate(zip(graph["keys"], occupancy)):
        need(type(reach) is F and 0 <= reach <= 1, "OCCUPANCY_VALUE")
        if not reach:
            continue
        parent = graph["actions"][i]
        before = indices[i][parent].at(fee, eta)
        eligible, alternatives = [], []
        for a in sorted(kernels[i]):
            delta = difference(indices[i][a].at(fee, eta), before)
            gain = lower_gain(delta)
            safe = locally_safe(delta)
            alternatives.append({"action": a, **delta, "J_lower": gain, "locally_safe": safe})
            if safe:
                eligible.append((gain, a))
            counts["positive_occupancy_action_comparisons"] += 1
        if eligible:
            best_gain = max(g for g, _a in eligible)
            chosen = min(a for g, a in eligible if g == best_gain)
            need(chosen != parent, "STRICT_GAIN_CANNOT_BE_PARENT")
            selected[k] = chosen
        else:
            chosen = parent
        records.append({"augmented_id": k, "physical_id": i, "fee": fee,
                        "tick": graph["ticks"][i], "reach": reach,
                        "parent_action": parent, "selected_action": chosen,
                        "alternatives": alternatives})
    counts["local_selection_passes"] += 1
    return selected, records, indices


def verify_layer(graph, kernels, indices, occupancy, original, selections, tick, eta, counts):
    need(type(tick) is int and 0 <= tick <= 6, "LAYER")
    need(type(selections) is dict and all(type(k) is int and 0 <= k < len(occupancy)
         and occupancy[k] > 0 and type(a) is int and 0 <= a <= 5
         and graph["masks"][graph["keys"][k][0]][a] for k, a in selections.items()),
         "SELECTION_OUTSIDE_ORIGINAL_POSITIVE_SUPPORT")
    choices = {k: a for k, a in selections.items()
               if graph["ticks"][graph["keys"][k][0]] == tick}
    need(all(occupancy[k] > 0 for k in choices), "EDIT_OUTSIDE_BASELINE_POSITIVE_SUPPORT")
    residual = dict(original)
    reached = F()
    vector_change = {"mean": F(), "calls": F(), "hinge": F()}
    layer = []
    for k, ((i, fee), mu) in enumerate(zip(graph["keys"], occupancy)):
        if not mu or graph["ticks"][i] != tick:
            continue
        parent = graph["actions"][i]
        selected = choices.get(k, parent)
        need(type(selected) is int and selected in kernels[i], "SELECTED_MENU")
        reached = bounded(reached + mu)
        layer.append((i, fee, mu, selected))
        for (y, n), probability in kernels[i][parent].items():
            accumulate(residual, (y - fee, n), -mu * probability, counts, "replacement_remove")
        delta = difference(indices[i][selected].at(fee, eta),
                           indices[i][parent].at(fee, eta))
        need(selected == parent or locally_safe(delta), "UNSAFE_SELECTED_ALTERNATIVE")
        for name in vector_change:
            vector_change[name] = bounded(vector_change[name] + mu * delta[name])
    need(0 <= reached <= 1 and all(p >= 0 for p in residual.values()),
         "ANTICHAIN_RESIDUAL_NONNEGATIVE")
    need(sum(residual.values(), F()) == 1 - reached, "ANTICHAIN_RESIDUAL_MASS")
    predicted = dict(residual)
    for i, fee, mu, selected in layer:
        for (y, n), probability in kernels[i][selected].items():
            accumulate(predicted, (y - fee, n), mu * probability, counts, "replacement_add")
    checked_pmf(predicted)
    actual, actual_occupancy = forward(graph, choices, counts, "plan")
    need(actual == predicted, "INDEPENDENT_FORWARD_JOINT_REPLACEMENT")
    for k, (i, _fee) in enumerate(graph["keys"]):
        if graph["ticks"][i] <= tick:
            need(actual_occupancy[k] == occupancy[k], "UNCHANGED_PREFIX_OCCUPANCY")
    old_vector, actual_vector = vector(original, eta), vector(actual, eta)
    need(difference(actual_vector, old_vector) == vector_change,
         "INDEPENDENT_FIXED_ETA_VECTOR_REPLACEMENT")
    counts["independent_joint_replacement_checks"] += 1
    counts["independent_vector_replacement_checks"] += 1
    metrics = tail_metrics(actual, counts)
    prior = tail_metrics(original, counts)
    slack = bounded(eta + 20 * old_vector["hinge"] - prior["risk"])
    need(slack >= 0, "BASELINE_ANCHOR_SLACK")
    gain = lower_gain(vector_change)
    need(metrics["risk"] - prior["risk"] <= slack + 20 * vector_change["hinge"],
         "PER_WORLD_RISK_WITH_ANCHOR_SLACK")
    need(metrics["J"] - prior["J"] >= gain - BETA * slack, "PER_WORLD_GAIN_WITH_SLACK")
    return actual, {"tick": tick, "changed_nodes": len(choices),
                    "changed_reach_sum": bounded(sum((occupancy[k] for k in choices), F())),
                    "antichain_reach_sum": reached, "residual_mass": 1 - reached,
                    "vector_change": vector_change, "J_lower_at_pooled_eta": gain,
                    "baseline_eta_slack": slack, "metrics": metrics,
                    "joint_replacement_exact": True, "vector_replacement_exact": True,
                    "parameter_implementation_verified": False, "decision": None}


def add_equal_world(pool, pmf, worlds, counts):
    need(type(worlds) is int and worlds > 0, "POOL_WORLD_COUNT")
    for atom, mass in pmf.items():
        accumulate(pool, atom, mass / worlds, counts, "pool", POOL_BITS, MAX_POOL_ATOMS)


def pooled_report(baseline, plans, summed_vectors, counts):
    need(len(plans) == len(summed_vectors) == 7, "SEVEN_PREDECLARED_PLANS")
    prior = tail_metrics(baseline, counts, POOL_BITS, MAX_POOL_ATOMS)
    eta = prior["eta"]
    before = vector(baseline, eta, POOL_BITS)
    reports = []
    for tick, (distribution, delta) in enumerate(zip(plans, summed_vectors)):
        after = tail_metrics(distribution, counts, POOL_BITS, MAX_POOL_ATOMS)
        after_vector = vector(distribution, eta, POOL_BITS)
        actual_delta = {name: bounded(after_vector[name] - before[name],
                                      POOL_BITS) for name in before}
        need(actual_delta == delta, "POOLED_VECTOR_IDENTITY")
        gain = bounded(delta["mean"] - 5 * delta["hinge"] - CALL_COST * delta["calls"],
                       POOL_BITS)
        need(delta["mean"] >= 0 and delta["calls"] <= 0 and delta["hinge"] <= 0 and gain >= 0,
             "POOLED_LOCAL_DOMINANCE_SUM")
        need(after["risk"] - prior["risk"] <= 20 * delta["hinge"],
             "POOLED_RISK_CERTIFICATE")
        need(after["J"] - prior["J"] >= gain, "POOLED_OBJECTIVE_CERTIFICATE")
        reports.append({"tick": tick, "metrics": after, "fixed_eta": eta,
                        "vector_change": delta, "J_lower": gain,
                        "actual_changes": {name: bounded(after[name] - prior[name], POOL_BITS)
                                           for name in ("mean", "risk", "calls", "J")},
                        "strict_J_certified_on_saved_TRAIN": gain > 0,
                        "abstract_policy_only": True, "decision": None})
    return {"baseline": prior, "plans": reports, "decision": None,
            "production_eligible": False, "parameter_realizability_verified": False,
            "model_quality_on_new_data_evaluated": False}

