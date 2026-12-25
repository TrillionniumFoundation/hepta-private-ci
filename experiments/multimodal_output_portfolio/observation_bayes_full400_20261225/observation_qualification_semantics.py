"""Complete joint atoms, fixed-output Bayes cancellation and cost semantics."""
import math
import numpy as np
import observation_bayes as bayes
import observation_terminal as terminal
from observation_contracts import (CHILD_UNITS, ETA, PREFIX_UNITS, PRICE, QUERY_UNITS,
    ScoreSupport, TICKS, TOTAL_UNITS)
from observation_graph import check, fingerprint
from observation_ledger import Ledger
from observation_objective import evaluate


def run(graph, objective, store, ledgers):
    atoms, independent_rows = [], []
    for row, law in enumerate(graph.observation.laws):
        terms = []
        for event, leaf in enumerate(objective.terminals):
            for y, label in enumerate(objective.support.labels):
                mse = math.fsum(float(d)**2 for d in leaf.difference[row, y])/64
                for token in range(10):
                    probability = float(law.masses[y][event])*float(leaf.probabilities[row, token])
                    reward = .5*(token == label)+.5*(1-mse)-TOTAL_UNITS*PRICE
                    term = probability*math.exp(-ETA*reward)
                    atoms.append({"context": row, "event": event, "target": y, "token": token,
                                  "joint_mass_exact": str(law.masses[y][event]),
                                  "probability": probability, "reward": reward, "moment_term": term})
                    terms.append(term)
        independent_rows.append(-math.log(math.fsum(terms))/ETA)
    store.finish("COMPLETE_120_ATOMS.json", atoms)
    error = float(np.max(np.abs(independent_rows-objective.external_rows)))
    store.event("returned_complete_joint_law", atoms=len(atoms), rows=independent_rows, max_error=error)
    if len(atoms) != 120 or error > 3e-13:
        raise AssertionError("The independent complete environment/output law differs")

    # Deliberately ignore the symbol: use the same fixed output on both branches.
    # Only the posterior changes. Event and posterior credit must then cancel.
    ledger = Ledger(store.child("unused_observation")); ledgers.append(ledger)
    leaves = []
    for event in (0, 1):
        leaf = ledger.call("terminal", str(event), lambda event=event: terminal.terminal(
            graph.child_outputs[0], graph.observed, np.asarray(graph.observation.posteriors[event]), objective.support))
        ledger.sink.arrays("return"+str(event), {"component": leaf.component, "log_moment": leaf.log_moment,
            "posterior": leaf.posterior, "probabilities": leaf.probabilities, "value": leaf.value})
        leaves.append(leaf)
    log_moments = np.stack([leaf.log_moment for leaf in leaves], axis=1)
    probability = graph.observation.probabilities
    peak = log_moments.max(axis=1)
    moment = np.exp(log_moments-peak[:, None])
    total = np.sum(probability*moment, axis=1)
    event_bar = -moment/(ETA*total[:, None])
    credit = probability*moment/total[:, None]
    belief_bars = []
    for event, leaf in enumerate(leaves):
        reverse = ledger.call("terminal_reverse", str(event), lambda: terminal.pullback(leaf, credit[:, event]))
        ledger.sink.arrays("terminal_reverse_return"+str(event), dict(zip(("output", "belief", "observed"), reverse)))
        belief_bars.append(reverse[1])
    belief_bar = np.stack(belief_bars, axis=1)
    prior_bar, channel_bar, separate = bayes.pullback(graph.observation, event_bar, belief_bar, owner=graph.owner)
    ledger.sink.arrays("cancellation_return", {"event_bar": event_bar, "belief_bar": belief_bar,
        "channel_total": channel_bar, "prior_bar": prior_bar, **separate})
    cancellation = {"channel_total_max_abs": float(np.max(np.abs(channel_bar))),
        "event_norm": float(np.linalg.norm(separate["channel_event"])),
        "belief_norm": float(np.linalg.norm(separate["channel_belief"]))}
    store.event("returned_unused_observation", **cancellation)
    if (cancellation["channel_total_max_abs"] > 2e-14
            or min(cancellation["event_norm"], cancellation["belief_norm"]) <= 1e-7):
        raise AssertionError("The complete fixed-output event/Bayes cancellation failed")

    # Score-only target perturbation cannot mutate the already-generated tree.
    before = fingerprint(graph)
    changed = ScoreSupport((7, 1, 4), 1-objective.support.missing_images)
    changed_ledger = Ledger(store.child("score_target_perturbation")); ledgers.append(changed_ledger)
    perturbed = evaluate(graph, changed, changed_ledger)
    after = fingerprint(graph)
    store.event("returned_score_target_perturbation", before=before, after=after,
        old_objectives=[objective.ndu_value, objective.external_value],
        new_objectives=[perturbed.ndu_value, perturbed.external_value], extra_qvi_calls=0)
    check(graph)
    if before != after:
        raise AssertionError("Offline score targets mutated the target-free generation tree")
    state_errors = [trace.state(i).validate() for trace in (graph.parent_trace, *graph.child_traces)
                    for i in range(TICKS+1)]
    for child in graph.child_traces:
        if not np.array_equal(child.initial.flat(), graph.parent_trace.state(TICKS).flat()):
            raise AssertionError("A child did not continue the same complete parent state")
    costs = {"single_realized_path": PREFIX_UNITS+QUERY_UNITS+CHILD_UNITS,
        "enumerated_graph_per_context": PREFIX_UNITS+QUERY_UNITS+2*CHILD_UNITS,
        "direct_emit": 3, "parent16_then_emit_without_query": 19,
        "stored_state_coordinates": 400, "nodes": 3, "max_mass_error": max(state_errors),
        "realized_target_sampled": False, "codec_executed": False, "native_executed": False}
    store.event("returned_costs_and_states", **costs)
    if costs["single_realized_path"] != TOTAL_UNITS or costs["enumerated_graph_per_context"] != 55:
        raise AssertionError("The single-path and full-enumeration ledgers were conflated")
    return {"complete_joint_error": error, "cancellation": cancellation, "costs": costs,
            "score_target_perturbation_preserved_graph": before == after}
