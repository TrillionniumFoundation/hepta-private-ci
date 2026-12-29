"""Same-output tower cancellation and random-fee loss, without new physics."""
import math
import numpy as np
from optional_dependencies import ETA, PRICE, bayes, terminal
from optional_qualification_math import ledger


def run(graph, evaluation, store, ledgers):
    local = ledger(store, ledgers, "same_output")
    leaves = []
    for event in (0, 1):
        leaf = local.call("terminal", "same_output_"+str(event), lambda event=event:
            terminal.terminal(graph.stop_outputs, graph.parent.observed,
                np.asarray(graph.query.observation.posteriors[event]), evaluation.support))
        leaves.append(leaf)
    probability = graph.query_probability
    event_probability = graph.query.observation.probabilities
    moments = np.exp(np.stack([leaf.log_moment for leaf in leaves], axis=1))
    stop_moment = np.exp(evaluation.stop.log_moment)
    query_moment = (event_probability*moments).sum(axis=1)
    stop_mass = (1-probability)*math.exp(ETA*20*PRICE)*stop_moment
    query_mass = probability[:, None]*math.exp(ETA*37*PRICE)*event_probability*moments
    total = (stop_mass+query_mass.sum(axis=1)).sum()
    child_credit = query_mass/total
    event_credit = -probability[:, None]*math.exp(ETA*37*PRICE)*moments/(ETA*total)
    belief_credit = np.empty((len(probability), 2, 3))
    for event in (0, 1):
        returned = local.call("terminal_reverse", "same_output_"+str(event),
                              lambda event=event: terminal.pullback(leaves[event], child_credit[:, event]))
        belief_credit[:, event] = returned[1]
    prior, channel, separated = bayes.pullback(graph.query.observation, event_credit, belief_credit,
                                               owner=graph.parent.owner)
    ratios = (stop_mass+query_mass.sum(axis=1))/(math.exp(ETA*19*PRICE)*stop_moment)
    analytic = (1-probability)*math.exp(ETA*PRICE)+probability*math.exp(ETA*18*PRICE)
    record = {"tower_moment_error": float(np.max(np.abs(query_moment-stop_moment))),
        "event_gradient_norm": float(np.linalg.norm(separated["channel_event"])),
        "belief_gradient_norm": float(np.linalg.norm(separated["channel_belief"])),
        "complete_channel_gradient_norm": float(np.linalg.norm(channel)),
        "ratio_error": float(np.max(np.abs(ratios-analytic))),
        "per_context_moment_ratio_to_static19": ratios.tolist(),
        "shared_output_does_not_imply_equal_NDU": True}
    local.sink.arrays("complete_cancellation_before_assert", {"moments": moments,
        "stop_moment": stop_moment, "event_credit": event_credit, "belief_credit": belief_credit,
        "event_gradient": separated["channel_event"], "belief_gradient": separated["channel_belief"],
        "complete_channel": channel, "prior": prior, "ratios": ratios, "analytic_ratios": analytic})
    store.event("returned_cancellation_before_assert", **record)
    if (record["tower_moment_error"] > 3e-14 or record["ratio_error"] > 3e-14
            or record["complete_channel_gradient_norm"] > 3e-13
            or min(record["event_gradient_norm"], record["belief_gradient_norm"]) <= 1e-10
            or not np.all(ratios > 1)):
        raise AssertionError("Event/belief cancellation or complete random-fee loss differs")
    return record

