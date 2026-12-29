"""Complete decoder VJP with frozen physics; no surrogate or detached token law."""
import math
import numpy as np
from hq_dependencies import ETA, Ledger, driver, terminal
from hq_objective import check

OBJECTIVES = ("external_ce", "ndu")
OMISSIONS = ("complete", "omit_token", "omit_image", "omit_implicit")


def pullback(value, kind, ledger, *, omission="complete"):
    check(value)
    if (kind not in OBJECTIVES or type(ledger) is not Ledger or omission not in OMISSIONS
            or (omission == "omit_implicit"
                and (kind != "ndu" or value.generation.cache.mode != "query"))):
        raise ValueError("The objective, retained ledger or omission contract differs")
    cache = value.generation.cache
    n, count = len(cache.parent.observed), len(value.leaves)
    if cache.mode == "static":
        credit = value.external_weights[:, None]
    elif kind == "external_ce":
        credit = value.external_weights[:, None] * value.event_weights
    elif omission == "omit_implicit":
        credit = value.ndu_weights[:, None] * cache.observation.probabilities
    else:
        credit = np.empty((n, count))
        for row, step in enumerate(value.steps):
            local = ledger.call("implicit_reverse", str(row),
                                lambda row=row, step=step: driver.pullback(step, float(value.ndu_weights[row])))
            credit[row] = local["children"]
    output_bars = []
    for event, leaf in enumerate(value.leaves):
        output_bar, belief_bar, input_bar = ledger.call("terminal_reverse", str(event),
            lambda event=event, leaf=leaf: terminal.pullback(leaf, credit[:, event]))
        # These returned bars are retained before the deliberate qualification deletion.
        output_bar = output_bar.copy()
        if omission == "omit_token":
            output_bar[:, :10] = 0
        if omission == "omit_image":
            output_bar[:, 10:] = 0
        output_bars.append(output_bar)
    def project():
        weight, bias = np.zeros((8, 42)), np.zeros(42)
        for feature, bar in zip(cache.features, output_bars):
            weight += feature.T @ bar
            bias += bar.sum(axis=0)
        return {"weight": weight, "bias": bias}
    result = ledger.call("head_reverse", "projection", project)
    ledger.sink.arrays("returned_head_gradient", {**result, "terminal_utility_credit": credit})
    if not all(np.isfinite(x).all() for x in result.values()):
        raise FloatingPointError("A complete head VJP is nonfinite")
    return result


def mixture(baseline, query, probability, kind):
    """Mathematical 19/37 constant action lottery; not a free learned gate."""
    check(baseline); check(query)
    if (type(probability) is not float or not math.isfinite(probability)
            or not 0 <= probability <= 1 or kind not in OBJECTIVES
            or baseline.generation.head.kind != "baseline"
            or query.generation.cache.mode != "query"
            or query.generation.cache.anchor is not baseline.generation.cache.anchor
            or not np.array_equal(query.generation.cache.parent.observed,
                                  baseline.generation.cache.parent.observed)
            or query.support is not baseline.support):
        raise ValueError("The fixed baseline, shared contexts and action probability are required")
    b = baseline.external_value
    v = query.external_value if kind == "external_ce" else query.ndu_value
    scores = np.array([-ETA * b, -ETA * v])
    peak = float(scores.max())
    moments = np.exp(scores - peak)
    total = (1 - probability) * moments[0] + probability * moments[1]
    value = -(peak + np.log(total)) / ETA
    query_credit = probability * moments[1] / total
    probability_bar = -(moments[1] - moments[0]) / (ETA * total)
    return float(value), float(query_credit), float(probability_bar)
