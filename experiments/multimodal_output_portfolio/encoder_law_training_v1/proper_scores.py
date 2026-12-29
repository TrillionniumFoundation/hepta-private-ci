"""SOURCE_ONLY proper-score interface for externally observed events.

The caller must bind the prediction before reading the event and define the
public history/action and sampling weights. No NDU reward is optimized here.
"""
import math

MAX_ATOMS = 1024


def _row(values):
    if not isinstance(values, tuple) or not 2 <= len(values) <= MAX_ATOMS:
        raise ValueError("an explicit tuple of 2..1024 scalars is required")
    if any(isinstance(x, bool) or not isinstance(x, (float, int)) for x in values):
        raise TypeError("real scalar inputs required")
    row = tuple(float(x) for x in values)
    if not all(math.isfinite(x) for x in row):
        raise ValueError("finite inputs required")
    return row


def _event(event_index, n):
    if type(event_index) is not int or not 0 <= event_index < n:
        raise ValueError("integer event index within the declared support required")


def log_score(logits, observed_event):
    """Observed categorical NLL and logits partial q-one_hot(event)."""
    row = _row(logits)
    _event(observed_event, len(row))
    peak = max(row)
    shifted = tuple(x-peak for x in row)
    if not all(math.isfinite(x) for x in shifted):
        raise ArithmeticError("nonfinite shifted logits")
    weights = tuple(math.exp(x) for x in shifted)
    mass = math.fsum(weights)
    log_mass = math.log(mass)
    probabilities = tuple(x/mass for x in weights)
    loss = log_mass-shifted[observed_event]
    partial = tuple(p-(1.0 if j == observed_event else 0.0)
                    for j, p in enumerate(probabilities))
    if not math.isfinite(loss):
        raise ArithmeticError("nonfinite log score")
    return {"loss": loss, "probabilities": probabilities,
            "logits_partial": partial,
            "semantics": "observed proper score, not predicted NDU ascent",
            "numerical_error_certificate": False}


def brier_score(probabilities, observed_event):
    """Vector Brier loss; probability partial is a simplex-tangent representative."""
    row = _row(probabilities)
    _event(observed_event, len(row))
    if any(x < 0 or x > 1 for x in row) or abs(math.fsum(row)-1.0) > 1e-12:
        raise ValueError("observed simplex mass required; never renormalized")
    differences = tuple(p-(1.0 if j == observed_event else 0.0)
                        for j, p in enumerate(row))
    return {"loss": math.fsum(x*x for x in differences),
            "probability_tangent_partial": tuple(2.0*x for x in differences),
            "observed_law_mass": math.fsum(row),
            "semantics": "observed proper score, not predicted NDU ascent",
            "numerical_error_certificate": False}
