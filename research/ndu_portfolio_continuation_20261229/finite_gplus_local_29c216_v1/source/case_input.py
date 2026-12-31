"""Shared exact input/graph validation only; no Bellman or risk evaluation."""
from fractions import Fraction as F
import hashlib
import json
import re

INPUT_BYTES = 37151
INPUT_SHA256 = "06d1a5a17a5a0f45dab6ee7ef5a773bc406435cfe7768c47c52c5d55846395e8"
IDS = ("two_stage_reset", "own_vs_optimal", "truncated_zero_nominal", "noop_discount",
       "branch_cost_inside", "terminal_reset", "beta_zero_full_graph", "exact_support_boundary")
POLICIES = (32, 4, 2, 2, 3, 4, 32, 2)
TARGET = "ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1"


def need(ok, message):
    if ok is not True:
        raise ValueError(message)


def fields(x, names):
    need(type(x) is dict and set(x) == set(names), "Complete exact input fields")


def integer(x, low, high):
    need(type(x) is int and low <= x <= high, "Strict bounded integer")
    return x


def rational(x):
    need(type(x) is list and len(x) == 2 and all(type(y) is str and len(y) <= 20 for y in x),
         "Two original rational decimal strings")
    a, b = int(x[0]), int(x[1])
    need(str(a) == x[0] and str(b) == x[1] and b > 0, "Canonical integer strings")
    q = F(a, b)
    need(q.numerator == a and q.denominator == b, "Reduced rational")
    return q


def name(x):
    need(type(x) is str and re.fullmatch(r"[A-Za-z0-9_]{1,48}", x) is not None, "Finite identifier")
    return x


def fee(x):
    q = rational(x)
    need(0 <= q <= 1, "Nonnegative bounded utility fee")
    return q


def prepare(case):
    fields(case, ("id", "h", "rho", "beta", "gamma", "horizon", "fuel", "requests", "nodes"))
    cid = name(case["id"])
    h, rho, beta, gamma = (rational(case[k]) for k in ("h", "rho", "beta", "gamma"))
    need(h > 0 and rho >= 0 and 0 <= beta <= 4 and gamma == 1 / (1 + rho * h),
         "Fixed risk h/beta and discount identity")
    horizon, fuel = integer(case["horizon"], 0, 2), integer(case["fuel"], 0, 1)
    need(type(case["nodes"]) is list and 2 <= len(case["nodes"]) <= 12, "Bounded complete graph")
    nodes = {}
    for item in case["nodes"]:
        fields(item, ("id", "n", "k", "b", "clock", "quality", "actions"))
        key = name(item["id"])
        need(key not in nodes, "Unique node")
        n, k, b = integer(item["n"], 0, horizon), integer(item["k"], 0, fuel), integer(item["b"], 0, 16)
        clock, quality = rational(item["clock"]), rational(item["quality"])
        need(clock == (horizon - n) * h and -1 <= quality <= 0, "Physical clock and fixed quality")
        need(type(item["actions"]) is list and 1 <= len(item["actions"]) <= 3, "Full legal mask")
        actions, seen = [], set()
        for raw in item["actions"]:
            need(type(raw) is dict and "kind" in raw, "Typed action")
            kind = raw["kind"]
            if kind == "stop":
                fields(raw, ("id", "kind", "fee", "units"))
                action = dict(id=name(raw["id"]), kind=kind, fee=fee(raw["fee"]),
                              units=integer(raw["units"], 0, 4))
            elif kind == "reset":
                fields(raw, ("id", "kind", "fee", "units", "child"))
                action = dict(id=name(raw["id"]), kind=kind, fee=fee(raw["fee"]),
                              units=integer(raw["units"], 0, 4), child=name(raw["child"]))
                need(k > 0, "Reset consumes fuel")
            elif kind == "flow":
                fields(raw, ("id", "kind", "pre_fee", "pre_units", "atoms"))
                need(n > 0 and type(raw["atoms"]) is list and 1 <= len(raw["atoms"]) <= 4,
                     "Flow consumes a time layer and retains every atom")
                atoms, atom_ids = [], set()
                for r in raw["atoms"]:
                    fields(r, ("id", "child", "p", "post_fee", "post_units"))
                    aid = name(r["id"])
                    need(aid not in atom_ids, "Unique atom slot; repeated child allowed")
                    atom_ids.add(aid)
                    p = rational(r["p"])
                    need(p >= 0, "Nominal probability")
                    atoms.append(dict(id=aid, child=name(r["child"]), p=p,
                                      post_fee=fee(r["post_fee"]),
                                      post_units=integer(r["post_units"], 0, 4)))
                need(sum((a["p"] for a in atoms), F(0)) == 1, "Normalized law")
                action = dict(id=name(raw["id"]), kind=kind, atoms=atoms,
                              pre_fee=fee(raw["pre_fee"]), pre_units=integer(raw["pre_units"], 0, 4))
            else:
                raise ValueError("Unknown action")
            need(action["id"] not in seen, "Unique action")
            seen.add(action["id"])
            actions.append(action)
        need(actions[0]["kind"] == "stop" and actions[0]["id"] == "Stop" and
             sum(a["kind"] == "stop" for a in actions) == 1, "Exactly one first Stop")
        nodes[key] = dict(id=key, n=n, k=k, b=b, clock=clock, quality=quality, actions=actions)
    for node in nodes.values():
        for a in node["actions"]:
            if a["kind"] == "stop":
                need(a["units"] <= node["b"], "Stop resource reserved")
            elif a["kind"] == "reset":
                need(a["child"] in nodes, "Complete reset child")
                child = nodes[a["child"]]
                need(child["n"] == node["n"] and child["k"] == node["k"] - 1 and
                     child["clock"] == node["clock"] and child["b"] == node["b"] - a["units"],
                     "Reset fuel/clock/nonrefund debit")
            else:
                for atom in a["atoms"]:
                    need(atom["child"] in nodes, "All children, including nominal zeros")
                    child = nodes[atom["child"]]
                    need(child["n"] == node["n"] - 1 and child["k"] == node["k"] and
                         child["clock"] == node["clock"] + h and
                         child["b"] == node["b"] - a["pre_units"] - atom["post_units"],
                         "Flow clock/fuel/path debit")
    need(type(case["requests"]) is list and len(case["requests"]) == 2, "Two fixed requests")
    requests, seen = [], set()
    for raw in case["requests"]:
        fields(raw, ("id", "root", "weight", "setup_fee"))
        rid, root = name(raw["id"]), name(raw["root"])
        need(rid not in seen and root in nodes and rational(raw["weight"]) == F(1, 2),
             "Fixed external mu")
        seen.add(rid)
        need(nodes[root]["n"] == horizon and nodes[root]["k"] == fuel and nodes[root]["clock"] == 0,
             "Initial clock and fuel")
        requests.append(dict(id=rid, root=root, weight=F(1, 2), setup_fee=fee(raw["setup_fee"])))
    reached, pending = set(), [r["root"] for r in requests]
    while pending:
        key = pending.pop()
        if key in reached:
            continue
        reached.add(key)
        for a in nodes[key]["actions"]:
            if a["kind"] == "reset":
                pending.append(a["child"])
            elif a["kind"] == "flow":
                pending.extend(x["child"] for x in a["atoms"])
    need(reached == set(nodes), "All-action reachable graph, including nominal-zero edges")
    count = 1
    for node in nodes.values():
        count *= len(node["actions"])
    need(count <= 128, "Complete policy product, no truncation")
    return dict(id=cid, h=h, rho=rho, beta=beta, gamma=gamma, horizon=horizon, fuel=fuel,
                nodes=nodes, requests=requests, policy_count=count)


def read_fixed(raw):
    need(type(raw) is bytes and len(raw) == INPUT_BYTES and
         hashlib.sha256(raw).hexdigest() == INPUT_SHA256, "Full fixed input bytes")
    def pairs(items):
        result = {}
        for key, value in items:
            need(type(key) is str and key not in result, "No duplicate JSON key")
            result[key] = value
        return result
    def reject(_):
        raise ValueError("No floating or nonfinite JSON number")
    obj = json.loads(raw.decode("ascii"), object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)
    fields(obj, ("schema", "target_identity", "tolerance", "registered_cases", "policy_counts", "cases"))
    need(obj["schema"] == "ndu.gplus.finite-control.fixed-suite.v1" and
         obj["target_identity"] == TARGET and obj["registered_cases"] == list(IDS) and
         type(obj["policy_counts"]) is list and all(type(x) is int for x in obj["policy_counts"]) and
         obj["policy_counts"] == list(POLICIES), "Exact suite registration")
    tolerance = rational(obj["tolerance"])
    need(tolerance == F(1, 1000) and type(obj["cases"]) is list and len(obj["cases"]) == 8,
         "Fixed tolerance and eight cases")
    prepared = [prepare(c) for c in obj["cases"]]
    need(tuple(c["id"] for c in prepared) == IDS and
         tuple(c["policy_count"] for c in prepared) == POLICIES, "All 81 policies registered")
    return obj, prepared, tolerance
