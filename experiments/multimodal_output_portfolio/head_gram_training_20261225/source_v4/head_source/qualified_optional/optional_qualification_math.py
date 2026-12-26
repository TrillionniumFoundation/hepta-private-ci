"""Twenty-nine new complete trees; seven fixed directions, two step sizes."""
import numpy as np
from optional_dependencies import Ledger
import optional_adjoint as reverse
import optional_fixture as fixtures
import optional_graph as generation
import optional_objective as objective


def ledger(store, ledgers, name):
    result = Ledger(store.child(name)); ledgers.append(result)
    return result


def run(fixed, store, ledgers):
    p, gate, observed, mean, prior, channel, support = fixed
    core = ledger(store, ledgers, "base")
    graph = generation.generate(p, gate, observed, mean, prior, channel, request_id="optional-fixture", ledger=core)
    evaluated = objective.evaluate(graph, support, core)
    complete = {}
    for kind in ("ndu", "external_ce"):
        local = ledger(store, ledgers, "reverse_"+kind)
        complete[kind] = reverse.pullback(graph, evaluated, kind, local)
        store.child("reverse_"+kind).arrays("returned", {**complete[kind][0], "observed": complete[kind][1]})
    comparisons = []
    fixed_directions = fixtures.directions(p, gate, observed)
    for index, direction in enumerate(fixed_directions):
        for scale in (2e-5, 1e-5):
            returned = []
            for sign in (-1, 1):
                tag = "fd_"+str(index)+"_"+str(scale).replace("-", "m")+"_"+str(sign).replace("-", "m")
                local = ledger(store, ledgers, tag)
                current = {name: value+sign*scale*direction[1][name] for name, value in p.items()}
                current_gate = {name: value+sign*scale*direction[1][name] for name, value in gate.items()}
                other = generation.generate(current, current_gate, observed+sign*scale*direction[2],
                    mean, prior, channel, request_id=tag, ledger=local)
                result = objective.evaluate(other, support, local).policy("gate")
                values = np.array([result.ndu_value, result.external_value])
                local.sink.arrays("returned_values", {"values": values})
                returned.append(values)
            central = (returned[1]-returned[0])/(2*scale)
            for objective_index, kind in enumerate(("ndu", "external_ce")):
                analytic = fixtures.pairing(complete[kind][0], complete[kind][1], direction)
                error = abs(float(central[objective_index])-analytic)/max(1., abs(analytic), abs(float(central[objective_index])))
                row = {"direction": direction[0], "step": scale, "objective": kind,
                       "analytic": analytic, "central": float(central[objective_index]), "scaled_error": error}
                store.event("returned_direction_before_assert", **row)
                comparisons.append(row)
                if error > 3e-7:
                    raise AssertionError("The complete optional-query VJP differs from its fixed finite difference")
    omissions = []
    for name in reverse.OMISSIONS[1:]:
        local = ledger(store, ledgers, name)
        bad = reverse.pullback(graph, evaluated, "external_ce", local, omission=name)
        local.sink.arrays("returned_bad_gradient", {**bad[0], "observed": bad[1]})
        gap = max(float(np.max(np.abs(bad[0][key]-complete["external_ce"][0][key]))) for key in bad[0])
        gap = max(gap, float(np.max(np.abs(bad[1]-complete["external_ce"][1]))))
        store.event("returned_omission_before_assert", omission=name, max_absolute_gradient_difference=gap)
        witnesses = []
        for direction in fixed_directions:
            bad_pairing = fixtures.pairing(bad[0], bad[1], direction)
            for good in comparisons:
                if good["objective"] != "external_ce" or good["direction"] != direction[0]:
                    continue
                scale = max(1., abs(good["analytic"]), abs(good["central"]))
                residual = abs(bad_pairing-good["central"])/scale
                threshold = max(10*good["scaled_error"], 1e-10)
                witnesses.append({"direction": direction[0], "step": good["step"],
                    "central": good["central"], "good_pairing": good["analytic"],
                    "bad_pairing": bad_pairing, "fixed_comparison_scale": scale,
                    "good_scaled_error": good["scaled_error"], "bad_scaled_error": residual,
                    "required_threshold": threshold, "exceeds_threshold": residual > threshold})
        store.event("returned_omission_fd_before_assert", omission=name, witnesses=witnesses,
                    reused_fd_values=True, additional_forward_calls=0)
        if gap <= 1e-12:
            raise AssertionError("The fixed omitted path did not affect the complete derivative")
        if len(witnesses) != 14 or not any(row["exceeds_threshold"] for row in witnesses):
            raise AssertionError("The omitted path has no significant error against the saved external FD")
        omissions.append({"omission": name, "max_absolute_gradient_difference": gap,
                          "saved_fd_witnesses": witnesses})
    return graph, evaluated, complete, {"comparisons": comparisons, "omissions": omissions}

