from itertools import product
from fractions import Fraction

from ..direct_flight.simulator import check, digest
from ..direct_flight_core.solve import propose
from ..direct_flight_core.verify import verify
from .grant import run, funds, POLICIES, FEES, RATES, NONE


def strong_game(wins, prior):
    return [9000*sum(n for i, n in enumerate(wins) if s >> i & 1)-v[1]-v[2]
            for s, v in enumerate(prior["values"])]


def complete(route, prior, fees):
    v = strong_game(route["wins"], prior)
    g, u, d, _, _, actual = prior["values"][-1]
    check(sum(route["wins"]) == g and v[-1] == actual, "all public purchases")
    cert = propose(v)
    need = verify(v, cert)
    check(actual <= need <= 9000*g, "strong promise bounds")
    account = [funds(route, g, u+d, fees[k]) for k in FEES]
    return dict(route=route, certificate=cert, funds=account, demand=str(need),
                strong=[str(need-actual)]+[str(need-item["budget"]) for item in account])


def sensitivity(days, outcomes, policy, sellers, prior, fees):
    g, u, d = prior["values"][-1][:3]
    rows = []
    for mask in range(256):
        route = run(days, outcomes, policy, **{"sellers" if sellers else "buyers": mask})
        for owner in route["owners"]:
            if sellers and owner != NONE:
                check(mask >> owner & 1, "consenting grant")
        count = sum(route["wins"])
        wire = sum(route["wire"])
        costs = [funds(route, g, u+d, fees[k]) for k in FEES]
        rows.append([count, route["attempts"], wire]+[x for p in costs for x in p["missing"]])
    check(rows[0][0] == 0 and rows[-1][0] == g, "refusal endpoints")
    groups = []
    for n in range(9):
        data = [row for i, row in enumerate(rows) if i.bit_count() == n]
        sums = list(map(sum, zip(*data, strict=True)))
        groups.append(sums)
    return dict(groups=groups, rows_hash=digest(rows), zero=rows[0], full=rows[-1])


def compare(days, outcomes, prior, fees):
    events = [e for items, _ in days for e in items]
    options = [tuple(s for _, s, _ in e.offers) for e in events]
    g, u, d, scans, waits, _ = prior["values"][-1]
    check(all(outcomes.values()) and len(events) == len(outcomes) == g, "one success per paid right")
    policies = {}
    for name in POLICIES:
        route = run(days, outcomes, name)
        item = complete(route, prior, fees)
        for role in ("buyers", "sellers"):
            item[role] = sensitivity(days, outcomes, name, role == "sellers", prior, fees)
        policies[name] = item
    # No policy sees these alternatives when selecting its own award.
    all_choices = []
    for choices in product(*options):
        route = run(days, outcomes, "first", chosen=choices)
        check(route["owners"] == list(choices), "assignment")
        all_choices.append(complete(route, prior, fees))
    for item in policies.values():
        check(any(v["route"] == item["route"] for v in all_choices), "admissible causal policy")
    return dict(options=options, paid=g, wire=u+d, scans=scans, waits=waits, fees=fees,
                policies=policies, all_choices=all_choices)


def total(rows):
    return list(map(sum, zip(*rows, strict=True)))


def summarize(panels):
    out = dict(paid=sum(p["paid"] for p in panels), wire=sum(p["wire"] for p in panels),
               scans=sum(p["scans"] for p in panels), waits=sum(p["waits"] for p in panels),
               fees=[sum(p["fees"][k] for p in panels) for k in FEES],
               contests=sum(len(row) > 1 for p in panels for row in p["options"]),
               differing=sum(p["policies"]["first"]["route"]["owners"] != p["policies"]["history"]["route"]["owners"]
                             for p in panels),
               choices=sum(len(p["all_choices"]) for p in panels))
    for name in (*POLICIES, "hindsight"):
        groups = [p["all_choices"] if name == "hindsight" else [p["policies"][name]] for p in panels]
        best = []
        for j in range(len(FEES)):
            rows = [[min(x["funds"][j]["missing"][k] for x in group) for k in range(len(RATES))] for group in groups]
            caps = [max(x["funds"][j]["cap"] for x in group) for group in groups
                    if group[0]["funds"][j]["sales"]]
            best.append(dict(total=total(rows), free=[v.count(0) for v in zip(*rows, strict=True)],
                             caps=[min(caps), max(caps)] if caps else []))
        strong = [str(sum(min(Fraction(x["strong"][k]) for x in group) for group in groups))
                  for k in range(1+len(FEES))]
        out[name] = dict(funds=best, strong=strong)
        if name in POLICIES:
            out[name]["wins"] = total(g[0]["route"]["wins"] for g in groups)
            out[name]["wire"] = total(g[0]["route"]["wire"] for g in groups)
            for role in ("buyers", "sellers"):
                out[name][role] = total(g[0][role]["zero"] for g in groups)
                out[name][role+"_sum"] = total(row for g in groups for row in g[0][role]["groups"])
    return out
