"""Proposed exact elimination regressions; no model, RNG, or hidden pruning."""
import hashlib
import json
from fractions import Fraction as F
import public_history_floor as original
import bounded_rational_lp as lp
import public_history_flow as old
import public_history_flow_terminal_v2 as new

FIXTURES_SHA = "019cd45a82ac5812a09f605f898a4c5058eed3e911aa7896376fb433877e7126"


def wide_fixture(text_quality=F(1), text_floor=F(0)):
    nodes = []
    def terminal():
        i = len(nodes)
        nodes.append({"kind": "terminal", "status": "complete", "reward_q32_raw": 0,
                      "qualities": [original.pair(text_quality)] + [["1", "1"]] * 3})
        return i
    def decision(depth):
        i = len(nodes)
        nodes.append({"kind": "decision", "requested": [True]*4, "complete": [True]*4,
                      "branches": []})
        for a in range(5):
            outcomes = []
            if a == 4:
                outcomes.append({"probability": ["1", "1"], "observation_hex": "",
                                 "next": terminal()})
            else:
                for side in range(2):
                    child = decision(1) if depth == 0 else terminal()
                    outcomes.append({"probability": ["1", "2"],
                        "observation_hex": format(2*a+side+1, "02x"), "next": child})
            nodes[i]["branches"].append({"action": a, "outcomes": outcomes})
        return i
    root = decision(0)
    return {"schema": "hepta.public-history-floor-input.v1",
            "binding": {"kind": "analytic_fixture", **{k: "0"*64 for k in (
                "query_sha256", "generator_sha256", "objective_sha256", "history_contract_sha256")}},
            "eta": ["1", "1"], "horizon": 2, "floor_scope": "fixed_initial",
            "floor": [original.pair(text_floor)] + [["0", "1"]]*3,
            "roots": [{"node": root, "public_initial_hex": "77696465", "weight": ["1", "1"]}],
            "nodes": nodes}


def prepared(data, budget, module=new):
    raw = original.canonical(data)
    parsed = original.compile_input(raw, budget)
    return module.build(raw, parsed, lp.Ops(budget), {"exp_terms": 0, "exp_squares": 0, "log_terms": 0})


def counts_for(p):
    result = []
    for group in p["groups"]:
        actions = group["descriptor"][3]
        row = [int(a in actions) for a in range(5)]
        row[actions[0]] += 16-len(actions)
        result.append(tuple(row))
    return tuple(result)


def vector_from_latent(p, counts, ops):
    masses = {}
    def visit(node_id, h, mass):
        ops.tick()
        masses[h] = ops.add(masses.get(h, F(0)), mass)
        node = p["nodes"][node_id]
        if node["kind"] == "decision":
            for (a, outcomes), branch in zip(node["branches"], p["data"]["nodes"][node_id]["branches"]):
                for (chance, child), obs in zip(outcomes, branch["outcomes"]):
                    visit(child, h+((a, obs["observation_hex"]),),
                          ops.mul(ops.mul(mass, F(counts[node["group"]][a], 16)), chance))
    for node, initial, mass in p["roots"]:
        visit(node, (initial,), mass)
    vector = [F(0)] * p["matrix"].n
    for h, i in p["x_index"].items():
        vector[i] = masses[h]
    for (h, a), i in p["u_index"].items():
        group = p["nodes"][p["buckets"][h][0][0]]["group"]
        vector[i] = ops.mul(masses[h], F(counts[group][a], 16))
    return tuple(vector), tuple(masses[h] for h in p["histories"])

def run(fixtures_raw, budget, check, records):
    original.need(hashlib.sha256(fixtures_raw).hexdigest() == FIXTURES_SHA, "original nine fixture bytes")
    fixtures = json.loads(fixtures_raw)["cases"]
    ops = lp.Ops(budget)
    for i in (0, 3, 4, 6, 7, 8):
        row = {"name": "original_feasible_law_"+str(i), "passed": False}
        records.append(row)
        a, b = prepared(fixtures[i]["input"], budget, old), prepared(fixtures[i]["input"], budget)
        counts = counts_for(a)
        if i == 0:
            counts = ((8, 0, 0, 0, 8),)
        if i == 3:
            counts = ((15, 0, 0, 0, 1), (1, 0, 0, 0, 15))
        av, ax = vector_from_latent(a, counts, ops)
        bv, bx = vector_from_latent(b, counts, ops)
        ar, br = old.verify_flow(a, av, ops), new.verify_flow(b, bv, ops)
        check(row["name"], ar["policy"] == br["policy"] and ar["moments"] == br["moments"]
              and ax == bx == br["full_public_x"] and a["histories"] == b["histories"])
        row.update(passed=True, old_dimensions=a["dimensions"], new_dimensions=b["dimensions"],
                   moments=lp.rational_json(br["moments"]))

    row = {"name": "all_four_h2_127_to_54", "passed": False}
    records.append(row)
    data = wide_fixture()
    p = prepared(data, budget)
    dims = p["dimensions"]
    check("exact wide source shape", len(p["nodes"]) == len(p["histories"]) == 82
          and len(p["groups"]) == 9 and len(p["collapsed"]) == 73
          and dims == {"variables": 54, "rows": 67, "nonzero": 325})
    m = len(p["matrix"].equal)+len(p["matrix"].greater)
    check("unchanged tableau cap", m*(p["matrix"].n+len(p["matrix"].greater)+2*m+1) == 15946)
    try:
        prepared(data, budget, old)
    except original.Exhausted as exc:
        if str(exc) != "public flow exceeds declared small LP domain":
            raise
    else:
        raise original.Invalid("old uneliminated 127-variable formulation unexpectedly accepted")
    counts = counts_for(p)
    vector, full_x = vector_from_latent(p, counts, ops)
    checked = new.verify_flow(p, vector, ops)
    lo = next(iter(p["collapsed"].values()))[4]
    rec = {"v": (lo,)*len(p["matrix"].equal), "lambda": (F(0),)*len(p["matrix"].greater),
           "value": lo}
    lifted = new.lift_and_verify_dual(p, rec, ops)
    check("full original primal and constant-reward dual",
          checked["full_public_x"] == full_x and lifted["value"] == lo
          and lifted["full_original_columns_checked"] == 127)
    row.update(passed=True, dimensions=dims, logical_full_variables=127,
               dual=lp.rational_json(lifted), full_x=lp.rational_json(full_x))
    wrong = dict(p)
    mat = p["matrix"]
    wrong["matrix"] = lp.Matrix(mat.n, mat.equal, mat.greater,
                                 tuple(x+1 for x in mat.lower), tuple(x+1 for x in mat.upper))
    bad = {"v": (lo+1,)*len(mat.equal), "lambda": (F(0),)*len(mat.greater), "value": lo+1}
    lp.verify_dual(wrong["matrix"], bad["v"], bad["lambda"], ops)
    try:
        new.lift_and_verify_dual(wrong, bad, ops)
    except original.Invalid as exc:
        check("changed reduced cost rejected by original columns", "full original" in str(exc))
    else:
        raise original.Invalid("incorrect reduced objective escaped original-column check")

    row = {"name": "zero_text_support_exact_farkas", "passed": False}
    records.append(row)
    impossible = prepared(wide_fixture(F(0), F(1, 4)), budget)
    mat = impossible["matrix"]
    certificate = {"v": (F(0),)*len(mat.equal),
        "lambda": (F(0),)*len(impossible["u_index"])+(F(1), F(0), F(0), F(0)),
        "value": F(1, 4)}
    lifted = new.lift_and_verify_dual(impossible, certificate, ops, True)
    check("same full support Farkas RHS", lifted["value"] == F(1, 4)
          and lifted["full_original_columns_checked"] == 127)
    row.update(passed=True, full_farkas=lp.rational_json(lifted))

    row = {"name": "pure_terminal_population_keeps_constant_value", "passed": False}
    records.append(row)
    data = wide_fixture()
    data.update(horizon=1, floor_scope="population", floor=[["1", "2"]]*4,
        roots=[{"node": 0, "public_initial_hex": "61", "weight": ["1", "2"]},
               {"node": 1, "public_initial_hex": "62", "weight": ["1", "2"]}],
        nodes=[{"kind": "terminal", "status": "complete", "reward_q32_raw": 0,
                "qualities": [["0", "1"]]*4},
               {"kind": "terminal", "status": "complete", "reward_q32_raw": 1 << 32,
                "qualities": [["1", "1"]]*4}])
    a, b = prepared(data, budget, old), prepared(data, budget)
    av, ax = vector_from_latent(a, (), ops)
    bv, bx = vector_from_latent(b, (), ops)
    ar, br = old.verify_flow(a, av, ops), new.verify_flow(b, bv, ops)
    check("root terminal has positive nonzero partition and no actions",
          b["matrix"].n == 2 and not b["u_index"] and ar["moments"] == br["moments"]
          and br["moments"][:4] == (F(1, 2),)*4 and 0 < br["moments"][4] <= br["moments"][5]
          and ax == bx == br["full_public_x"])
    row.update(passed=True, moments=lp.rational_json(br["moments"]))

    row = {"name": "new_driver_requires_full_Farkas", "passed": False}
    records.append(row)
    import public_floor_lp_terminal_v2 as driver
    result = driver.solve(original.canonical(wide_fixture(F(0), F(1, 4))), budget)
    row["result"] = result
    if result["status"] == "unknown_resource":
        raise original.Exhausted("V2 integration test stopped within original shared budget")
    check("driver global infeasibility requires original full-column check",
          result["status"] == "continuous_infeasible_exact"
          and result["discrete_feasibility"] == "infeasible"
          and result["full_farkas"] is not None
          and result["full_farkas"]["full_original_columns_checked"] == 127)
    row["passed"] = True
    return {"schema": "hepta.terminal-flow-elimination-proposed-tests.v2",
            "passed": True, "records": records, "original_fixture_bytes_unchanged": True,
            "model_execution": False, "production_provenance_claimed": False}
