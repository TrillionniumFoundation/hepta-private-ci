"""New CE Bellman on saved public nodes; no original solver or fixture import."""
from fractions import Fraction as F
from ce_math import WORK, dec, exp, ln

def graph(profile):
    nodes = {}
    for raw in profile["nodes"]:
        n = dict(raw)
        n["budget"] = tuple(F(x) for x in n["budget"])
        n["payoff"] = None if n["payoff"] is None else F(n["payoff"])
        actions = []
        for raw_a in n["actions"]:
            a = dict(raw_a)
            outcomes, receipts = [], {}
            for raw_o in a["outcomes"]:
                o = dict(raw_o)
                o.update(probability=F(o["probability"]), flow=F(o["flow"]),
                         charge=tuple(F(x) for x in o["charge"]))
                assert o["probability"] >= 0 and o["duration"] >= 0
                assert all(x >= 0 for x in o["charge"])
                public_result = (o["child"], o["duration"], o["charge"], o["flow"])
                assert receipts.setdefault(o["receipt"], public_result) == public_result
                outcomes.append(o)
            assert sum(o["probability"] for o in outcomes) == 1
            a["outcomes"] = outcomes
            actions.append(a)
        n["actions"] = actions
        assert n["key"] not in nodes
        nodes[n["key"]] = n
    assert 0 < F(profile["beta"]) <= 1
    assert profile["root"] in nodes
    assert all(o["child"] in nodes for n in nodes.values()
               for a in n["actions"] for o in a["outcomes"])
    return dict(name=profile["name"], root=profile["root"],
                beta=F(profile["beta"]), nodes=nodes)

def reduction(rows, gamma):
    assert sum(p for p, _ in rows) == 1
    if gamma == 0:
        return sum(dec(p)*v for p, v in rows)
    powers = [-gamma*v for _, v in rows]
    peak = max(powers)
    log_moment = peak+ln(sum(dec(p)*exp(z-peak)
                             for (p, _), z in zip(rows, powers)))
    return -log_moment/gamma

def solve(g, gamma0, mode="dynamic"):
    assert mode in ("dynamic", "absolute", "wrong") and gamma0 >= 0
    WORK["bellman_roots"] += 1
    nodes, beta = g["nodes"], g["beta"]
    horizon = nodes[g["root"]]["remaining"]
    memo, active = {}, set()
    def visit(key):
        if key in memo:
            return memo[key]
        assert key not in active, "cycle"
        active.add(key)
        WORK["bellman_nodes"] += 1
        n = nodes[key]
        elapsed = horizon-n["remaining"]
        best = None
        if n["remaining"] >= 0 and all(x >= 0 for x in n["budget"]):
            if n["committed"]:
                assert not n["actions"] and n["mask"] == 3 and n["payoff"] is not None
                power = horizon if mode == "absolute" else n["remaining"]
                best = (dec(beta**power*n["payoff"]), {})
            else:
                for a in n["actions"]:
                    rows, policy, valid = [], {key: a["name"]}, True
                    if a["stop"] and n["mask"] != 3:
                        continue
                    for o in a["outcomes"]:
                        if o["probability"] == 0:
                            continue
                        child = nodes[o["child"]]
                        charge, duration = o["charge"], o["duration"]
                        good = (len(charge) == len(n["budget"]) and
                                all(c <= b for c, b in zip(charge, n["budget"])) and
                                duration <= n["remaining"] and
                                child["remaining"] == n["remaining"]-duration and
                                child["budget"] == tuple(b-c for b, c in zip(n["budget"], charge)) and
                                ((a["stop"] and child["committed"]) or
                                 (not a["stop"] and duration >= 1 and not child["committed"])))
                        continuation = visit(o["child"]) if good else None
                        if continuation is None:
                            valid = False
                            break
                        value, child_policy = continuation
                        for k, choice in child_policy.items():
                            assert k not in policy or policy[k] == choice
                            policy[k] = choice
                        if mode == "absolute":
                            payoff = dec(beta**elapsed*o["flow"])+value
                        else:
                            payoff = dec(o["flow"])+dec(beta**duration)*value
                        rows.append((o["probability"], payoff))
                    if valid:
                        gamma = gamma0*dec(beta**elapsed) if mode == "dynamic" else gamma0
                        value = reduction(rows, gamma)
                        if best is None or value > best[0]:
                            best = (value, policy)
        active.remove(key)
        memo[key] = best
        return best
    result = visit(g["root"])
    return result
