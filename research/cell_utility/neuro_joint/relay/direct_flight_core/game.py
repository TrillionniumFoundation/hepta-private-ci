"""New accounting only. Never load raw business data or infer new buyer outcomes."""
from math import lcm
from .verify import ORDERS, BITS, FULL, require, shapley, closure
from .solve import FEES, RULES, settle


def plus(rows):
    return [sum(v) for v in zip(*rows, strict=True)]


def read_deployment(offers, short):
    table = offers["values"]
    require(len(table) == 256, "all subsets")
    for g, u, d, _, _, v in table:
        require(min(g, u, d) >= 0 and v == 9000*g-u-d, "paid calls and delivery")
    g, u, d, _, _, v = table[-1]
    require(short["before"] == v, "same full price benefit")
    fees = dict(gross=10000*g, tool=1000*g, up=u, down=d, none=0,
                absolute=short["lengths"]["absolute"][3], context=short["lengths"]["context"][3])
    values = [r[-1] for r in table]
    phi = shapley(values)
    require(phi == [row[2] for row in offers["shares"]], "stored actual signed allocation")
    return dict(v=values, fees=fees, phi=phi, hit=[r[0] for r in table])


def combine(panels, dynamic):
    keys = panels[0]["fees"]
    cash = {key: sum(p["fees"][key] for p in panels) for key in keys}
    rewards = plus([p["phi"] for p in panels])
    v = plus([closure(p["v"]) if dynamic else p["v"] for p in panels])
    return v, cash, rewards


def multiplicity(panels, disjoint, dynamic):
    """Count repeated promises on the same buyer. Do not interpret as extra hits."""
    duplicated = 0
    for p in panels:
        union = claimed = 0
        for s in disjoint:
            active = s
            if dynamic:
                active = max((k for k in range(256) if not k & ~s),
                             key=lambda k: (p["v"][k], -k.bit_count(), -k))
            union |= active
            claimed += p["hit"][active]
        require(claimed >= p["hit"][union], "coverage")
        duplicated += claimed-p["hit"][union]
    return duplicated


def package(panels, dynamic=False):
    v, cash, phi = combine(panels, dynamic)
    result = settle(v, cash, phi)
    result["active_choices"] = dynamic
    result["duplicate_packing"] = multiplicity(panels, result["packing"], dynamic)
    result["duplicate_single"] = multiplicity(panels, [f for f in BITS if v[f] > 0], dynamic)
    return result


def summarize(items):
    scale = lcm(*(row["scale"] for row in items))

    def scaled(key, fee=None):
        result = []
        for p in items:
            values = p[key] if fee is None else p[key][fee]
            result.append([z*(scale//p["scale"]) for z in values])
        return plus(result)

    y = scaled("target")
    costs = {k: sum(p["fees"][k] for p in items) for k in items[0]["fees"]}
    supplements = [scaled("supplement", i) for i in range(len(FEES))]
    free = [[sum(p["supplement"][i][j] == 0 for p in items)
             for j in range(len(RULES))] for i in range(len(FEES))]
    return dict(fees=costs, net=sum(p["net"] for p in items), scale=scale, target=y,
                supplement=supplements, free=free, duplicate_single=sum(p["duplicate_single"] for p in items),
                duplicate_packing=sum(p["duplicate_packing"] for p in items),
                packed=sum(p["packed"] for p in items),
                signed_worst=[sum(p[k][1] > 0 for p in items) for k in ("signed_worst", "clip_worst")],
                signed_negative=sum(len(p["negative"]) for p in items))


def study(offers, short):
    panels = [read_deployment(a, b) for a, b in zip(offers, short, strict=True)]
    require(len(panels) == 17, "prior and sixteen")
    old, data = panels[:1], panels[1:]
    each = [package([p]) for p in data]
    fixed = package(data)
    flexible = package(data, True)
    separate = summarize(each)
    lo, mid, hi = fixed, flexible, separate
    for a, b in ((lo, mid), (mid, hi)):
        require(a["target"][2]*b["scale"] <= b["target"][2]*a["scale"], "commitments")
    return dict(prior=package(old), panels=each, separate=separate, fixed=fixed, flexible=flexible)
