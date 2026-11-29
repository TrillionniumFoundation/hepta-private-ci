"""Exact optimal-policy support diagnostics for the fixed-terminal DAG family.

This module consumes supplied graphs and frozen terminal words. It authenticates
neither source ownership nor a neural head, and never declares an outer exclusion.
Returned arrays are private scientific intermediates, not public evidence.
"""
from fractions import Fraction
from exact_dag_certificate import TERMINAL, pair, rational, validate


def record(work, name, amount=1):
    work[name] = work.get(name, 0) + amount


def prepare(graph, terminal_scores, work, budget=lambda: None):
    """Build exact Bellman maxima, a support certificate and a positive-gap floor."""
    budget()
    masks = graph["masks"]
    if not masks or any(len(row) != 6 or any(type(x) is not bool for x in row)
                        or not any(row) for row in masks):
        raise ValueError("complete nonempty legal masks")
    arbitrary = [next(a for a in range(6) if row[a]) for row in masks]
    checked = validate(graph, arbitrary, arbitrary)
    record(work, "graph_validations")
    budget()
    n, order, initial, masks, terminal, edges, _, _ = checked
    if len(terminal_scores) != n:
        raise ValueError("complete frozen terminal score rows")
    allowed = []
    for node, words in enumerate(terminal_scores):
        budget()
        if len(words) != 3:
            raise ValueError("three frozen terminal words")
        scores = [rational(v) for v in words]
        if scores[0] != 0 or scores[1] != -scores[2] or abs(scores[1]) > 1:
            raise ValueError("fixed zero and antisymmetric terminal scores")
        fixed = [a for a in TERMINAL if masks[node][a]]
        if not fixed:
            raise ValueError("one legal fixed terminal required")
        winner = max(fixed, key=lambda a: (scores[TERMINAL.index(a)], -a))
        allowed.append(tuple(sorted([winner] + [
            a for a in (1, 2, 3) if masks[node][a]])))
        record(work, "terminal_rank_rows")

    values, qvalues, best = [Fraction(0)] * n, [None] * n, [None] * n
    for node in reversed(order):
        budget()
        qvalues[node] = {a: terminal[node][a] if a in TERMINAL else sum(
            (p * (values[after] - fee) for p, after, fee in edges[node][a - 1]),
            Fraction(0)) for a in allowed[node]}
        values[node] = max(qvalues[node].values())
        best[node] = tuple(a for a in allowed[node] if qvalues[node][a] == values[node])
        record(work, "exact_bellman_nodes")
        record(work, "exact_bellman_action_values", len(allowed[node]))
    record(work, "exact_bellman_DPs")
    chosen = [actions[0] for actions in best]
    reached = [False] * n
    reached[initial] = True
    for node in order:
        budget()
        if reached[node] and chosen[node] not in TERMINAL:
            for p, after, _ in edges[node][chosen[node] - 1]:
                if p > 0:
                    reached[after] = True
        record(work, "chosen_support_nodes")
    record(work, "chosen_support_passes")

    # Every global-optimal policy reaches each marked node. Propagate only a
    # unique optimal action, which is then necessary at every such node.
    forced_reach = [False] * n
    forced_reach[initial] = True
    forced = []
    for node in order:
        budget()
        if forced_reach[node] and len(best[node]) == 1:
            action = best[node][0]
            forced.append((node, action))
            if action not in TERMINAL:
                for p, after, _ in edges[node][action - 1]:
                    if p > 0:
                        forced_reach[after] = True
        record(work, "forced_prefix_nodes")
    record(work, "forced_prefix_passes")

    # A reached state's occupancy includes at least one positive path product.
    # The minimum over all allowed positive paths is a lower bound, even when
    # several paths merge and their occupancies add.
    least_path = [None] * n
    least_path[initial] = Fraction(1)
    for node in order:
        budget()
        if least_path[node] is not None:
            for action in allowed[node]:
                if action in TERMINAL:
                    continue
                for p, after, _ in edges[node][action - 1]:
                    if p > 0:
                        candidate = least_path[node] * p
                        if least_path[after] is None or candidate < least_path[after]:
                            least_path[after] = candidate
        record(work, "least_positive_path_nodes")
    record(work, "least_positive_path_passes")
    positive_terms = []
    for node in order:
        budget()
        if least_path[node] is not None:
            for action, q in qvalues[node].items():
                regret = values[node] - q
                if regret > 0:
                    positive_terms.append((least_path[node] * regret, node, action))
        record(work, "positive_regret_scan_nodes")
    floor = min(positive_terms) if positive_terms else None
    support = tuple(node for node in order if reached[node])
    record(work, "profiles_prepared")
    budget()
    return dict(checked=checked, allowed=allowed, values=values, qvalues=qvalues,
                optimal_actions=best, chosen=chosen, support=support,
                all_chosen_support_optima_unique=all(len(best[s]) == 1 for s in support),
                forced_assignments=tuple(forced), least_path=least_path,
                positive_gap_floor=None if floor is None else floor[0],
                positive_gap_witness=None if floor is None else floor[1:],
                source_authenticated=False, numerical_cell_authenticated=False)


def policy_value(profile, actions, work, budget=lambda: None):
    """Independent exact evaluation/occupancy and the Bellman-regret identity."""
    n, order, initial, _, terminal, edges, _, _ = profile["checked"]
    if len(actions) != n or any(type(a) is not int or a not in profile["allowed"][s]
                               for s, a in enumerate(actions)):
        raise ValueError("complete fixed-terminal-family policy")
    values = [Fraction(0)] * n
    for node in reversed(order):
        budget()
        a = actions[node]
        values[node] = terminal[node][a] if a in TERMINAL else sum(
            (p * (values[after] - fee) for p, after, fee in edges[node][a - 1]),
            Fraction(0))
        record(work, "exact_policy_nodes")
    record(work, "exact_policy_DPs")
    occupancy = [Fraction(0)] * n
    occupancy[initial] = Fraction(1)
    for node in order:
        budget()
        a = actions[node]
        if a not in TERMINAL:
            for p, after, _ in edges[node][a - 1]:
                occupancy[after] += occupancy[node] * p
        record(work, "exact_occupancy_nodes")
    record(work, "exact_occupancy_passes")
    residual = sum((occupancy[s] * (profile["values"][s] -
                   profile["qvalues"][s][actions[s]]) for s in order), Fraction(0))
    gap = profile["values"][initial] - values[initial]
    if gap != residual or gap < 0:
        raise ArithmeticError("exact nonnegative Bellman-regret identity")
    floor = profile["positive_gap_floor"]
    if gap > 0 and (floor is None or gap < floor):
        raise ArithmeticError("positive-gap floor failed")
    return dict(value=values[initial], gap=gap, regret_sum=residual,
                occupancy=occupancy, attains_upper=gap == 0,
                actual_neural_policy_authenticated=False)


def aggregate_floor(profiles, weights):
    """Conditional gap floor; no infeasibility/optimality conclusion is made."""
    if not profiles or len(profiles) != len(weights):
        raise ValueError("nonempty profile/weight layout")
    weights = [w if isinstance(w, Fraction) else rational(w) for w in weights]
    if any(w < 0 for w in weights) or sum(weights) <= 0:
        raise ValueError("nonnegative weights with positive total")
    upper = sum((w * p["values"][p["checked"][2]]
                 for p, w in zip(profiles, weights)), Fraction(0))
    terms = [w * p["positive_gap_floor"] for p, w in zip(profiles, weights)
             if w > 0 and p["positive_gap_floor"] is not None]
    return dict(upper=pair(upper), nonzero_gap_floor=None if not terms else pair(min(terms)),
                conditional_only=True, excludes_upper_attainment=False,
                neural_family_global_upper_certified=False)


def _first_open(profiles, prefix, work, budget):
    assignments = {(world, node): action for world, node, action in prefix}
    if len(assignments) != len(prefix):
        raise ValueError("duplicate prefix assignment")
    for world, p in enumerate(profiles):
        n, order, initial, _, _, edges, _, _ = p["checked"]
        reached = [False] * n
        reached[initial] = True
        for node in order:
            budget()
            record(work, "partition_closure_nodes")
            if not reached[node]:
                continue
            if (world, node) not in assignments:
                return world, node
            action = assignments[(world, node)]
            if action not in p["optimal_actions"][node]:
                raise ValueError("prefix contains a nonoptimal action")
            if action not in TERMINAL:
                for probability, after, _ in edges[node][action - 1]:
                    if probability > 0:
                        reached[after] = True
    return None


def partition(profiles, max_expansions, max_leaves, work, budget=lambda: None):
    """Enumerate support cells with exact frontier coverage under normal caps.

    Leaves and frontier prefixes are mathematical action constraints only.
    No neural feasibility, exclusion, radius or actual candidate is evaluated.
    A budget exception aborts this in-memory call; it is not a resume receipt.
    """
    if not 1 <= len(profiles) <= 32:
        raise ValueError("one to thirty-two worlds")
    if (type(max_expansions) is not int or type(max_leaves) is not int
            or not 0 <= max_expansions <= 10000 or not 1 <= max_leaves <= 10000):
        raise ValueError("bounded explicit enumeration caps")
    frontier, leaves, expanded = [()], [], 0
    while frontier:
        budget()
        if expanded >= max_expansions or len(leaves) >= max_leaves:
            break
        prefix = frontier.pop()
        open_node = _first_open(profiles, prefix, work, budget)
        if open_node is None:
            leaves.append(prefix)
            record(work, "support_cells_completed")
            continue
        world, node = open_node
        actions = profiles[world]["optimal_actions"][node]
        frontier.extend(prefix + ((world, node, a),) for a in reversed(actions))
        expanded += 1
        record(work, "support_partition_expansions")
        record(work, "support_partition_children", len(actions))
    return dict(leaves=leaves, frontier=frontier, expanded=expanded,
                complete=not frontier, coverage_is_mathematical_only=True,
                neural_feasibility_calls=0, actual_candidates=0)
