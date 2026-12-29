"""Complete positive-utility VJPs; omissions are fixed qualification contrasts."""
import numpy as np
from optional_dependencies import ETA, Ledger, OFFSET, TICKS, bayes, driver, q, terminal
from observation_adjoint import reverse_segment
import optional_graph as generation
import optional_objective as objective_api
import optional_parent as parent_api
import optional_reverse_common as common

OMISSIONS = ("complete", "omit_gate_score", "omit_gate_state", "omit_stop_head",
             "omit_event", "omit_belief", "omit_belief_drive")


def local_credits(evaluation, mode, kind, ledger):
    graph = evaluation.graph
    policy = evaluation.policy(mode)
    n = len(graph.parent.observed)
    child, event, preference = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 8))
    weights = policy.ndu_action_weights if kind == "ndu" else policy.external_action_weights
    if kind == "ndu":
        for row, step in enumerate(evaluation.query.steps):
            bar = ledger.call("implicit_reverse", str(row),
                              lambda: driver.pullback(step, float(weights[row, 1])))
            child[row], event[row, 1], preference[row] = bar["children"], bar["probability_plus"], bar["features"]
    else:
        child[:] = policy.external_atom_weights[:, 1:]
        moments = np.stack([leaf.log_moment for leaf in evaluation.query.terminals], axis=1)
        score = np.log(graph.query.observation.probabilities)+moments
        peak = score.max(axis=1)
        log_total = peak+np.log(np.exp(score-peak[:, None]).sum(axis=1))
        event[:] = -weights[:, 1, None]*np.exp(moments-log_total[:, None])/ETA
    gate = np.zeros(n)
    if mode == "gate":
        probability = graph.query_probability
        # Algebraically (q*Wstop-(1-q)*Wquery)/eta; stable raw sigmoid derivative.
        gate = q.sigmoid_derivative(graph.gate_raw)*(weights[:, 0]/(1-probability)
                                                    -weights[:, 1]/probability)/ETA
    return weights[:, 0], child, event, preference, gate


def pullback(graph, evaluation, kind, ledger, *, mode="gate", omission="complete"):
    objective_api.check(evaluation, graph)
    if (kind not in ("ndu", "external_ce") or mode not in objective_api.MODES
            or omission not in OMISSIONS or type(ledger) is not Ledger):
        raise ValueError("The exact objective, policy, reverse contract and ledger are required")
    parent, query, p = graph.parent, graph.query, graph.parent.parameters
    bars, input_bar, encoded_bar, parent_bar = common.blank(parent)
    stop, child, event_bar, preference, gate_bar = local_credits(evaluation, mode, kind, ledger)
    ledger.sink.arrays("objective_credits", {"stop": stop, "child": child, "event": event_bar,
        "preference": preference, "gate": gate_bar})
    output, stop_belief, copied = ledger.call("terminal_reverse", "stop",
                                           lambda: terminal.pullback(evaluation.stop, stop))
    if omission != "omit_stop_head":
        common.head_pullback(parent, parent.features, output, bars, parent_bar)
    input_bar += copied
    stop_prior = parent_api.prior_normalization_pullback(parent.prior, parent.normalized_prior, stop_belief)
    beliefs = np.zeros((len(parent.observed), 2, 3))
    for event in (0, 1):
        output, belief, copied = ledger.call("terminal_reverse", "child"+str(event),
            lambda: terminal.pullback(evaluation.query.terminals[event], child[:, event]))
        terminal_bar = q.zero_cotangent(query.child_traces[event].state(TICKS))
        common.head_pullback(parent, query.child_features[event], output, bars, terminal_bar)
        body, inputs, previous = reverse_segment(query.child_traces[event], terminal_bar, ledger, "child"+str(event))
        bars["body"] += body
        held = inputs.sum(axis=0)
        encoded_bar += held
        raw_bar = held*OFFSET*4*q.sigmoid_derivative(2*query.child_raw[event])
        beta = np.asarray(query.observation.posteriors[event])
        bars["driver_raw"] += raw_bar.sum(axis=0)
        bars["belief_driver"] += beta.T @ raw_bar
        beliefs[:, event] = belief
        if omission != "omit_belief_drive":
            beliefs[:, event] += raw_bar @ p["belief_driver"].T
        input_bar += copied
        for destination, source in zip(parent_bar.arrays(), previous.arrays()):
            destination += source
    if omission == "omit_event":
        event_bar[:] = 0
    if omission == "omit_belief":
        beliefs[:] = 0
    prior_bar, channel_bar, separate = bayes.pullback(query.observation, event_bar, beliefs, owner=parent.owner)
    channel_raw = channel_bar*(7/8)*q.sigmoid_derivative(query.channel_raw)
    feature_bar = channel_raw @ query.channel_model.weight.T
    parent_bar.boundary += (feature_bar[:, :8]+preference)*2/q.SPAN
    encoded_bar += feature_bar[:, 8:13]
    if omission == "omit_gate_score":
        gate_bar[:] = 0
    gate_feature = gate_bar[:, None]*graph.gate["gate_w"]
    gate_bars = {"gate_w": parent.decision_features.T @ gate_bar,
                 "gate_b": np.array([gate_bar.sum()])}
    if omission != "omit_gate_state":
        parent_bar.boundary += gate_feature[:, :8]*2/q.SPAN
        encoded_bar += gate_feature[:, 8:13]
    diagnostics = {"event": event_bar, "posterior": beliefs, "stop_prior": stop_prior,
        "channel_event": separate["channel_event"], "channel_belief": separate["channel_belief"],
        "gate_raw": gate_bar, "gate_features": gate_feature}
    ledger.sink.arrays("optional_reverse_credits", {**diagnostics, **gate_bars})
    bars, input_bar = common.finish(parent, bars, input_bar, encoded_bar, parent_bar,
                                   prior_bar+stop_prior, ledger)
    bars.update(gate_bars)
    ledger.sink.arrays("complete_optional_reverse", {**bars, "observed": input_bar})
    return bars, input_bar, diagnostics

