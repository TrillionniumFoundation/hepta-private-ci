"""Fixed head VJP checks; perturbations reuse frozen full400 features."""
import numpy as np
from hq_contracts import arrays, shifted
from hq_physics import emit
from hq_objective import evaluate
from hq_reverse import mixture, pullback


def directions():
    result = []
    for index, label in enumerate(("token_weight", "image_weight", "bias", "all_words")):
        weight = np.zeros((8, 42)); bias = np.zeros(42)
        if index in (0, 1, 3):
            weight[:] = np.cos(np.arange(336).reshape(8, 42)*.31 + .17*index)
            if index == 0: weight[:, 10:] = 0
            if index == 1: weight[:, :10] = 0
        if index in (2, 3):
            bias[:] = np.cos(np.arange(42)*.23 + .11*index)
        norm = np.sqrt(np.sum(weight*weight) + np.sum(bias*bias))
        result.append((label, {"weight": weight/norm, "bias": bias/norm}))
    return result


def pair(gradient, direction):
    return float(sum(np.sum(gradient[k]*direction[k]) for k in ("weight", "bias")))


def run(initial_query, initial_static, baseline, support, store, new_ledger):
    complete, centers, differences, saved_fd, mixture_checks = {}, {}, [], {}, []
    fixed = directions()
    for label, vector in fixed:
        store.arrays("direction_" + label, vector)
    for family, initial in (("query", initial_query), ("static", initial_static)):
        local = new_ledger("center_" + family)
        head = shifted(initial.generation.head, fixed[-1][1], .01)
        store.arrays("center_head_" + family, arrays(head))
        center = evaluate(emit(initial.generation.cache, head, local), support, local)
        centers[family] = center
        complete[family] = {kind: pullback(center, kind, new_ledger(family + "_" + kind))
                            for kind in ("external_ce", "ndu")}
        for direction_name, vector in fixed:
            for step in (2e-5, 1e-5):
                returned = []
                for sign in (-1, 1):
                    label = family+"_"+direction_name+"_"+str(step).replace("-", "m")
                    local = new_ledger(label+("_minus" if sign < 0 else "_plus"))
                    trial = shifted(head, vector, sign*step)
                    result = evaluate(emit(center.generation.cache, trial, local), support, local)
                    returned.append(np.array([result.external_value, result.ndu_value]))
                saved_fd[family, direction_name, step] = returned
                central = (returned[1] - returned[0])/(2*step)
                for index, kind in enumerate(("external_ce", "ndu")):
                    analytic = pair(complete[family][kind], vector)
                    scale = max(1., abs(analytic), abs(float(central[index])))
                    error = abs(analytic - float(central[index]))/scale
                    record = {"family": family, "direction": direction_name, "step": step,
                        "objective": kind, "minus": float(returned[0][index]), "plus": float(returned[1][index]),
                        "central": float(central[index]), "analytic": analytic, "scale": scale, "error": error}
                    store.event("fd_returned_before_assert", record=record)
                    differences.append(record)
                    if error > 3e-7:
                        raise AssertionError("A complete head gradient differs from its fixed FD")
    omission_records = []
    for family, kind, omission in (("query", "external_ce", "omit_token"),
            ("query", "external_ce", "omit_image"), ("query", "ndu", "omit_implicit"),
            ("static", "external_ce", "omit_token"), ("static", "external_ce", "omit_image")):
        bad = pullback(centers[family], kind, new_ledger(family+"_"+omission), omission=omission)
        witnesses = []
        for name, vector in fixed:
            bad_pair = pair(bad, vector)
            for good in differences:
                if (good["family"], good["objective"], good["direction"]) != (family, kind, name):
                    continue
                residual = abs(bad_pair - good["central"])/good["scale"]
                threshold = max(10*good["error"], 1e-10)
                witnesses.append({"direction": name, "step": good["step"], "bad_pairing": bad_pair,
                    "bad_error": residual, "threshold": threshold, "witness": residual > threshold})
        record = {"family": family, "objective": kind, "omission": omission, "witnesses": witnesses}
        store.event("omission_returned_before_assert", record=record)
        if len(witnesses) != 8 or not any(x["witness"] for x in witnesses):
            raise AssertionError("The omitted path lacks a saved FD witness")
        omission_records.append(record)
    for kind in ("external_ce", "ndu"):
        _, zero_credit, gate_bar = mixture(baseline, centers["query"], 0., kind)
        branch = complete["query"][kind]
        zero = {k: zero_credit*v for k, v in branch.items()}
        norm = float(np.sqrt(sum(np.sum(x*x) for x in branch.values())))
        store.arrays("zero_gate_"+kind, {**zero, "branch_weight": branch["weight"], "branch_bias": branch["bias"]})
        store.event("zero_gate_before_assert", objective=kind, branch_gradient_norm=norm,
                    zero_credit=zero_credit, probability_derivative=gate_bar)
        if zero_credit != 0. or any(np.any(x) for x in zero.values()) or norm <= 1e-12:
            raise AssertionError("The zero-gate trap or nonzero counterfactual gradient differs")
        _, credit, _ = mixture(baseline, centers["query"], .25, kind)
        index = 0 if kind == "external_ce" else 1
        for name, vector in fixed:
            analytic = credit*pair(branch, vector)
            for step in (2e-5, 1e-5):
                values = saved_fd["query", name, step]
                b = baseline.external_value
                def scalar(v):
                    peak = max(-4*b, -4*v)
                    return -(peak+np.log(.75*np.exp(-4*b-peak)+.25*np.exp(-4*v-peak)))/4
                central = (scalar(values[1][index])-scalar(values[0][index]))/(2*step)
                error = abs(central-analytic)/max(1., abs(central), abs(analytic))
                row = {"objective": kind, "direction": name, "step": step,
                       "central": central, "analytic": analytic, "error": error}
                store.event("mixture_fd_before_assert", record=row)
                if error > 3e-7:
                    raise AssertionError("The constant-mixture derivative differs")
                mixture_checks.append(row)
    return {"comparisons": differences, "omissions": omission_records,
            "mixture_comparisons": mixture_checks, "centers": centers}
