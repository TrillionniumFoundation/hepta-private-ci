"""Exact one-dimensional proposal bounds for the frozen original4324 row family.

This module chooses neither a new feature nor a second row/endpoint. Neural
primitive values enter only as source-bound native captures. Array influence
bounds use separated binary64 ufunc operations with outward nextafter; every
logical bias constraint uses exact rational endpoints.
"""
from fractions import Fraction as F
import math
import struct
import numpy as np

U = F(1, 2**53)
TINY_HALF = F(1, 2**1075)
BETA_LIMIT = F(1, 8)
Q_LIMIT = F(1, 4)
MARGIN = F(1, 2**40)


def directed(value, upper):
    result = float(value)
    assert math.isfinite(result)
    exact = F(result)
    if (exact < value) if upper else (exact > value):
        result = math.nextafter(result, math.inf if upper else -math.inf)
    assert F(result) >= value if upper else F(result) <= value
    return result


def words(values):
    return np.asarray(values, dtype="<f8").tobytes().hex()


def choose(scores, legal):
    winner = next(i for i, enabled in enumerate(legal) if enabled)
    for i in range(winner + 1, 6):
        if legal[i] and scores[i] > scores[winner]:
            winner = i
    return winner


def fixed_choice(scores):
    winner = 0
    for action in (4, 5):
        if scores[action] > scores[winner]:
            winner = action
    return winner


def body_belief_norms(network):
    """Exact source-only row displacements, independent of row quality."""
    v = [F(float(x)) for x in network["w2"][3]]
    c = F(float(network["b2"][3]))
    belief_square = sum((x*x for x in v), c*c)
    result = []
    for row, raw in enumerate(network["w1"]):
        a = [F(float(x)) for x in raw]
        b = F(float(network["b1"][row]))
        direct = sum(((x - (F(2) if k == 83 else F(0)))**2
                      for k, x in enumerate(a)), (b + 1)**2)
        direct += sum(((x - (F(2) if k == row else F(0)))**2
                       for k, x in enumerate(v)), c*c)
        formula = sum((x*x for x in a), b*b) + belief_square + 9 + 2*b - 4*a[83] - 4*v[row]
        assert direct == formula
        result.append(direct)
    return result


def row_interference(hidden, replacement, legal, network, check_budget):
    """Return48 certified upper bounds, then choose once by E, exact D2, index."""
    h = np.asarray(hidden, dtype="<f8")
    z = np.asarray(replacement, dtype="<f8")
    mask = np.asarray(legal, dtype=np.bool_)
    assert h.ndim == 2 and h.shape[1] == 49 and z.shape == (len(h),)
    assert mask.shape == (len(h), 6)
    assert np.isfinite(h).all() and np.isfinite(z).all()
    assert np.all(np.abs(h[:, :48]) <= 1) and np.all(np.abs(z) <= 1)
    assert np.all(h[:, 48].view("<u8") == np.float64(1).view("<u8"))
    assert np.all(mask[:, [0, 4, 5]])
    # Separated subtraction and multiply arrays cannot contract into an FMA.
    difference = np.nextafter(np.abs(z[:, None] - h[:, :48]), np.inf)
    assert np.isfinite(difference).all()
    gamma = 100 * U / (1 - 100 * U)
    underflow = 100 * TINY_HALF / (1 - 100 * U)
    all_bounds = []
    proof = []
    multiplications = 0
    for head in range(3):
        check_budget()
        weights = np.asarray(network["w2"][head], dtype="<f8")
        assert weights.shape == (48,) and np.isfinite(weights).all()
        assert np.all(np.abs(weights) <= 1e6)
        bias = F(float(network["b2"][head]))
        assert abs(bias) <= 1_000_000
        absolute_sum = sum((abs(F(float(x))) for x in weights), abs(bias))
        error_two_folds = 2 * (gamma * absolute_sum + underflow)
        error_up = directed(error_two_folds, True)
        active = mask[:, head + 1]
        count = int(np.count_nonzero(active))
        if count:
            products = np.nextafter(difference[active] * np.abs(weights)[None, :], np.inf)
            maximum = np.max(products, axis=0)
            bound = np.nextafter(maximum + error_up, np.inf)
            assert np.isfinite(bound).all()
            multiplications += count * 48
        else:
            bound = np.zeros(48, dtype="<f8")
        all_bounds.append(bound)
        proof.append({"head": head, "active_states": count,
                      "absolute_sum_exact": str(absolute_sum),
                      "two_fold_error_exact": str(error_two_folds),
                      "two_fold_error_upper_f64_le_hex": words([error_up])})
    per_head = np.asarray(all_bounds, dtype="<f8")
    combined = np.max(per_head, axis=0)
    norms = body_belief_norms(network)
    row = min(range(48), key=lambda j: (float(combined[j]), norms[j], j))
    return row, {
        "selected_row": row, "row_count": 48,
        "interference_upper_f64_le_hex": words(combined),
        "per_head_upper_f64_le_hex": words(per_head),
        "exact_body_belief_displacement_squared": [str(x) for x in norms],
        "selected_interference_upper": float(combined[row]),
        "tie_order": ["minimum certified influence bound", "minimum exact body/B displacement squared", "minimum row index"],
        "fold_proofs": proof,
        "array_subtractions": len(h)*48,
        "array_absolute_products": multiplications,
        "all_48_rows_considered_before_any_row_readout": True,
        "neural_head_dot_calls_in_this_function": 0,
    }


class Interval:
    def __init__(self, name):
        self.name = name
        self.low = -BETA_LIMIT
        self.high = BETA_LIMIT
        self.low_witness = {"kind": "frozen_beta_box", "value": str(self.low)}
        self.high_witness = {"kind": "frozen_beta_box", "value": str(self.high)}
        self.impossible = None
        self.lower_constraints = 0
        self.upper_constraints = 0

    def lower(self, value, witness):
        self.lower_constraints += 1
        if value > self.low:
            self.low = value
            self.low_witness = dict(witness, value=str(value))

    def upper(self, value, witness):
        self.upper_constraints += 1
        if value < self.high:
            self.high = value
            self.high_witness = dict(witness, value=str(value))

    def exclude(self, witness):
        if self.impossible is None:
            self.impossible = witness

    def empty(self):
        return self.impossible is not None or self.low > self.high

    def record(self):
        return {"name": self.name, "empty": self.empty(),
                "lower_exact": str(self.low), "upper_exact": str(self.high),
                "lower_witness": self.low_witness, "upper_witness": self.high_witness,
                "logical_empty_witness": self.impossible,
                "lower_constraints": self.lower_constraints, "upper_constraints": self.upper_constraints}


def propose_bias(dots, terminal_scores, old_scores, legal, possible, certified,
                 old_actions, keys, network, check_budget):
    """Complete-state closed outer and one conservative inner interval."""
    n = len(dots)
    arrays = [np.asarray(value) for value in (dots, terminal_scores, old_scores, legal, possible, certified, old_actions)]
    d, term, old, masks, safe, cert, actions = arrays
    assert d.shape == (n, 3) and term.shape == old.shape == (n, 6)
    assert masks.shape == safe.shape == cert.shape == (n, 6)
    assert actions.shape == (n,) and len(keys) == n
    assert np.isfinite(d).all() and np.isfinite(term).all() and np.isfinite(old).all()
    assert np.max(np.abs(d)) <= 48e6
    assert np.all(masks[:, [0, 4, 5]]) and np.all(~cert | safe)
    biases = [F(float(x)) for x in network["b2"][:3]]
    assert all(abs(bias) <= 1_000_000 for bias in biases)
    param_error = [U * (abs(b) + BETA_LIMIT) + TINY_HALF for b in biases]
    outer, inner = Interval("outer_necessary"), Interval("inner_sufficient")
    possible_top = np.zeros((n, 3), dtype=np.bool_)
    stats = {"states": n, "two_possible_safe_sides": 0, "only_fixed_possible_safe": 0,
             "only_continuation_possible_safe": 0, "neither_possible_safe": 0,
             "no_legal_continuation": 0, "inner_safe_continuation_dominates": 0,
             "rational_eta_rows": 0, "new_optimizer_calls": 0}
    for s in range(n):
        if s % 128 == 0:
            check_budget()
        old_action = int(actions[s])
        assert masks[s, old_action] and safe[s, old_action] and cert[s, old_action]
        assert choose(old[s], masks[s]) == old_action
        enabled = [i for i in range(3) if masks[s, i+1]]
        f = fixed_choice(term[s])
        threshold = F(float(term[s, f]))
        assert threshold >= 0
        witness = {"state": keys[s], "fixed_action": f}
        if not enabled:
            stats["no_legal_continuation"] += 1
            if not safe[s, f]:
                outer.exclude(dict(witness, kind="no_possible_safe_fixed_winner"))
            if not cert[s, f]:
                inner.exclude(dict(witness, kind="no_certified_safe_fixed_winner"))
            continue
        reference, low, high = {}, {}, {}
        for i in enabled:
            value = F(float(d[s, i]))
            eta = param_error[i] + U * (abs(value) + abs(biases[i]) + BETA_LIMIT + param_error[i]) + TINY_HALF
            # Widen to an upper binary64 before constraints to reduce rational
            # numerator size; all necessity/sufficiency directions stay valid.
            eta = F(directed(eta, True))
            a = value + biases[i]
            reference[i] = (a, eta)
            low[i], high[i] = a - eta, a + eta
            stats["rational_eta_rows"] += 1
            w = dict(witness, action=i+1)
            old_q = F(float(old[s, i+1]))
            outer.lower(old_q - Q_LIMIT - a - eta, dict(w, kind="necessary_Q_score_lower"))
            outer.upper(old_q + Q_LIMIT - a + eta, dict(w, kind="necessary_Q_score_upper"))
            inner.lower(old_q - Q_LIMIT - a + eta, dict(w, kind="sufficient_Q_score_lower"))
            inner.upper(old_q + Q_LIMIT - a - eta, dict(w, kind="sufficient_Q_score_upper"))
        maximum_lower = max(low.values())
        p = [i for i in enabled if high[i] >= maximum_lower]
        assert p
        possible_top[s, p] = True
        p_safe = [i for i in p if safe[s, i+1]]
        if safe[s, f] and p_safe:
            stats["two_possible_safe_sides"] += 1
        elif safe[s, f]:
            stats["only_fixed_possible_safe"] += 1
            outer.upper(threshold - maximum_lower, dict(witness, kind="only_fixed_possible_safe"))
        elif p_safe:
            stats["only_continuation_possible_safe"] += 1
            outer.lower(threshold - max(high[i] for i in p_safe),
                        dict(witness, kind="only_continuation_possible_safe", possible_safe_heads=[i+1 for i in p_safe]))
        else:
            stats["neither_possible_safe"] += 1
            outer.exclude(dict(witness, kind="no_possible_safe_winner",
                               possible_top_heads=[i+1 for i in p]))
        c = [i for i in enabled if cert[s, i+1]]
        remaining = [i for i in enabled if not cert[s, i+1]]
        dominance = bool(c) and (not remaining or max(low[i] for i in c) >= max(high[i] for i in remaining) + MARGIN)
        stats["inner_safe_continuation_dominates"] += int(dominance)
        if cert[s, f]:
            if remaining and not dominance:
                inner.upper(threshold - max(high[i] for i in remaining) - MARGIN,
                            dict(witness, kind="sufficient_fixed_over_uncertified_continuations"))
        elif dominance:
            inner.lower(threshold + MARGIN - max(low[i] for i in c),
                        dict(witness, kind="sufficient_certified_continuation_over_fixed"))
        else:
            inner.exclude(dict(witness, kind="no_uniformly_certified_continuation_dominance",
                               certified_heads=[i+1 for i in c], remaining_heads=[i+1 for i in remaining]))
    result = {"outer": outer.record(), "inner": inner.record(), "statistics": stats,
              "restricted_family": "selected row, kappa2, beta box, sufficient local-safe and functional-score family"}
    if outer.empty():
        result.update(status="EXACT_SELECTED_ROW_OUTER_EMPTY", candidate_beta=None)
        return result, possible_top
    selected = inner if not inner.empty() else outer
    if selected.low <= 0 <= selected.high:
        beta = 0.0  # Canonical +0; sign tie concerns distinct numeric values.
    elif selected.low > 0:
        beta = directed(selected.low, True)
    else:
        beta = directed(selected.high, False)
    if not selected.low <= F(beta) <= selected.high:
        result.update(status="SELECTED_INTERVAL_HAS_NO_BINARY64_POINT", candidate_beta=None,
                      chosen_interval=selected.name)
        return result, possible_top
    result.update(status="ONE_REPRESENTED_BIAS_PROPOSED", chosen_interval=selected.name,
                  candidate_beta=beta, beta_f64_le_hex=struct.pack("<d", beta).hex(),
                  beta_exact=str(F(beta)), endpoint_count=1, outcome_triggered_nudges=0)
    return result, possible_top


def verify_actual_point(beta_plan, scores, old_scores, legal, certified, possible,
                        possible_top, chosen_bound, beta_zero_scores):
    n = len(scores)
    new = np.asarray(scores, dtype="<f8")
    old = np.asarray(old_scores, dtype="<f8")
    zero = np.asarray(beta_zero_scores, dtype="<f8")
    assert new.shape == old.shape == zero.shape == (n,6)
    assert np.isfinite(new).all()
    assert new[:, [0,4,5]].tobytes() == zero[:, [0,4,5]].tobytes()
    actions = np.array([choose(s,m) for s,m in zip(new,legal)],dtype="<i8")
    local_cert = np.array([certified[s,a] for s,a in enumerate(actions)],dtype=np.bool_)
    local_possible = np.array([possible[s,a] for s,a in enumerate(actions)],dtype=np.bool_)
    q_bound_ok = True
    q_violation = None
    top_ok = True
    for s in range(n):
        for i in range(3):
            if legal[s,i+1] and abs(F(float(new[s,i+1]))-F(float(old[s,i+1]))) > Q_LIMIT:
                q_bound_ok = False
                if q_violation is None:q_violation={"state_index":s,"action":i+1,"old":float(old[s,i+1]),"new":float(new[s,i+1])}
        if 1 <= actions[s] <= 3 and not possible_top[s,actions[s]-1]:
            top_ok=False
    beta = F(float(beta_plan["candidate_beta"]))
    outer = beta_plan["outer"]
    outer_contains = F(outer["lower_exact"]) <= beta <= F(outer["upper_exact"]) and not outer["empty"]
    inner_claim = beta_plan["chosen_interval"]=="inner_sufficient"
    mathematical_failure = not top_ok or (inner_claim and (not np.all(local_cert) or not q_bound_ok))
    mathematical_failure |= bool(np.all(local_cert) and q_bound_ok and not outer_contains)
    return actions, {"certified_local_safe_winners":int(np.count_nonzero(local_cert)),
                     "possible_local_safe_winners":int(np.count_nonzero(local_possible)),
                     "uncertified_local_safe_winners":int(n-np.count_nonzero(local_cert)),
                     "actual_Q_score_bound_passed":q_bound_ok,"first_Q_score_violation":q_violation,
                     "possible_top_contains_all_actual_continuation_winners":top_ok,
                     "inner_safety_claim":inner_claim,"outer_contains_actual_beta":outer_contains,
                     "mathematical_consistency_failure":bool(mathematical_failure),
                     "selected_row_influence_bound":chosen_bound,
                     "ordinary_outer_candidate_may_require_full_compensated_value_check":not inner_claim}

