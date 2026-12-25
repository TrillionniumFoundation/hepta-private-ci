"""Complete positive-utility VJP through QVI, observation, Bayes and NDU.

The five named omissions are fixed qualification counterexamples only. A loss
optimizer would negate the returned positive-utility cotangents exactly once.
"""
import numpy as np
import observation_bayes as bayes
import observation_terminal as terminal
from observation_contracts import ETA, MISSING, OFFSET, SHAPES, TICKS
from observation_dependencies import driver, q
from observation_graph import check
from observation_ledger import Ledger
from observation_objective import Objective, check_objective

OMISSIONS = ("complete", "omit_event", "omit_belief", "omit_channel_state",
             "omit_child_carry", "omit_belief_drive")


def reverse_segment(trace, state_bar, ledger, label):
    result = ledger.call("qvi_reverse", label, lambda: q.pullback(
        trace, np.zeros((TICKS+1, len(trace.initial.boundary), 8)), terminal=state_bar))
    body, inputs, previous = result
    ledger.sink.arrays(label+"_reverse_return", {"body": body, "inputs": inputs,
                                               "previous_state": previous.flat()})
    return result


def objective_credits(objective, kind, ledger):
    n = len(objective.ndu_rows)
    child, event, features = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 8))
    if kind == "ndu":
        for row, step in enumerate(objective.steps):
            bar = ledger.call("implicit_reverse", str(row),
                              lambda: driver.pullback(step, float(objective.ndu_root_weights[row])))
            ledger.sink.event("implicit_reverse_return", row=row, cotangents=bar)
            child[row], event[row, 1], features[row] = bar["children"], bar["probability_plus"], bar["features"]
    else:
        child[:] = objective.external_root_weights[:, None]*objective.external_event_weights
        moments = np.stack([leaf.log_moment for leaf in objective.terminals], axis=1)
        score = np.log(objective.graph.observation.probabilities)+moments
        peak = score.max(axis=1)
        log_total = peak+np.log(np.exp(score-peak[:, None]).sum(axis=1))
        event[:] = -objective.external_root_weights[:, None]*np.exp(moments-log_total[:, None])/ETA
    return child, event, features


def pullback(graph, objective, kind, ledger, *, omission="complete"):
    check(graph)
    if (type(objective) is not Objective or objective.graph is not graph
            or kind not in ("ndu", "external_ce") or omission not in OMISSIONS or type(ledger) is not Ledger):
        raise ValueError("Exact graph/objective owner, objective kind and reverse contract are required")
    check_objective(objective)
    p, n = graph.parameters, len(graph.observed)
    bars = {name: np.zeros(shape) for name, shape in SHAPES.items()}
    input_bar, encoded_bar = np.zeros_like(graph.observed), np.zeros_like(graph.encoded)
    parent_bar = q.zero_cotangent(graph.parent_trace.state(TICKS))
    child_credit, event_credit, preference_credit = objective_credits(objective, kind, ledger)
    ledger.sink.arrays("local_objective_credit", {"children": child_credit, "event": event_credit,
                                                "preference": preference_credit})
    belief_credit = np.zeros((n, 2, 3))
    carry_norms, belief_drive_norms = [], []
    for event in (0, 1):
        output_bar, beta_bar, copied_bar = ledger.call("terminal_reverse", str(event),
            lambda: terminal.pullback(objective.terminals[event], child_credit[:, event]))
        ledger.sink.arrays("terminal_reverse_return"+str(event), {
            "outputs": output_bar, "belief": beta_bar, "observed": copied_bar})
        bars["head_w"] += graph.child_features[event].T @ output_bar
        bars["head_b"] += output_bar.sum(axis=0)
        terminal_bar = q.zero_cotangent(graph.child_traces[event].state(TICKS))
        terminal_bar.boundary[:] = (output_bar @ p["head_w"].T)*2/q.SPAN
        body_bar, driven_bar, previous_bar = reverse_segment(
            graph.child_traces[event], terminal_bar, ledger, "child"+str(event))
        bars["body"] += body_bar
        held_bar = driven_bar.sum(axis=0)
        encoded_bar += held_bar
        raw_bar = held_bar*OFFSET*4*q.sigmoid_derivative(2*graph.child_raw[event])
        beta = np.asarray(graph.observation.posteriors[event])
        bars["driver_raw"] += raw_bar.sum(axis=0)
        bars["belief_driver"] += beta.T @ raw_bar
        drive_belief_bar = raw_bar @ p["belief_driver"].T
        belief_drive_norms.append(float(np.linalg.norm(drive_belief_bar)))
        belief_credit[:, event] = beta_bar
        if omission != "omit_belief_drive":
            belief_credit[:, event] += drive_belief_bar
        input_bar += copied_bar
        carry_norms.append(float(np.linalg.norm(previous_bar.flat())))
        if omission != "omit_child_carry":
            for destination, source in zip(parent_bar.arrays(), previous_bar.arrays()):
                destination += source
    if omission == "omit_event":
        event_credit[:] = 0
    if omission == "omit_belief":
        belief_credit[:] = 0
    prior_bar, channel_bar, separate = bayes.pullback(
        graph.observation, event_credit, belief_credit, owner=graph.owner)
    channel_raw_bar = channel_bar*(7/8)*q.sigmoid_derivative(graph.channel_raw)
    query_bar = channel_raw_bar @ graph.channel_model.weight.T
    if omission != "omit_channel_state":
        parent_bar.boundary += query_bar[:, :8]*2/q.SPAN
        encoded_bar += query_bar[:, 8:13]
    raw_prior_bar = graph.prior*(prior_bar-(graph.prior*prior_bar).sum(axis=1, keepdims=True))
    input_bar += raw_prior_bar @ graph.prior_model.weight.T
    parent_bar.boundary += preference_credit*2/q.SPAN
    body_bar, driven_bar, initial_bar = reverse_segment(graph.parent_trace, parent_bar, ledger, "parent")
    bars["body"] += body_bar
    encoded_bar += driven_bar.sum(axis=0)
    initial_result = ledger.call("initial_reverse", "root", lambda: q.initial_pullback(
        p["body"], graph.encoded, p["adapter"], graph.initial, initial_bar))
    ledger.sink.arrays("initial_reverse_return", dict(zip(("body", "encoded", "adapter"), initial_result)))
    bars["body"] += initial_result[0]
    encoded_bar += initial_result[1]
    bars["adapter"] += initial_result[2]
    encoder_raw_bar = encoded_bar*4*q.sigmoid_derivative(2*graph.encoder_raw)
    bars["encoder_w"] += (graph.observed-graph.mean).T @ encoder_raw_bar
    bars["encoder_b"] += encoder_raw_bar.sum(axis=0)
    input_bar += encoder_raw_bar @ p["encoder_w"].T
    input_bar[:, MISSING] = 0
    diagnostics = {"channel_event": separate["channel_event"], "channel_belief": separate["channel_belief"],
        "channel_total": channel_bar, "query_features": query_bar, "prior": prior_bar,
        "posterior": belief_credit, "event": event_credit, "initial_state": initial_bar.flat(),
        "parent_state": parent_bar.flat(), "child_carry_norms": np.asarray(carry_norms),
        "belief_drive_norms": np.asarray(belief_drive_norms)}
    ledger.sink.arrays("complete_reverse_return", {**bars, "observed": input_bar, **diagnostics})
    if not all(np.isfinite(x).all() for x in (*bars.values(), input_bar, *diagnostics.values())):
        raise FloatingPointError("Nonfinite complete observation/full400 cotangent")
    return bars, input_bar, diagnostics
