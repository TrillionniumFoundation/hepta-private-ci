"""Sixteen fixed rejections; none may enter a new physical call."""
from dataclasses import replace
import numpy as np
import observation_bayes as bayes
from observation_adjoint import pullback
from observation_contracts import MISSING
from observation_graph import generate
from observation_ledger import Ledger


def refused(name, action, ledger, store):
    before = (ledger.entered.copy(), ledger.completed.copy())
    store.event("before_refusal", name=name, entered=before[0], completed=before[1])
    try:
        action()
    except (ValueError, FloatingPointError) as error:
        after = (ledger.entered.copy(), ledger.completed.copy())
        store.event("returned_refusal", name=name, exception_type=type(error).__name__,
                    message=str(error), entered=after[0], completed=after[1])
        if after != before:
            raise AssertionError("A rejected interface request entered physical work") from error
        return {"name": name, "exception": type(error).__name__, "no_new_physics": True}
    store.event("unexpected_refusal_return", name=name)
    raise AssertionError("An invalid fixed request was accepted: "+name)


def before_graph(fixture, store, ledgers):
    p, observed, mean, prior, channel, _ = fixture
    ledger = Ledger(store.child("prephysics_refusals")); ledgers.append(ledger)
    def call(parameters=p, inputs=observed, normalizer=mean, prior_model=prior, identity="refusal"):
        return generate(parameters, inputs, normalizer, prior_model, channel, request_id=identity, ledger=ledger)
    missing = dict(p); del missing["body"]
    nonfinite = {key: value.copy() for key, value in p.items()}; nonfinite["body"][0] = np.nan
    damaged = observed.copy(); damaged[0, np.flatnonzero(MISSING)[0]] = .25
    wrong_mean = mean.copy(); wrong_mean[np.flatnonzero(MISSING)[0]] = .25
    large_head = {key: value.copy() for key, value in p.items()}; large_head["head_w"][0, 0] = 1.01
    ledger.sink.arrays("fixed_invalid_inputs", {"body_nonfinite": nonfinite["body"],
        "hidden_observed_pixel": damaged, "hidden_mean_coordinate": wrong_mean,
        "large_head": large_head["head_w"], "three_contexts": np.vstack((observed, observed[:1]))})
    cases = [("missing_parameter_block", lambda: call(parameters=missing)),
        ("nonfinite_parameter", lambda: call(parameters=nonfinite)),
        ("hidden_pixel_in_input", lambda: call(inputs=damaged)),
        ("wrong_prior_contract", lambda: call(prior_model=object())),
        ("hidden_normalizer_coordinate", lambda: call(normalizer=wrong_mean)),
        ("empty_request_identity", lambda: call(identity="")),
        ("head_domain_violation", lambda: call(parameters=large_head)),
        ("unregistered_batch_size", lambda: call(inputs=np.vstack((observed, observed[:1]))))]
    return [refused(name, action, ledger, store) for name, action in cases]


def after_graph(graph, objective, store, ledgers):
    ledger = Ledger(store.child("owner_refusals")); ledgers.append(ledger)
    parent = graph.parent_trace.state(16)
    impossible = bayes.bind(graph.owner, graph.request_id, parent, graph.prior, np.zeros_like(graph.prior))
    store.event("retained_impossible_law", masses=[[[str(x) for x in row] for row in law.masses]
                                                 for law in impossible.laws],
                event_probabilities=impossible.probabilities, posteriors=impossible.posteriors)
    event_credit, belief_credit = np.zeros((len(graph.prior), 2)), np.zeros((len(graph.prior), 2, 3))
    event_credit[:, 1] = 1
    def posterior(tape=graph.observation, event=1, request=graph.request_id, state=parent):
        return bayes.observed_posterior(tape, event, owner=graph.owner,
                                       request_id=request, parent_state=state, row=0)
    cases = [("different_graph_owner", lambda: pullback(replace(graph, owner=object()), objective, "ndu", ledger)),
        ("different_objective_graph", lambda: pullback(graph, replace(objective, graph=replace(graph)), "ndu", ledger)),
        ("unsupported_objective", lambda: pullback(graph, objective, "oracle", ledger)),
        ("different_request_history", lambda: posterior(request="another_request")),
        ("different_parent_state", lambda: posterior(state=graph.initial)),
        ("boolean_observation_is_not_event", lambda: posterior(event=True)),
        ("impossible_event_has_no_posterior", lambda: posterior(tape=impossible)),
        ("impossible_event_cotangent", lambda: bayes.pullback(impossible, event_credit, belief_credit, owner=graph.owner))]
    return [refused(name, action, ledger, store) for name, action in cases]
