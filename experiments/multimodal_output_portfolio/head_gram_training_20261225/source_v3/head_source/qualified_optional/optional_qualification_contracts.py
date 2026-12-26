"""Ten entry refusals and eight owner/reverse refusals, before computation."""
from copy import copy
from dataclasses import replace
import numpy as np
from optional_dependencies import Ledger, MISSING
import optional_adjoint as reverse
import optional_graph as generation


def rejection(store, ledgers, label, action):
    ledger = Ledger(store.child(label)); ledgers.append(ledger)
    store.event("before_refusal", label=label)
    try:
        action(ledger)
    except (ValueError, TypeError) as error:
        result = {"label": label, "error_type": type(error).__name__, "message": str(error),
                  "entered": ledger.entered, "completed": ledger.completed}
        store.event("returned_refusal_before_assert", **result)
        if ledger.entered or ledger.completed:
            raise AssertionError("An invalid request entered computation")
        return result
    raise AssertionError("An invalid optional-query request was accepted: "+label)


def before(fixed, store, ledgers):
    p, gate, observed, mean, prior, channel, _ = fixed
    defaults = dict(values=p, gate_values=gate, observed=observed, mean=mean,
                    prior_model=prior, channel_model=channel, request_id="invalid")
    nan_gate = {**gate, "gate_b": np.array([np.nan])}
    bad_observed = observed.copy(); bad_observed[0, np.flatnonzero(MISSING)[0]] = .1
    bad_mean = mean.copy(); bad_mean[np.flatnonzero(MISSING)[0]] = .1
    head = {**p, "head_w": p["head_w"].copy()}; head["head_w"][0, 0] = 1.01
    cases = (("gate_keys", {"gate_values": {"gate_w": gate["gate_w"]}}),
        ("gate_shape", {"gate_values": {**gate, "gate_w": np.zeros(14)}}),
        ("gate_finite", {"gate_values": nan_gate}),
        ("gate_bound", {"gate_values": {**gate, "gate_b": np.array([2.01])}}),
        ("channel_type", {"channel_model": object()}), ("prior_type", {"prior_model": object()}),
        ("observed_mask", {"observed": bad_observed}), ("normalizer_mask", {"mean": bad_mean}),
        ("request_identity", {"request_id": ""}), ("head_bound", {"values": head}))
    return [rejection(store, ledgers, name,
        lambda ledger, update=update: generation.generate(**{**defaults, **update}, ledger=ledger))
        for name, update in cases]


def after(graph, evaluation, store, ledgers):
    foreign = replace(graph, parent=replace(graph.parent, owner=object()))
    other_trace = replace(graph, parent=replace(graph.parent, trace=copy(graph.parent.trace)))
    changed_gate = replace(graph, gate_raw=graph.gate_raw+.001)
    copied_graph = replace(graph)
    cases = (("foreign_owner", lambda ledger: reverse.pullback(foreign, evaluation, "ndu", ledger)),
        ("different_parent_trace", lambda ledger: reverse.pullback(other_trace, evaluation, "ndu", ledger)),
        ("changed_gate_tape", lambda ledger: reverse.pullback(changed_gate, evaluation, "ndu", ledger)),
        ("objective_graph_identity", lambda ledger: reverse.pullback(copied_graph, evaluation, "ndu", ledger)),
        ("policy_mode", lambda ledger: reverse.pullback(graph, evaluation, "ndu", ledger, mode="unknown")),
        ("objective_kind", lambda ledger: reverse.pullback(graph, evaluation, "loss", ledger)),
        ("omission_contract", lambda ledger: reverse.pullback(graph, evaluation, "ndu", ledger, omission="unknown")),
        ("ledger_type", lambda ledger: reverse.pullback(graph, evaluation, "ndu", object())))
    return [rejection(store, ledgers, name, action) for name, action in cases]

