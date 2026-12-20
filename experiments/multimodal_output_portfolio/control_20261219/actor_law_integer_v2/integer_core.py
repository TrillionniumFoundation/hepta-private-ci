"""Fixed-root ideal-menu law proposals; accepted evidence uses exact arithmetic."""
import ast
import math
import struct
import types
import warnings
from fractions import Fraction as F


def need(ok, message):
    if not ok:
        raise ValueError(message)


def decode_row(raw, old):
    if isinstance(raw["terms"], list):
        return old.row(raw)
    return {**raw, "terms": {int(j): old.pair(v) for j, v in raw["terms"].items()},
            "rhs": old.pair(raw["rhs"])}


def in_menu(k):
    return (len(k) == 5 and all(type(v) is int and 1 <= v <= 10 for v in k)
            and sum(k) == 16 and sorted(k) != [1, 1, 1, 3, 10])


def geometry(mapping, problem, old):
    e = [old.row(r) for r in mapping["equalities"]]
    f = [old.row(r) for r in mapping["greater_equal_inequalities"]]
    baseline = [old.pair(v) for v in mapping["baseline_occupancy"]]
    eb = e + [decode_row(r, old) for r in problem["extra_equalities"]["fixed_root_public_history"]]
    ec = e + [decode_row(r, old) for r in problem["extra_equalities"]["fixed_root_actor_input"]]
    flows, histories = {}, {}
    for c in range(8):
        for h in range(9):
            terms = {45 * c + 5 * h + a: F(1) for a in range(5)}
            if h:
                terms[45 * c + (h - 1) // 2] = F(-1, 2)
            found = [i for i, r in enumerate(e) if r["kind"] == "flow" and r["terms"] == terms
                     and r["rhs"] == int(h == 0)]
            need(len(found) == 1, "original repair row geometry")
            flows[c, h] = found[0]
    for group in problem["actual_input_groups"]:
        need(len(group["nodes"]) == len(group["public_histories"]), "complete frozen group labels")
        for node, key in zip(group["nodes"], group["public_histories"]):
            histories.setdefault(key, []).append(node)
    need(sorted(n for nodes in histories.values() for n in nodes) == list(range(72)), "complete saved history partition")
    roots = [nodes for nodes in histories.values() if nodes[0] % 9 == 0]
    groups = sorted((sorted(nodes) for nodes in histories.values() if nodes[0] % 9), key=min)
    need(len(roots) == 8 and all(len(nodes) == 1 for nodes in roots) and len(groups) == 56, "64 lawful history groups")
    constant, linear = [F(0)] * 360, [None] * 360
    for c in range(8):
        constant[45 * c:45 * c + 5] = baseline[45 * c:45 * c + 5]
        k = [v * 16 for v in constant[45 * c:45 * c + 5]]
        need(all(v.denominator == 1 for v in k) and in_menu([int(v) for v in k]), "fixed roots already in K")
    reaches, extra = {}, []
    for g, nodes in enumerate(groups):
        need(len({n // 9 for n in nodes}) == 1, "same legal history context")
        for node in nodes:
            reach = sum(baseline[5 * node:5 * node + 5], F(0))
            c, h = divmod(node, 9)
            need(reach == baseline[45 * c + (h - 1) // 2] / 2, "fixed root chance reach")
            reaches[node] = reach
            for a in range(5):
                linear[5 * node + a] = (5 * g + a, reach / 16)
        need(len({reaches[n] for n in nodes}) == 1, "same lawful history equal fixed reach")
    for node, reach in sorted(reaches.items()):
        for a in range(5):
            extra.append({"kind": "K_upper", "node": node, "action": a,
                          "rhs": -10 * reach / 16, "terms": {5 * node + a: F(-1)}})
            for b in range(5):
                if a != b:
                    extra.append({"kind": "K_pair", "node": node, "action": a, "other": b,
                                  "rhs": -22 * reach / 16,
                                  "terms": {5 * node + a: F(-2), 5 * node + b: F(-1)}})
    need((len(eb), len(ec), len(f), len(extra)) == (152, 272, 392, 1600), "fixed dimensions")
    old.primal_check(ec, f + extra, baseline)
    return {"E_B": eb, "E_C": ec, "F": f, "K_rows": extra, "flows": flows,
            "constant": constant, "linear": linear, "groups": groups, "baseline": baseline}


def affine(terms, geo):
    constant, coefficients = F(0), {}
    for j, value in terms.items():
        constant += value * geo["constant"][j]
        if geo["linear"][j] is not None:
            index, scale = geo["linear"][j]
            coefficients[index] = coefficients.get(index, F(0)) + value * scale
    return constant, {j: v for j, v in coefficients.items() if v}


def mip_model(mapping, geo, upper):
    constant, cost = affine(dict(enumerate(upper)), geo)
    constraints = []
    for g in range(56):
        constraints.append({"kind": "count_sum", "terms": {5 * g + a: F(1) for a in range(5)},
                            "lower": F(16), "upper": F(16)})
        for a in range(5):
            for b in range(5):
                if a != b:
                    constraints.append({"kind": "K_pair", "terms": {5 * g + a: F(2), 5 * g + b: F(1)},
                                        "lower": None, "upper": F(22)})
    for r in geo["F"]:
        if r["kind"] != "quality":
            continue
        c, terms = r["context"], dict(r["terms"])
        reference = terms[45 * c + 4]
        for h in range(9):
            for j, v in geo["E_B"][geo["flows"][c, h]]["terms"].items():
                terms[j] = terms.get(j, F(0)) - reference * v
        fixed, coefficients = affine(terms, geo)
        rhs = r["rhs"] - reference - fixed
        magnitude = max([abs(rhs)] + [abs(v) for v in coefficients.values()])
        scale = F(1)
        while magnitude and magnitude * scale < F(1, 2):
            scale *= 2
        while magnitude * scale > 1:
            scale /= 2
        constraints.append({"kind": "quality", "context": c, "modality": r["modality"],
                            "reference_quality": reference, "positive_scale": scale,
                            "terms": {j: v * scale for j, v in coefficients.items()},
                            "lower": rhs * scale, "upper": None})
    need(len(constraints) == 1208, "56 sums + 1120 menu pairs + original32floor")
    return {"variables": 280, "cost_constant": constant,
            "cost": [cost.get(j, F(0)) for j in range(280)], "constraints": constraints,
            "lower_bounds": 1, "upper_bounds": 10, "all_variables_integer": True}


def propose_mip(model, options):
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    matrix = np.array([[float(r["terms"].get(j, 0)) for j in range(280)] for r in model["constraints"]])
    lower = [float(r["lower"]) if r["lower"] is not None else -np.inf for r in model["constraints"]]
    upper = [float(r["upper"]) if r["upper"] is not None else np.inf for r in model["constraints"]]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = milp([float(v) for v in model["cost"]], integrality=np.ones(280),
                      bounds=Bounds(np.ones(280), 10 * np.ones(280)),
                      constraints=LinearConstraint(matrix, lower, upper), options=dict(options))
    x = None if result.x is None else [float(v) for v in result.x]
    finite = lambda v: None if v is None or not math.isfinite(float(v)) else float(v).hex()
    report = {"status": int(result.status), "success": bool(result.success), "message": str(result.message),
              "x_hex": None if x is None else [v.hex() for v in x],
              "objective_float_hex": finite(result.fun), "mip_gap_float_hex": finite(getattr(result, "mip_gap", None)),
              "node_count": None if getattr(result, "mip_node_count", None) is None else int(result.mip_node_count),
              "warnings": [str(w.message) for w in caught], "integer_global_optimum_claimed": False}
    return x, report


def recover_counts(x, geo):
    need(x is not None and len(x) == 280 and all(math.isfinite(v) for v in x), "no complete finite integer proposal")
    integers = [int(round(v)) for v in x]
    need(max(abs(v - k) for v, k in zip(x, integers)) <= 1e-6, "integer proposal extraction tolerance")
    need(all(in_menu(integers[start:start + 5]) for start in range(0, 280, 5)), "integer proposal outside K")
    values = list(geo["constant"])
    for j, entry in enumerate(geo["linear"]):
        if entry is not None:
            index, factor = entry
            values[j] += factor * integers[index]
    return integers, values


def leaf_check(mapping, geo, values, old):
    slacks = old.primal_check(geo["E_B"], geo["F"] + geo["K_rows"], values)
    context_mass, means, atoms = [F(0)] * 8, [[F(0)] * 4 for _ in range(8)], []
    for leaf in mapping["leaves"]:
        mass = old.pair(leaf["chance"]) * values[leaf["variable"]]
        count = 1024 * mass
        need(count.denominator == 1 and count >= 1, "positive exact D16 leaf count")
        c = leaf["context"]
        context_mass[c] += mass
        for m, q in enumerate(leaf["quality"]):
            means[c][m] += mass * old.pair(q)
        atoms.append({"count": int(count), "reward_q32_raw": leaf["reward_q32_raw"],
                      "continuation_f64_bits": "0000000000000000"})
    need(context_mass == [1] * 8 and sum(a["count"] for a in atoms) == 8192, "complete same-prior leaf law")
    for r in geo["F"]:
        if r["kind"] == "quality":
            mean = means[r["context"]][r["modality"]]
            need(mean == old.dot(r["terms"], values) and mean >= r["rhs"], "independent leaf-level original floor")
    return {"eta_f64_bits": "3ff0000000000000", "atoms": atoms}, means, slacks


def allocator_from_source(raw):
    tree = ast.parse(raw)
    selected = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("pair", "integer_policy")]
    need({n.name for n in selected} == {"pair", "integer_policy"}, "original allocator and pair helper")
    scope = {"F": F, "codec": types.SimpleNamespace(need=need)}
    exec(compile(ast.Module(body=selected, type_ignores=[]), "pinned-tree:allocator-only", "exec"), scope)
    return scope["integer_policy"]


def probability_words(k, allocator):
    need(in_menu(k), "K construction precondition")
    bonus = [i for i in range(5) if k[i] >= 2]
    if len(bonus) == 5:
        bonus = sorted(range(5), key=lambda i: (-k[i], i))[:4]
    length = len(bonus)
    need(length in (2, 3, 4), "frozen K witness cases")
    remainders = [F(length, 5) + F(1, 100) if i in bonus else
                  F(length, 5) - F(length, 100 * (5 - length)) for i in range(5)]
    probabilities = [(k[i] - 1 - int(i in bonus) + remainders[i]) / 11 for i in range(5)]
    first = [F((p * 2**20).numerator // (p * 2**20).denominator, 2**20) for p in probabilities[:4]]
    exact = first + [1 - sum(first, F(0))]
    raw = struct.pack("<5f", *map(float, exact))
    actual = list(struct.unpack("<5f", raw))
    need([F(v) for v in actual] == exact and min(exact) > 0 and max(exact) < 19 * min(exact), "exact positive F32 input ratio")
    class Words:
        def detach(self):
            return self
        def tolist(self):
            return actual.copy()
    produced, normalized = allocator(Words(), tuple(range(5)))
    need(produced == k and normalized == [[str(v.numerator), str(v.denominator)] for v in exact], "original allocator output")
    return {"counts": k, "probabilities_f32le_hex": raw.hex(), "ratio": max(exact) / min(exact),
            "synthetic_allocator_input_only": True, "torch_forward_claimed": False}
