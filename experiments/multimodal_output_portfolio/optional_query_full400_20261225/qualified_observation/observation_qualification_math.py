"""Frozen complete-VJP directions and five chain-omission counterexamples."""
import numpy as np
from observation_adjoint import OMISSIONS, pullback
from observation_graph import generate
from observation_ledger import Ledger
from observation_objective import evaluate
from qualification_fixture import directions, pairing


def graph_evaluation(fixture, store, label, ledgers):
    p, observed, mean, prior, channel, support = fixture
    ledger = Ledger(store.child(label))
    ledgers.append(ledger)
    ledger.sink.arrays("input", {**p, "observed": observed, "mean": mean,
        "prior_w": prior.weight, "prior_b": prior.bias, "channel_w": channel.weight,
        "channel_b": channel.bias, "support_missing": support.missing_images,
        "support_labels": np.asarray(support.labels, dtype=np.int64)})
    graph = generate(p, observed, mean, prior, channel, request_id=label, ledger=ledger)
    objective = evaluate(graph, support, ledger)
    return graph, objective


def run(fixture, store, ledgers):
    graph, objective = graph_evaluation(fixture, store, "base", ledgers)
    complete = {}
    for kind in ("ndu", "external_ce"):
        ledger = Ledger(store.child("reverse_"+kind))
        ledgers.append(ledger)
        complete[kind] = pullback(graph, objective, kind, ledger)
    p, observed, *other = fixture
    all_directions = directions(p, observed)
    comparisons = []
    for index, direction in enumerate(all_directions):
        name, parameter_direction, input_direction = direction
        for step_index, h in enumerate((1e-5, 2e-6)):
            values = []
            for sign in (-1, 1):
                shifted = {key: value+sign*h*parameter_direction[key] for key, value in p.items()}
                shifted_fixture = (shifted, observed+sign*h*input_direction, *other)
                label = "fd_"+str(index)+"_"+str(step_index)+"_"+("minus" if sign < 0 else "plus")
                _, actual = graph_evaluation(shifted_fixture, store, label, ledgers)
                values.append((actual.ndu_value, actual.external_value))
            for column, kind in enumerate(("ndu", "external_ce")):
                analytic = pairing(*complete[kind][:2], direction)
                numerical = (values[1][column]-values[0][column])/(2*h)
                error = abs(analytic-numerical)/max(1., abs(analytic), abs(numerical))
                record = {"block": name, "kind": kind, "h": h, "analytic": analytic,
                          "central": numerical, "scaled_error": error, "returned_values": values}
                store.event("returned_direction", **record)
                comparisons.append(record)
                if error > 2e-8:
                    raise AssertionError("The fixed complete derivative tolerance was exceeded")
    omission_records = []
    full = np.concatenate([complete["ndu"][0][key].ravel() for key in p]+[complete["ndu"][1].ravel()])
    for omission in OMISSIONS[1:]:
        ledger = Ledger(store.child(omission))
        ledgers.append(ledger)
        bad, input_bad, diagnostic = pullback(graph, objective, "ndu", ledger, omission=omission)
        vector = np.concatenate([bad[key].ravel() for key in p]+[input_bad.ravel()])
        difference = float(np.max(np.abs(vector-full)))
        witnesses = []
        for direction in all_directions:
            bad_pair = pairing(bad, input_bad, direction)
            for original in comparisons:
                if original["kind"] == "ndu" and original["block"] == direction[0]:
                    witnesses.append({"block": direction[0], "h": original["h"],
                        "omitted_pairing": bad_pair, "central": original["central"],
                        "omitted_error": abs(bad_pair-original["central"]),
                        "complete_error": abs(original["analytic"]-original["central"])})
        record = {"omission": omission, "max_gradient_difference": difference, "witnesses": witnesses}
        store.event("returned_omission", **record)
        omission_records.append(record)
        if difference <= 1e-12 or not any(w["omitted_error"] > max(10*w["complete_error"], 1e-10) for w in witnesses):
            raise AssertionError("The fixed omission example did not exercise the missing chain")
    for kind, (_, _, diagnostic) in complete.items():
        store.event("returned_chain_activity", kind=kind,
                    child_carry_norms=diagnostic["child_carry_norms"],
                    belief_drive_norms=diagnostic["belief_drive_norms"])
        if (np.any(diagnostic["child_carry_norms"] <= 1e-12)
                or np.any(diagnostic["belief_drive_norms"] <= 1e-12)):
            raise AssertionError("Both possible child-state and belief-drive chains must be exercised")
    return graph, objective, {"directions": comparisons, "omissions": omission_records}
