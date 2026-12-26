"""One target-free parent16, shared by the real stop head and query children."""
from dataclasses import dataclass
from fractions import Fraction
import math
import numpy as np
from optional_dependencies import (FrozenPrior, Ledger, MISSING, SHAPES, TICKS,
    digest, frozen, observed_input, parameters, q, terminal)

PROFILE = "hepta.full400.optional-query.g1.v1.eta4.cap40"


def normalized_prior(prior):
    rows = []
    for row in prior:
        exact = tuple(Fraction(float(x)) for x in row)
        total = sum(exact)
        rows.append([float(x/total) for x in exact])
    return frozen(np.asarray(rows), prior.shape, "common normalized prior", 1.)


def prior_normalization_pullback(prior, normalized, cotangent):
    result = np.empty_like(prior)
    for row in range(len(prior)):
        center = math.fsum(float(normalized[row, j])*float(cotangent[row, j]) for j in range(3))
        result[row] = (cotangent[row]-center)/math.fsum(float(x) for x in prior[row])
    return result


@dataclass(frozen=True)
class Parent:
    owner: object
    request_id: str
    parameters: object
    observed: np.ndarray
    mean: np.ndarray
    prior_model: FrozenPrior
    encoder_raw: np.ndarray
    encoded: np.ndarray
    prior_raw: np.ndarray
    prior: np.ndarray
    normalized_prior: np.ndarray
    initial: object
    trace: object
    features: np.ndarray
    decision_features: np.ndarray
    seal: str = ""
    profile: str = PROFILE


def fingerprint(parent):
    entries = list(parent.parameters.items())
    entries += [(name, getattr(parent, name)) for name in ("observed", "mean", "encoder_raw",
        "encoded", "prior_raw", "prior", "normalized_prior", "features", "decision_features")]
    entries += [("prior_weight", parent.prior_model.weight), ("prior_bias", parent.prior_model.bias),
        ("initial", parent.initial.flat()), ("trace_parameters", parent.trace.parameters),
        ("trace_inputs", parent.trace.inputs), ("trace_initial", parent.trace.initial.flat())]
    for index, tick in enumerate(parent.trace.steps):
        entries.append((str(index)+"state", tick.state.flat()))
        entries.extend((str(index)+name, getattr(tick, name)) for name in (
            "observations", "drive", "target", "velocity", "events"))
    return digest(PROFILE+parent.request_id+parent.prior_model.identity, entries)


def check(parent):
    if type(parent) is not Parent or parent.profile != PROFILE or fingerprint(parent) != parent.seal:
        raise ValueError("The retained parent, request or full400 trace differs")


def prepare(values, observed, mean, prior_model, *, request_id, ledger):
    p, observed = parameters(values), observed_input(observed)
    mean = frozen(mean, (64,), "visible normalizer", 1.)
    if (np.any(mean < 0) or np.any(mean[MISSING] != 0)
            or type(prior_model) is not FrozenPrior or type(ledger) is not Ledger):
        raise ValueError("The target-free prior, normalizer or explicit ledger differs")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 64:
        raise ValueError("Invalid request identity")
    if np.any(np.abs(p["head_w"]) > 1.) or np.any(np.abs(p["head_b"]) > 2.):
        raise ValueError("The qualified terminal logit bounds are required")
    raw = ledger.call("encoder", "parent", lambda: (observed-mean) @ p["encoder_w"]+p["encoder_b"])
    encoded = np.tanh(raw)
    prior_raw = observed @ prior_model.weight+prior_model.bias
    prior = ledger.call("prior_law", "parent", lambda: terminal.softmax(prior_raw))
    normalized = normalized_prior(prior)
    initial = ledger.call("initial_state", "parent", lambda: q.initial_state(p["body"], encoded, p["adapter"]))
    trace = ledger.segment(p["body"], encoded, initial, TICKS, "parent")
    features = 2*(trace.state(TICKS).boundary-q.LOW)/q.SPAN-1
    # These are historical PRE-GATE features; live remaining budget is separate.
    context = np.broadcast_to([.5, 23/40], (len(observed), 2))
    decision = np.concatenate((features, encoded, context), axis=1)
    ledger.sink.arrays("parent_return", {"encoder_raw": raw, "encoded": encoded, "prior": prior,
        "normalized_prior": normalized, "features": features, "decision_features": decision,
        "state": trace.state(TICKS).flat()})
    result = Parent(object(), request_id, p, observed, mean, prior_model, raw, encoded,
        prior_raw, prior, normalized, initial, trace, features, decision)
    object.__setattr__(result, "seal", fingerprint(result))
    return result


def stop_head(parent, ledger):
    check(parent)
    if type(ledger) is not Ledger:
        raise ValueError("The explicit head ledger is required")
    return ledger.call("head", "stop", lambda: parent.features @ parent.parameters["head_w"]
                       +parent.parameters["head_b"])

