"""Fixed-direction top-1 preservation interval, using binary64 diagnostics.

The direction has shape (features, len(writable_classes)); its columns follow
that exact class order. Every other vocabulary column is zero. Epsilon and
tau are fixed per-row budgets valid for *all* alpha in [0, 1]. This function
cannot verify that caller assumption or certify floating-point forward error.
It neither chooses an optimal alpha nor evaluates a model or a CE objective.
"""

import math

import numpy as np


class PreservationRejection(ValueError):
    """Invalid input or unresolved numerical arithmetic, not a quality result."""

    def __init__(self, message, diagnostics=None):
        super().__init__(message)
        self.diagnostics = diagnostics or {}


def _finite_array(value, name):
    try:
        raw = np.asarray(value)
        if raw.dtype.kind not in "fiu":
            raise PreservationRejection(f"{name}: expected real numeric values")
        with np.errstate(over="raise", invalid="raise"):
            out = raw.astype(np.float64, copy=False)
    except (TypeError, ValueError, FloatingPointError, OverflowError) as exc:
        if isinstance(exc, PreservationRejection):
            raise
        raise PreservationRejection(f"{name}: invalid numeric array") from exc
    if not np.isfinite(out).all():
        raise PreservationRejection(f"{name}: nonfinite value")
    return out


def _budget(value, name, rows, positive):
    out = _finite_array(value, name)
    if out.ndim == 0:
        out = np.full(rows, float(out))
    elif out.shape != (rows,):
        raise PreservationRejection(f"{name}: expected scalar or one value per row")
    if np.any(out <= 0 if positive else out < 0):
        required = "positive" if positive else "nonnegative"
        raise PreservationRejection(f"{name}: must be {required}")
    return out


def _finite_sum(terms, what):
    try:
        value = math.fsum(terms)
    except (ValueError, OverflowError) as exc:
        raise PreservationRejection(f"nonfinite {what}") from exc
    if not math.isfinite(value):
        raise PreservationRejection(f"nonfinite {what}")
    return value


def preservation_interval(hidden, parent_logits, writable_classes, direction,
                          epsilon, tau):
    """Intersect h_i(delta_j-delta_c)*alpha <= margin_ij-2*eps_i-tau_i.

    Return a closed numeric interval or None, active endpoint constraints,
    infeasibility witnesses, and explicitly non-certified diagnostic scope.
    Parent ties after binary64 conversion are rejected (no tie-breaking policy
    is invented). Ties among losing classes are allowed. Bounds may move a few
    binary64 steps inward when their recomputed slack is negative; this is a
    numerical diagnostic safeguard, not a certified enclosure of real inputs.
    No near-zero coefficient or negative budget is discarded by a tolerance.
    """
    h = _finite_array(hidden, "hidden")
    z = _finite_array(parent_logits, "parent_logits")
    delta = _finite_array(direction, "direction")
    if h.ndim != 2 or not all(h.shape):
        raise PreservationRejection("hidden: expected nonempty rows and features")
    rows, features = h.shape
    if z.ndim != 2 or z.shape[0] != rows or z.shape[1] == 0:
        raise PreservationRejection("parent_logits: incompatible rows or empty vocabulary")
    vocabulary = z.shape[1]
    try:
        classes = np.asarray(writable_classes)
    except (TypeError, ValueError) as exc:
        raise PreservationRejection("writable_classes: invalid array") from exc
    if classes.ndim != 1 or (classes.size and classes.dtype.kind not in "iu"):
        raise PreservationRejection("writable_classes: expected integer vector")
    if classes.size and (np.any(classes < 0) or np.any(classes >= vocabulary)):
        raise PreservationRejection("writable_classes: index outside vocabulary")
    classes = classes.astype(np.int64)
    if len(np.unique(classes)) != len(classes):
        raise PreservationRejection("writable_classes: duplicate index")
    if delta.shape != (features, len(classes)):
        raise PreservationRejection("direction: expected (features, writable classes)")
    eps = _budget(epsilon, "epsilon", rows, positive=False)
    margins_required = _budget(tau, "tau", rows, positive=True)
    winners = np.argmax(z, axis=1)
    ties = [i for i in range(rows) if np.count_nonzero(z[i] == z[i, winners[i]]) != 1]
    if ties:
        raise PreservationRejection("parent winner is not unique", {"tie_rows": ties})
    try:
        with np.errstate(over="raise", invalid="raise"):
            shifts = h @ delta
    except (FloatingPointError, ValueError) as exc:
        raise PreservationRejection("nonfinite or invalid direction product") from exc
    if not np.isfinite(shifts).all():
        raise PreservationRejection("nonfinite direction product")

    positions = {int(c): j for j, c in enumerate(classes)}
    writable = np.zeros(vocabulary, dtype=bool)
    writable[classes] = True
    outside = np.flatnonzero(~writable)
    constraints = []
    for row in range(rows):
        winner = int(winners[row])
        winner_shift = float(shifts[row, positions[winner]]) if winner in positions else 0.0
        competitors = [(int(c), "writable", 1) for c in classes if c != winner]
        nonwritable = outside[outside != winner]
        if len(nonwritable):
            representative = int(nonwritable[np.argmax(z[row, nonwritable])])
            competitors.append((representative, "nonwritable_max", len(nonwritable)))
        for competitor, kind, represented in competitors:
            other_shift = float(shifts[row, positions[competitor]]) if competitor in positions else 0.0
            a = _finite_sum([other_shift, -winner_shift], "slope")
            difference_terms = [float(z[row, winner]), -float(z[row, competitor])]
            margin = _finite_sum(difference_terms, "parent margin")
            if margin <= 0:
                raise PreservationRejection("nonpositive computed parent margin")
            terms = difference_terms + [-float(eps[row]), -float(eps[row]), -float(margins_required[row])]
            b = _finite_sum(terms, "margin budget")
            constraints.append({
                "row": row, "winner": winner, "competitor": competitor,
                "kind": kind, "represented_competitors": int(represented),
                "slope": a, "budget": b, "parent_margin": margin,
                "_terms": terms,
            })

    def public(record):
        return {key: value for key, value in record.items() if key != "_terms"}

    def slack(record, alpha):
        return _finite_sum(record["_terms"] + [-record["slope"] * alpha], "endpoint slack")

    lower, upper = 0.0, 1.0
    active_lower = [{"kind": "domain", "bound": lower}]
    active_upper = [{"kind": "domain", "bound": upper}]
    tight_constants, impossible = [], []
    inward_adjustments = 0
    for record in constraints:
        a, b = record["slope"], record["budget"]
        if a == 0:
            if b < 0:
                impossible.append(dict(public(record), reason="zero_slope_negative_budget"))
            elif b == 0:
                tight_constants.append(public(record))
            continue
        if (a > 0 and b < 0) or (a < 0 and b < a):
            impossible.append(dict(public(record), reason="no_point_in_domain"))
            continue
        if (a > 0 and b > a) or (a < 0 and b > 0):
            continue
        # At this point b/a lies in [0, 1]; no large/overflowing quotient is needed.
        bound = b / a
        if not math.isfinite(bound) or not 0 <= bound <= 1:
            raise PreservationRejection("unrepresentable interval bound", public(record))
        adjusted = 0
        while slack(record, bound) < 0:
            toward = 0.0 if a > 0 else 1.0
            next_bound = math.nextafter(bound, toward)
            if next_bound == bound:
                impossible.append(dict(public(record), reason="no_representable_domain_endpoint"))
                break
            if adjusted == 4:
                raise PreservationRejection("numerical boundary unresolved", public(record))
            bound = next_bound
            adjusted += 1
        else:
            inward_adjustments += adjusted
            witness = dict(public(record), bound=float(bound), inward_steps=adjusted)
            if a > 0:
                if bound < upper:
                    upper, active_upper = bound, [witness]
                elif bound == upper:
                    active_upper.append(witness)
            else:
                if bound > lower:
                    lower, active_lower = bound, [witness]
                elif bound == lower:
                    active_lower.append(witness)

    feasible = not impossible and lower <= upper
    endpoint_slack = None
    if feasible and constraints:
        endpoint_slack = {
            "lower": min(slack(record, lower) for record in constraints),
            "upper": min(slack(record, upper) for record in constraints),
        }
        if min(endpoint_slack.values()) < 0:
            raise PreservationRejection("recomputed endpoint slack is negative", endpoint_slack)
    return {
        "schema": "hepta.pft.preservation-interval.v1",
        "scope": "floating-point diagnostic",
        "rounding_certified": False,
        "new_quality_claim": False,
        "error_budget_contract": "caller supplies fixed per-row budgets for every alpha in [0,1]",
        "feasible": bool(feasible),
        "interval": [float(lower), float(upper)] if feasible else None,
        "intersection_bounds": {"lower": float(lower), "upper": float(upper)},
        "active_constraints": {
            "lower": active_lower, "upper": active_upper,
            "constant_tight": tight_constants,
        },
        "infeasibility_witnesses": impossible,
        "infeasibility_reason": ("constraint_excludes_domain" if impossible else
                                 "incompatible_bounds" if lower > upper else None),
        "endpoint_minimum_slack": endpoint_slack,
        "inward_bound_adjustments": inward_adjustments,
        "parent_winners": [int(c) for c in winners],
        "full_constraint_count": rows * (vocabulary - 1),
        "compressed_constraint_count": len(constraints),
        "nonwritable_group_count": sum(c["kind"] == "nonwritable_max" for c in constraints),
    }
