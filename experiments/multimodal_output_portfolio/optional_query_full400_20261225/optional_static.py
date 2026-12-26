"""Genuine stop19 bypass: one parent16, one head, no gate/channel/child/H."""
from dataclasses import dataclass
import numpy as np
from optional_dependencies import Ledger, PRICE, ScoreSupport, digest, terminal
from observation_objective import pooled
import optional_parent as parent_api
from optional_reverse_common import _static_stop_pullback


@dataclass(frozen=True)
class StaticStop:
    parent: parent_api.Parent
    owner: object
    parent_trace: object
    outputs: np.ndarray
    leaf: object
    value: float
    root_weights: np.ndarray
    seal: str = ""


def fingerprint(result):
    entries = [("outputs", result.outputs), ("weights", result.root_weights)]
    entries += [(name, getattr(result.leaf, name)) for name in ("outputs", "image", "probabilities",
        "prior", "difference", "conditional", "component", "log_moment", "posterior", "value")]
    entries.append(("support", result.leaf.support.missing_images))
    return digest("optional400.static"+result.parent.seal
        +repr((result.value, result.leaf.support.identity, result.leaf.labels)), entries)


def check(result):
    if type(result) is not StaticStop:
        raise ValueError("The exact retained static bypass is required")
    parent_api.check(result.parent)
    if (fingerprint(result) != result.seal
            or result.owner is not result.parent.owner or result.parent_trace is not result.parent.trace
            or not np.array_equal(result.outputs, result.leaf.outputs)
            or not np.array_equal(result.leaf.prior, result.parent.normalized_prior)):
        raise ValueError("The retained static terminal differs")


def evaluate(values, observed, mean, prior_model, support, *, request_id, ledger):
    if type(support) is not ScoreSupport or type(ledger) is not Ledger:
        raise ValueError("The offline support and ledger are required before physics")
    parent = parent_api.prepare(values, observed, mean, prior_model, request_id=request_id, ledger=ledger)
    outputs = parent_api.stop_head(parent, ledger)
    leaf = ledger.call("terminal", "static_stop", lambda: terminal.terminal(outputs,
        parent.observed, parent.normalized_prior, support))
    value, weights = pooled(leaf.value-19*PRICE)
    result = StaticStop(parent, parent.owner, parent.trace, outputs, leaf, float(value), weights)
    object.__setattr__(result, "seal", fingerprint(result))
    check(result)
    ledger.sink.arrays("static_stop_return", {"outputs": outputs, "root_weights": weights,
        "value": np.array([value]), "path_work": np.full(len(observed), 19)})
    return result


def pullback(result, ledger):
    check(result)
    return _static_stop_pullback(result.parent, result.leaf, result.root_weights, ledger)

