"""Exact one-bias event sweep; model-derived scalar score evaluations are counted."""
import copy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import exact_dag_certificate as dag

SIGN = 1 << 63
MASK = (1 << 64) - 1
MAX = float.fromhex("0x1.fffffffffffffp+1023")


def need(value, message):
    if not value:
        raise ValueError(message)


def count(work, name, n=1):
    work[name] = work.get(name, 0) + n


def exact(value):
    need(type(value) in (int, float, Fraction), "exact scalar type")
    if type(value) is float:
        need(math.isfinite(value), "finite scalar")
    result = Fraction(value)
    need(max(result.numerator.bit_length(), result.denominator.bit_length()) <= 8192,
         "bounded exact scalar result")
    return result


def number(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite binary64 scalar")
    return float(value)


def word(value):
    return struct.unpack("<Q", struct.pack("<d", number(value)))[0]


def order_key(value):
    value = word(value)
    return (~value & MASK) if value & SIGN else value | SIGN


def from_key(key):
    need(type(key) is int and order_key(-MAX) <= key <= order_key(MAX),
         "finite ordered binary64 key")
    bits = (key & ~SIGN) if key & SIGN else (~key & MASK)
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def hex_key(key):
    return struct.pack("<d", from_key(key)).hex()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def first_represented(bound, closed, work):
    """Quantize one exact threshold, then prove its exact adjacent-word bracket."""
    bound = exact(bound)
    def accepts(key):
        count(work, "exact_quantization_comparisons")
        value = Fraction(from_key(key))
        return value >= bound if closed else value > bound
    low, high = order_key(-MAX), order_key(MAX)
    if bound < -Fraction(MAX) or (bound == -Fraction(MAX) and closed):
        return low
    if bound > Fraction(MAX) or (bound == Fraction(MAX) and not closed):
        return None
    key = order_key(float(bound))
    if not accepts(key):
        key += 1
    elif key > low and accepts(key-1):
        key -= 1
    # This bracket, rather than a trust in Fraction-to-float rounding, is authority.
    need(low <= key <= high and accepts(key) and (key == low or not accepts(key-1)),
         "first represented threshold bracket")
    return key


def radius_span(q0, action, work, budget=lambda: None):
    need(type(action) is int and action in (1, 2, 3), "one continuation action")
    need(len(q0) == 3 and all(len(row) == 49 for row in q0), "complete original Q147")
    q0 = [[number(x) for x in row] for row in q0]
    norm2 = exact(sum((Fraction(x)**2 for row in q0 for x in row), Fraction(0)))
    b0 = q0[action-1][48]
    center = order_key(b0)
    def fits(key):
        budget()
        count(work, "exact_radius_predicates")
        return 4*(Fraction(from_key(key))-Fraction(b0))**2 <= norm2
    left, right = order_key(-MAX), center
    while left < right:
        middle = (left+right)//2
        if fits(middle):
            right = middle
        else:
            left = middle+1
    low = left
    left, right = center, order_key(MAX)
    while left < right:
        middle = (left+right+1)//2
        if fits(middle):
            left = middle
        else:
            right = middle-1
    high = left
    need(fits(low) and fits(high), "stored scalar sphere endpoints")
    return low, high, center, norm2


def score(constant, bias, work):
    # Pinned NumPy49 lemma: bias is the last leaf; +0 is the reduction identity.
    count(work, "scalar_score_evaluations")
    value = 0.0 + (constant+bias)
    need(math.isfinite(value), "whole interval must have finite represented scores")
    return value


def first_winner(constant, rival_score, action, rival, low, high, work):
    constant, rival_score = number(constant), number(rival_score)
    need(type(action) is int and type(rival) is int and 0 <= action < 6 and
         0 <= rival < 6 and action != rival and low <= high, "fixed competing actions")
    def wins(key):
        value = score(constant, from_key(key), work)
        return value > rival_score if rival < action else value >= rival_score
    # Check both endpoints, even when the first already wins, to exclude overflow.
    wins_low, wins_high = wins(low), wins(high)
    if wins_low:
        return low
    if not wins_high:
        return None
    target = math.nextafter(rival_score, math.inf) if rival < action else rival_score
    previous = math.nextafter(target, -math.inf)
    need(math.isfinite(target) and math.isfinite(previous), "interior finite rounding boundary")
    midpoint = (Fraction(previous)+Fraction(target))/2
    closed = word(target) & 1 == 0
    key = first_represented(midpoint-Fraction(constant), closed, work)
    need(key is not None and low < key <= high and wins(key) and not wins(key-1),
         "actual adjacent-score event qualification")
    count(work, "interior_thresholds_certified")
    return key


def evaluate(checked, actions, work, budget):
    n, order, initial, _, terminal, edges, _, _ = checked
    count(work, "exact_policy_DPs_attempted")
    values = [Fraction(0)] * n
    for node in reversed(order):
        budget()
        action = actions[node]
        values[node] = exact(terminal[node][action] if action in dag.TERMINAL else sum(
            (p*(values[after]-fee) for p, after, fee in edges[node][action-1]), Fraction(0)))
        count(work, "exact_policy_nodes")
    count(work, "exact_policy_DPs_completed")
    return values[initial]


def sweep(graphs, constants, baseline_scores, q0, action, weights, work, budget=lambda: None):
    """Global optimum along one scalar coordinate in the supplied finite family.

    All other scores are frozen. Every world must retain its incumbent value.
    Full source identity and the actual NumPy49 scalar decomposition are external
    premises. A partial/budget exception returns no optimum certificate.
    """
    count(work, "single_coordinate_sweeps_attempted")
    need(1 <= len(graphs) <= 32 and len(graphs) == len(constants) ==
         len(baseline_scores) == len(weights), "bounded complete family")
    need(sum(len(g["states"]) for g in graphs) <= 20000, "total state cap")
    weights = [exact(w) for w in weights]
    need(all(w >= 0 for w in weights) and any(w > 0 for w in weights),
         "positive nonnegative weighted objective")
    frozen = copy.deepcopy(dict(graphs=graphs, constants=constants,
        baseline_scores=baseline_scores, q0=q0, action=action,
        weights=[dag.pair(w) for w in weights]))
    encoded = canonical(frozen).encode()
    need(len(encoded) <= 32 << 20, "complete input byte cap")
    graphs, constants, baseline_scores, q0 = (
        frozen[k] for k in ("graphs", "constants", "baseline_scores", "q0"))
    low, high, center, norm2 = radius_span(q0, action, work, budget)
    checked, base_policies, policies, events = [], [], [], {}
    for world, (graph, cs, rows) in enumerate(zip(graphs, constants, baseline_scores)):
        need(len(cs) == len(rows) == len(graph["states"]), "full all-state row coverage")
        base, current = [], []
        for node, (c, row, mask) in enumerate(zip(cs, rows, graph["masks"])):
            budget()
            c = number(c)
            row = [number(v) for v in row]
            need(len(row) == len(mask) == 6 and all(type(v) is bool for v in mask),
                 "complete legal and score row")
            need(word(score(c, from_key(center), work)) == word(row[action]),
                 "original scalar decomposition must match incumbent score bits")
            choices = [a for a, legal in enumerate(mask) if legal and a != action]
            need(choices, "one unedited legal rival required")
            rival = max(choices, key=lambda a: (row[a], -a))
            base.append(max((a for a, legal in enumerate(mask) if legal),
                            key=lambda a: (row[a], -a)))
            threshold = first_winner(c, row[rival], action, rival, low, high, work)
            if not mask[action]:
                threshold = None
            current.append(action if threshold == low else rival)
            if threshold is not None and threshold > low:
                events.setdefault(threshold, []).append((world, node))
            count(work, "all_state_threshold_rows")
        checked.append(dag.validate(graph, base, current))
        count(work, "graph_validations")
        base_policies.append(base); policies.append(current)
    incumbent = [evaluate(g, a, work, budget) for g, a in zip(checked, base_policies)]
    values = [evaluate(g, a, work, budget) for g, a in zip(checked, policies)]
    def objective(vector):
        result = Fraction(0)
        for weight, value in zip(weights, vector):
            result = exact(result+weight*value)
        return result
    original_objective = objective(incumbent)
    best = dict(objective=original_objective, key=center, values=incumbent.copy(), region=None)
    event_keys = sorted(events)
    schedule_sha = hashlib.sha256(canonical([
        dict(bias_f64_le_hex=hex_key(key), rows=events[key]) for key in event_keys]).encode()).hexdigest()
    cell_left = low
    for event in event_keys+[high+1]:
        budget()
        cell_right = event-1
        need(cell_left <= cell_right, "complete nonempty bias partition")
        safe = all(value >= old for value, old in zip(values, incumbent))
        value = objective(values)
        candidate = min(max(center, cell_left), cell_right)
        # Equal numeric zeros can tie in distance away from a nonzero incumbent.
        negative_zero = order_key(-0.0)
        if (candidate != center and word(from_key(candidate)) == 0 and
                cell_left <= negative_zero <= cell_right):
            candidate = negative_zero
        def tie(key):
            return (abs(Fraction(from_key(key))-Fraction(from_key(center))),
                    0 if key == center else 1, key)
        if safe and (value > best["objective"] or
                (value == best["objective"] and tie(candidate) <= tie(best["key"]))):
            best = dict(objective=value, key=candidate, values=values.copy(),
                        region=[cell_left, cell_right])
        count(work, "policy_cells_completed")
        if event <= high:
            # Simultaneous thresholds must all apply before any objective is read.
            affected = set()
            for world, node in events[event]:
                policies[world][node] = action
                affected.add(world)
                count(work, "state_switches_applied")
            for world in sorted(affected):
                values[world] = evaluate(checked[world], policies[world], work, budget)
            count(work, "event_groups_completed")
            cell_left = event
    need(best["region"] is not None, "incumbent-containing feasible cell must be visited")
    radius = 4*(Fraction(from_key(best["key"]))-Fraction(from_key(center)))**2
    need(radius <= norm2 and best["objective"] >= original_objective, "stored scalar sphere and value")
    answer = dict(schema="hepta-single-q-bias-complete-f64-sweep-v1",
        status="COMPLETE_CONDITIONAL_SINGLE_COORDINATE_OPTIMUM",
        input_sha256=hashlib.sha256(encoded).hexdigest(),
        method_sha256=dict(sweep=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                          exact_graph=hashlib.sha256(Path(dag.__file__).read_bytes()).hexdigest()),
        action=action, low_f64_le_hex=hex_key(low), high_f64_le_hex=hex_key(high),
        incumbent_bias_f64_le_hex=hex_key(center), selected_bias_f64_le_hex=hex_key(best["key"]),
        selected_constant_policy_interval_f64_le_hex=[hex_key(k) for k in best["region"]],
        event_schedule_sha256=schedule_sha, event_groups=len(events),
        state_events=sum(len(v) for v in events.values()), policy_cells=len(events)+1,
        original_weighted_value=dag.pair(original_objective),
        optimal_weighted_value=dag.pair(best["objective"]),
        individual_world_values=[dag.pair(v) for v in best["values"]],
        individual_incumbent_values=[dag.pair(v) for v in incumbent],
        all_world_non_degradation=True, complete_scalar_domain_covered=True,
        original_q_norm2=dag.pair(norm2), four_scalar_displacement2=dag.pair(radius),
        source_authenticated=False, numeric_profile_authenticated=False,
        numpy49_scalar_lemma_required=True, actual_neural_candidate_verified=False,
        global_q147_optimum_claimed=False, parameter_writes=0,
        work=dict(work))
    finished_work = dict(work)
    count(finished_work, "single_coordinate_sweeps_completed")
    answer["work"] = finished_work
    need(len(canonical(answer).encode()) <= 65536, "bounded complete scalar certificate")
    budget()
    count(work, "single_coordinate_sweeps_completed")
    return answer


def verify(graphs, constants, scores, q0, action, weights, claimed, work, budget=lambda: None):
    rebuilt = sweep(graphs, constants, scores, q0, action, weights, work, budget)
    expected, actual = dict(claimed), dict(rebuilt)
    expected.pop("work", None); actual.pop("work", None)
    need(canonical(expected) == canonical(actual), "complete scalar optimum replay differs")
    return rebuilt
