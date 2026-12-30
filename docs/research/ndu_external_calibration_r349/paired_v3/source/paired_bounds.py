"""Exact saved-evidence algebra; no root, sampling, or scientific imports."""
from fractions import Fraction as F
import time

STATES = ("after.0.0", "after.0.1", "after.1.0", "after.1.1", "root.0", "root.1")
ACTIONS = ("cheap", "balanced", "quality")
KINDS = ("candidate", "baseline")
ROOTS = STATES[-2:]
SCALE = 1 << 160
DMIN, DMAX, BETA, CONTRACT = F(7, 4), F(2), F(1, 4), F(4, 7)
STOP = dict(zip(STATES, (F(-3, 8), F(-4, 8), F(-4, 8), F(-5, 8),
                        F(-5, 8), F(-6, 8))))


class BoundInconsistency(ValueError):
    """An empty derived conditional set is retained, never repaired."""


class Meter:
    def __init__(self):
        self.started = time.monotonic()
        self.operations = 0
        self.max_retained_bits = 0
        self.labels = {}

    def hit(self, label, *values, units=1):
        self.operations += units
        self.labels[label] = self.labels.get(label, 0) + units
        if self.operations > 2_000_000 or time.monotonic() - self.started > 45:
            raise RuntimeError("fixed postprocess work/time cap")
        for value in values:
            if isinstance(value, F):
                bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            elif type(value) is int:
                bits = abs(value).bit_length()
            else:
                raise TypeError("meter accepts retained exact values only")
            self.max_retained_bits = max(self.max_retained_bits, bits)
            if bits > 4096:
                raise RuntimeError("retained exact-number bit cap")

    def record(self):
        return {"operations": self.operations, "max_retained_bits": self.max_retained_bits,
                "labels": dict(self.labels), "elapsed_seconds": time.monotonic() - self.started,
                "scope": "logical checkpoints/raw indices; not CPU instructions or GCD internals"}


def integer(text):
    if type(text) is not str or len(text) > 1235:
        raise ValueError("bounded original integer text required")
    if not text or (text[0] == "-" and not text[1:].isdigit()) or (
            text[0] != "-" and not text.isdigit()):
        raise ValueError("decimal integer syntax")
    value = int(text)
    if abs(value).bit_length() > 4096:
        raise ValueError("integer input bit cap")
    return value


def rational(row):
    if type(row) is not dict or set(row) != {"numerator", "denominator"}:
        raise ValueError("original rational wire")
    n, d = integer(row["numerator"]), integer(row["denominator"])
    if d <= 0:
        raise ValueError("positive denominator")
    return F(n, d)


def interval(row):
    if row.get("denominator_power_of_two") != 160:
        raise ValueError("original P160 wire")
    lo, hi = F(integer(row["lower_integer"]), SCALE), F(integer(row["upper_integer"]), SCALE)
    if lo > hi:
        raise ValueError("ordered original interval")
    return lo, hi


def wire(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(v) for v in value]
    return value


def meet(rows):
    lo, hi = max(x[0] for x in rows), min(x[1] for x in rows)
    if lo > hi:
        raise BoundInconsistency("empty interval intersection")
    return lo, hi


def plus(a, b):
    return a[0] + b[0], a[1] + b[1]


def minus(a, b):
    return a[0] - b[1], a[1] - b[0]


def inverse_slope(pair):
    lo, hi = pair
    return lo / (DMAX if lo >= 0 else DMIN), hi / (DMIN if hi >= 0 else DMAX)


def affine_probability(values, observed):
    """All p for observed mean = values[1] + p*(values[0]-values[1])."""
    base, delta = values[1], values[0] - values[1]
    allowed = meet((observed, (min(values), max(values))))
    if delta == 0:
        if not allowed[0] <= base <= allowed[1]:
            raise BoundInconsistency("constant-moment constraint")
        return F(0), F(1)
    ends = ((allowed[0] - base) / delta, (allowed[1] - base) / delta)
    return meet(((F(0), F(1)), (min(ends), max(ends))))


def probability_box(state, action, critics, moments, meter):
    children = ("after." + state[-1] + ".0", "after." + state[-1] + ".1")
    boxes, provenance = [(F(0), F(1))], []
    for kind in KINDS:
        values = tuple(critics[kind][s] for s in children)
        row = moments[(state, action, kind)]
        mean, em = rational(row["mean"]), rational(row["mean_error"])
        second = rational(row["exact_sum_squares"]) / row["n"]
        e2 = min(F(1), rational(row["radius"]))
        one = affine_probability(values, (mean - em, mean + em))
        two = affine_probability(tuple(v * v for v in values), (second - e2, second + e2))
        boxes.extend((one, two))
        provenance.append({"critic": kind, "mean_constraint": one, "second_constraint": two})
        meter.hit("probability_constraint", *one, *two)
    result = meet(boxes)
    return result, {"probability_interval": result, "constraints": provenance,
                    "true_counts_used": False, "new_concentration_event": False}


def propagate(differences, ranges, pbox, meter):
    """L5/L9 plus normalized weight projection; retain all original bounds."""
    if len(differences) != 2 or len(ranges) != 2:
        raise ValueError("fixed two-successor scope")
    radius = max(v[1] for v in ranges) - min(v[0] for v in ranges)
    if not 0 <= radius <= 1 or BETA * radius > 1:
        raise ValueError("whole-support monotonicity range")
    small, large = 1 - BETA * radius, 1 + BETA * radius
    lows = [v[0] * (small if v[0] >= 0 else large) for v in differences]
    highs = [v[1] * (large if v[1] >= 0 else small) for v in differences]
    lower = min(p * lows[0] + (1 - p) * lows[1] for p in pbox)
    upper = max(p * highs[0] + (1 - p) * highs[1] for p in pbox)
    weighted = inverse_slope((lower, upper))
    extreme = inverse_slope((min(x[0] for x in differences), max(x[1] for x in differences)))
    original = meet((weighted, extreme))
    meter.hit("signed_child_propagation", radius, *weighted, *extreme, *original)
    p_low, p_high = pbox
    if not 0 <= p_low <= p_high <= 1:
        raise ValueError("ordered probability interval")
    weights = (max(small * p_low, 1 - large + large * p_low),
               min(large * p_high, 1 - small + small * p_high))
    if not 0 <= weights[0] <= weights[1] <= 1:
        raise ValueError("normalized weight projection domain")
    normalized_risk = (
        min(w * differences[0][0] + (1 - w) * differences[1][0] for w in weights),
        max(w * differences[0][1] + (1 - w) * differences[1][1] for w in weights))
    normalized = inverse_slope(normalized_risk)
    dominance = {
        "lower_not_below_weighted": normalized[0] >= weighted[0],
        "upper_not_above_weighted": normalized[1] <= weighted[1],
        "lower_not_below_extreme": normalized[0] >= extreme[0],
        "upper_not_above_extreme": normalized[1] <= extreme[1],
        "lower_not_below_original": normalized[0] >= original[0],
        "upper_not_above_original": normalized[1] <= original[1]}
    if not all(dominance.values()):
        raise ValueError("normalized projection algebraic dominance")
    result = meet((original, normalized))
    dominance["strictly_narrower"] = normalized[0] > original[0] or normalized[1] < original[1]
    dominance["returned_equals_normalized"] = result == normalized
    meter.hit("normalized_weight_projection", *weights, *normalized_risk, *normalized, *result)
    return result, {"full_support_range": radius, "probability": pbox,
                    "weighted": weighted, "extreme": extreme, "original_intersection": original,
                    "normalized_weight0": weights, "normalized_risk": normalized_risk,
                    "normalized": normalized, "dominance": dominance,
                    "projection_scope": "normalized relaxation, not all reachable NDU weights"}


def analyze(frame, critics, action_bounds, moments, meter):
    """All four saved menus remain fixed; never choose an action here."""
    policies = {kind: frame[kind + "_policy"] for kind in KINDS}
    for policy in policies.values():
        if set(policy) != set(STATES) or any(a not in ACTIONS + ("STOP",) for a in policy.values()):
            raise ValueError("complete original legal policy")

    def action_interval(kind, state, action):
        return (STOP[state], STOP[state]) if action == "STOP" else action_bounds[kind][state][action]

    radii = {}
    for policy_kind in KINDS:
        for anchor in KINDS:
            residual = max(max(abs(v - critics[anchor][s]) for v in
                               action_interval(anchor, s, policies[policy_kind][s])) for s in STATES)
            radii[(policy_kind, anchor)] = residual / (1 - CONTRACT)
            meter.hit("same_policy_global_residual", residual, radii[(policy_kind, anchor)])
        if radii[(policy_kind, policy_kind)] != rational(
                frame[policy_kind + "_bounds"]["selected_policy_value_error"]):
            raise ValueError("original C9 exact join")

    pboxes, probability_records = {}, {}
    for state in ROOTS:
        for action in ACTIONS:
            pboxes[(state, action)], record = probability_box(state, action, critics, moments, meter)
            probability_records[state + "/" + action] = record
    values = {kind: {} for kind in KINDS}
    value_records, differences, difference_records = {}, {}, {}

    def correction(policy_kind, anchor, state, action):
        if state not in ROOTS or action == "STOP":
            return (F(0), F(0)), {"terminal_or_STOP": True}
        children = ("after." + state[-1] + ".0", "after." + state[-1] + ".1")
        diffs, ranges = [], []
        for child in children:
            v, g = values[policy_kind][child], critics[anchor][child]
            diffs.append((v[0] - g, v[1] - g))
            ranges.append((min(v[0], g), max(v[1], g)))
        return propagate(diffs, ranges, pboxes[(state, action)], meter)

    for state in STATES:
        for kind in KINDS:
            action = policies[kind][state]
            rows, records = [(F(-1), F(0))], []
            for anchor in KINDS:
                original = action_interval(anchor, state, action)
                shift, detail = correction(kind, anchor, state, action)
                local = plus(original, shift)
                g, radius = critics[anchor][state], radii[(kind, anchor)]
                global_c9 = (g - radius, g + radius)
                rows.extend((local, global_c9))
                records.append({"anchor": anchor, "original_Qg": original, "shift": shift,
                                "local": local, "C9": global_c9, "propagation": detail})
            values[kind][state] = meet(rows)
            value_records[kind + "/" + state] = {
                "action": action, "value": values[kind][state], "anchors": records}
            meter.hit("finite_policy_state", *values[kind][state])
        independent = minus(values["candidate"][state], values["baseline"][state])
        rows, details = [independent, (F(-1), F(1))], []
        ac, ab = policies["candidate"][state], policies["baseline"][state]
        if ac == ab:
            if state not in ROOTS or ac == "STOP":
                rows.append((F(0), F(0)))
                details.append({"exact_same_terminal_action": True})
            else:
                children = ("after." + state[-1] + ".0", "after." + state[-1] + ".1")
                ranges = [(min(values["candidate"][s][0], values["baseline"][s][0]),
                           max(values["candidate"][s][1], values["baseline"][s][1])) for s in children]
                pair, detail = propagate([differences[s] for s in children], ranges,
                                         pboxes[(state, ac)], meter)
                rows.append(pair)
                details.append({"same_action_child_difference": pair, "propagation": detail})
        else:
            for anchor in KINDS:
                immediate = minus(action_interval(anchor, state, ac), action_interval(anchor, state, ab))
                pc, dc = correction("candidate", anchor, state, ac)
                pb, db = correction("baseline", anchor, state, ab)
                pair = plus(immediate, minus(pc, pb))
                rows.append(pair)
                details.append({"anchor": anchor, "immediate_gap": immediate,
                                "candidate_shift": dc, "baseline_shift": db, "pair": pair})
        differences[state] = meet(rows)
        difference_records[state] = {"difference": differences[state],
                                     "independent_value_difference": independent, "details": details}
        meter.hit("paired_state", *differences[state])
    roots = {}
    for state in ROOTS:
        old = rational(frame["root_comparisons"][state]["c10_lower"])
        expected = (critics["candidate"][state] - radii[("candidate", "candidate")]
                    - critics["baseline"][state] - radii[("baseline", "baseline")])
        if old != expected:
            raise ValueError("original C10 exact join")
        local = minus(values["candidate"][state], values["baseline"][state])[0]
        paired = differences[state][0]
        combined = max(old, local, paired)
        roots[state] = {"old_C10": old, "local_lower": local, "paired_lower": paired,
                        "combined_lower": combined, "not_below_old_C10": combined >= old,
                        "strictly_positive": combined > 0, "adopt": False}
        meter.hit("root_comparison", old, local, paired, combined)
    return {"seed": frame["seed"], "n": frame["n"], "policies": policies,
            "probability_sets": probability_records, "values": value_records,
            "paired_differences": difference_records, "roots": roots,
            "method_status": "new post-observation consequence of old simultaneous event",
            "new_event_or_true_law_counts_used": False, "new_actor_residual_transfer": False}
