"""Evaluate the changed actual policy with original NDU primitives and a retained comparison."""
from fractions import Fraction
import common_clock_reference as phase
from english_pair_math import need

def pair(x):
    return [str(x.numerator), str(x.denominator)]

def public(value, risk, terminal):
    return {"value": [pair(value[0]), pair(value[1])],
        "risk": [pair(x) for x in risk], "mean_terminal_utility": pair(terminal)}

def rational(x):
    need(type(x) is list and len(x) == 2 and all(type(v) is str for v in x),
         "retained rational fields")
    y = Fraction(int(x[0]), int(x[1]))
    need(pair(y) == x, "canonical rational")
    return y

def mix(children):
    total = sum(n for n, _ in children)
    need(0 < total <= 64 and all(type(n) is int and n > 0 for n,_ in children),
         "positive actual conditional masses")
    return sum(n*x for n,x in children)/total

def evaluate(actual, retained, tick, output):
    need(actual["complete"] and type(output) is dict and not output, "complete actual lifecycle")
    nodes, work, memo = actual["nodes"], phase.meter(), {}
    output.update(schema="hepta.updated-actor-lifecycle.ndu.v1", complete=False,
                  work=work, nodes={}, prefix_R=[], prefix_L=[],
                  policy_optimization_calls=0, oracle_calls=0, foreign_PhaseGraph_created=False)
    def solve(gid):
        if gid in memo: return memo[gid]
        tick()
        node = nodes[gid]
        if node["kind"] == "terminal":
            rows = node["terminal_assessments"]
            need(len(rows) == len(node["support"]), "one independently assessed terminal per world")
            mean = mix([(1, rational(row["utility"])) for row in rows])
            risk = tuple(mix([(1, Fraction(row["risk"][j])) for row in rows]) for j in (0,1))
            answer = (mean,mean), risk, mean
        elif node["kind"] == "choice":
            need(len(node["transitions"]) == 1, "one actually selected deterministic action")
            child, count = next(iter(node["transitions"].items()))
            need(count == len(node["support"]), "same actual selection for public state")
            answer = solve(child)
        else:
            need(node["kind"] == "service", "actual node kind")
            children = [(n,solve(c)) for c,n in node["transitions"].items()]
            need(sum(n for n,_ in children) == len(node["support"]), "complete actual successor mass")
            answer = combine(children, tuple(node["held_p"]), node["duration"])
        memo[gid] = answer
        summary = public(*answer)
        if gid in retained["nodes"]:
            expected = {k: retained["nodes"][gid][k] for k in
                        ("value","risk","mean_terminal_utility")}
            summary["retained_comparison"] = {"reference": expected, "equal": summary == expected}
        output["nodes"][gid] = summary
        return answer
    def combine(children, p=None, duration=None):
        value_children = [(n,x[0]) for n,x in children]
        value = (phase.conditional_mean(work, value_children) if p is None else
                 phase.late_backup(work,p,duration,value_children))
        risk = tuple(mix([(n,x[1][j]) for n,x in children]) for j in (0,1))
        terminal = mix([(n,x[2]) for n,x in children])
        return value,risk,terminal
    roots = actual["roots"]
    need(sum(n for _,n in roots) == 64, "same full root law")
    output["postprefix"] = public(*combine([(n,solve(g)) for g,n in roots]))
    right = {}
    for gid,count in roots:
        event_ids = tuple(nodes[gid]["events"])
        need(len(event_ids) == 3, "two retained prefix returns")
        right.setdefault(event_ids[:2],[]).append((count,solve(gid),gid))
    left = {}
    for key,children in right.items():
        answer = combine([(n,x) for n,x,_ in children], (0,0),1)
        mass = sum(n for n,_,_ in children)
        output["prefix_R"].append({"visible":list(key),"mass":mass,
            "children":[[g,n] for n,_,g in children],"result":public(*answer)})
        left.setdefault(key[:1],[]).append((mass,answer))
    initial = []
    for key,children in left.items():
        answer = combine(children,(0,0),1)
        mass = sum(n for n,_ in children)
        output["prefix_L"].append({"visible":list(key),"mass":mass,"result":public(*answer)})
        initial.append((mass,answer))
    output["episode"] = public(*combine(initial))
    need(set(memo) == set(nodes), "all and only actual reached nodes evaluated")
    reference = retained["episode"]["queried"]
    current = output["episode"]
    delta = [rational(current["value"][0]) - rational(reference["value"][1]),
             rational(current["value"][1]) - rational(reference["value"][0])]
    risk_delta = [rational(current["risk"][j]) - rational(reference["risk"][j])
                  for j in (0,1)]
    output["comparison"] = {"reference_episode": reference,
        "candidate_minus_reference_interval": [pair(x) for x in delta],
        "risk_delta": [pair(x) for x in risk_delta],
        "value_strictly_better": delta[0] > 0,
        "value_strictly_worse": delta[1] < 0,
        "risk_componentwise_nonincreasing": all(x <= 0 for x in risk_delta),
        "candidate_satisfies_frozen_zero_risk_constraint": all(rational(x) == 0 for x in current["risk"]),
        "production_adopted": False}
    work["complete"] = True
    output.update(complete=True, prefix_duration=2, postprefix_deadline=9,
        prefix_encoder_forwards=0, prefix_uses_frozen_actual_returns=True,
        prefix_fee_already_in_terminal_cost=True, actual_reached_nodes=len(nodes),
        evaluated_law="same frozen FIT64 law; actual updated policy; no equality assumed")
    return output
