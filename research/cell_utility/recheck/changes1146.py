"""Recount three independent circuit and observation experiments from changed objects."""
from collections import Counter
from hashlib import sha256
import json
import sys

from .changes1115 import changes, need, HERE, git

CIRCUIT = "53696eae"
FLIGHT = "e819b368"
ARMS = ("n1", "n2", "n4", "n8", "n16", "normal", "visited", "balanced")


def tally(panels, k, arm, n):
    rows = [world[k][arm] for world in panels]
    need(all(len(row) == n for row in rows))
    answer = []
    for method in zip(*rows, strict=True):
        for hits, steps, repairs, bad in method:
            need(all(type(t) is int and t >= 0 for t in (hits, steps, repairs, bad)))
            need(0 <= hits <= 512 and 512+2*hits <= steps-repairs <= 1536)
            need(512-hits <= repairs and bad <= steps)
        answer.append(sum(x[0] for x in method))
    return answer


def recovery(panels, stated):
    need(len(panels) == 32 and all(set(x) == set(ARMS) for x in panels))
    totals = {arm: [tally(panels, arm, test, 6)[0] for test in (1, 2)] for arm in ARMS}
    need(totals == stated["totals"], "recovery totals")
    gaps, feedback = [], []
    for world in panels:
        base = world["n8"][1]
        gaps.append([base[0][0]-v[0] for v in base[1:5]])
        feedback.append(world["visited"][2][0][0]-world["normal"][2][0][0])
    delta = list(map(sum, zip(*gaps, strict=True)))
    wins, positive = sum(min(x) > 0 for x in gaps), sum(x > 0 for x in feedback)
    checks = dict(route_sum=delta, wins_all=wins, route_pass=min(delta)>0 and wins>=28,
                  feedback_sum=sum(feedback), feedback_wins=positive,
                  feedback_pass=sum(feedback)>0 and positive>=24)
    need(checks == stated["comparisons"], "recovery contrasts")
    return dict(totals=totals, contrasts=checks)


def growth(doc):
    need(doc["order"] == ["pair", "table", "compiled", "kernel", "bp"])
    result = {}
    for kind in ("composable", "counterexample"):
        worlds = doc[kind]["panels"]
        need(len(worlds) == 16)
        scores = {}
        for mode in (1, 2):
            hits = tally(worlds, "p43", mode, 5)
            gaps = [p["p43"][mode][2][0]-p["p43"][mode][1][0] for p in worlds]
            need(sum(gaps) == hits[2]-hits[1])
            scores[str(mode)] = dict(totals=hits, gaps=gaps, gain=sum(gaps),
                                     wins=sum(g>0 for g in gaps), losses=sum(g<0 for g in gaps))
        result[kind] = scores
    return result


def sequential(doc, claimed):
    rows = doc["runs"]
    need(len(rows) == 96 and all(len(x) == 4 for x in rows))
    sizes, rejects = [], []
    for col, summary in zip(zip(*rows, strict=True), doc["by_case"], strict=True):
        need(all(0 <= err <= n and accepted in (0,1) for n,err,accepted in col))
        sizes.append(sum(x[0] for x in col))
        rejects.append(sum(1-x[2] for x in col))
        need(summary["observations"] == sizes[-1] and summary["accepted"] == 96-rejects[-1])
    need(sizes == claimed["observations_by_condition"] and rejects == claimed["rejections_by_condition"])
    need(sum(sizes) == claimed["sequential_observations"] and claimed["verdicts"] == 384)
    need(claimed["decisions_eligible_for_payment"] == 0)
    return dict(observations=sizes, rejected=rejects, eligible=0)


def paid(raw, public):
    summary = json.loads(raw("paid_result.json"))
    need(sha256(raw("paid_result.json")).hexdigest() == public["result"])
    data = {}
    counts = Counter()
    for name, digest in summary["files"].items():
        content = raw(name)
        need(sha256(content).hexdigest() == digest)
        panel = json.loads(content)
        data[name[5:-5]] = panel
        for record in panel.values():
            parts = record["parts"]
            need(len(parts) == 4)
            for field in ("n", "calls", "reference", "fifths"):
                need(record["total"][field] == sum(p[field] for p in parts))
            for p in parts:
                need(p["reference"] == 2*p["n"] and p["n"] <= p["calls"] <= p["reference"])
                need(p["fifths"] == 5*p["ok"] - p["calls"])
                counts.update({field:p[field] for field in ("n","calls","reference")})
    need(dict(counts) == summary["evaluation"] == public["evaluation"])
    margins = {}
    base = ("stop", "always", "sample", "bucket", "cut")
    for direction in ("forward", "reverse"):
        for j in range(8):
            key = direction+"_"+str(j)
            table = {**data[direction+"_fixed"], **data[key]}

            def score(a, i):
                return (table[a]["total"] if i == -1 else table[a]["parts"][i])["fifths"]

            delta = [score("serve",i)-max(score(a,i) for a in base) for i in range(-1,4)]
            gate = dict(total=delta[0], parts=delta[1:], passed=min(delta)>0)
            need(gate == summary["gates"][key])
            margins[key] = gate
    need(len(margins) == len(summary["gates"]) == 16 and len(data) == 18)
    return dict(counts=dict(counts), passed=sum(g["passed"] for g in margins.values()), gates=margins)


def main(hepta, chain):
    refs = json.loads((HERE/"changes1146_refs.json").read_bytes())
    h, data = changes(hepta, refs["hepta"], "13dadd22")
    c, bridge = changes(chain, refs["chain"], "6d298b83")

    def one(mapping, ref, filename):
        path, = [name for k,name in mapping if k == ref and name.endswith("/"+filename)]
        return path

    def flight(filename):
        path = one(data, FLIGHT, filename)
        return git(hepta, "show", refs["hepta"][FLIGHT][1]+":"+path)

    def source(name):
        return data[CIRCUIT, one(data, CIRCUIT, name)]

    def public(name, key="afd61b6e"):
        return bridge[key, one(bridge, key, name)]

    results = public("recovery.json")
    comparison = {s: recovery(source("order"+s+".json"), results[s]) for s in ("2","3")}
    return dict(hepta=h, chain=c, growth=growth(source("growth_results.json")),
                recovery=comparison, stopping=sequential(source("sequential_result.json"),
                                                        public("stopping.json")),
                paid=paid(flight, public("paid_check.json", "9195f229")))


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:]), sort_keys=True, indent=2))
