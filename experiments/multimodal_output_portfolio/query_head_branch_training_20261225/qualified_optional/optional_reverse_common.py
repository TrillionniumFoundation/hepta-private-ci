"""Shared single parent/initial reverse and the real static-stop pullback."""
import numpy as np
from optional_dependencies import Ledger, MISSING, SHAPES, TICKS, q, terminal
from observation_adjoint import reverse_segment
import optional_parent as parent_api


def blank(parent):
    return ({name: np.zeros(shape) for name, shape in SHAPES.items()},
            np.zeros_like(parent.observed), np.zeros_like(parent.encoded),
            q.zero_cotangent(parent.trace.state(TICKS)))


def head_pullback(parent, features, output_bar, bars, state_bar):
    bars["head_w"] += features.T @ output_bar
    bars["head_b"] += output_bar.sum(axis=0)
    state_bar.boundary += (output_bar @ parent.parameters["head_w"].T)*2/q.SPAN


def finish(parent, bars, input_bar, encoded_bar, parent_bar, raw_prior_bar, ledger):
    p = parent.parameters
    prior_logit = parent.prior*(raw_prior_bar-(parent.prior*raw_prior_bar).sum(axis=1, keepdims=True))
    input_bar += prior_logit @ parent.prior_model.weight.T
    body, held, initial_bar = reverse_segment(parent.trace, parent_bar, ledger, "parent")
    bars["body"] += body
    encoded_bar += held.sum(axis=0)
    initial = ledger.call("initial_reverse", "parent", lambda: q.initial_pullback(
        p["body"], parent.encoded, p["adapter"], parent.initial, initial_bar))
    bars["body"] += initial[0]
    encoded_bar += initial[1]
    bars["adapter"] += initial[2]
    raw = encoded_bar*4*q.sigmoid_derivative(2*parent.encoder_raw)
    bars["encoder_w"] += (parent.observed-parent.mean).T @ raw
    bars["encoder_b"] += raw.sum(axis=0)
    input_bar += raw @ p["encoder_w"].T
    input_bar[:, MISSING] = 0
    ledger.sink.arrays("shared_reverse_return", {**bars, "observed": input_bar,
        "parent_state": parent_bar.flat(), "initial_state": initial_bar.flat()})
    if not all(np.isfinite(a).all() for a in (*bars.values(), input_bar)):
        raise FloatingPointError("Nonfinite shared parent/initial cotangent")
    return bars, input_bar


def _static_stop_pullback(parent, leaf, utility_credit, ledger):
    """Positive terminal CE cotangent; a fixed baseline still has an input VJP."""
    parent_api.check(parent)
    if (type(ledger) is not Ledger or type(leaf) is not terminal.TerminalTape
            or not np.array_equal(leaf.prior, parent.normalized_prior)):
        raise ValueError("The static terminal must bind the exact prepared parent")
    credit = np.asarray(utility_credit)
    if credit.dtype != np.float64 or credit.shape != leaf.value.shape or not np.isfinite(credit).all():
        raise ValueError("Finite signed utility credit required before reverse computation")
    bars, input_bar, encoded_bar, parent_bar = blank(parent)
    output, belief, copied = ledger.call("terminal_reverse", "static_stop",
                                        lambda: terminal.pullback(leaf, credit))
    head_pullback(parent, parent.features, output, bars, parent_bar)
    input_bar += copied
    prior = parent_api.prior_normalization_pullback(parent.prior, parent.normalized_prior, belief)
    return finish(parent, bars, input_bar, encoded_bar, parent_bar, prior, ledger)

