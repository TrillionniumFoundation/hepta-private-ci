"""Finite-law base values and full reverse value adjoint. SOURCE_ONLY."""
from fractions import Fraction as Q
from rational_jet import DIMENSION, MAX_BITS

ROLES = ("law", "cost", "discount", "reward", "h_direct", "terminal")

def bounded(x):
    x = Q(x)
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise ArithmeticError("finite-law rational bit cap")
    return x

def primal(graph):
    values = {name: leaf.value for name, leaf in graph["leaves"].items()}
    records = {}
    work = dict(risk_base_evaluations=0, linear_H_divisions=0, atoms=0,
                isqrt_calls=0, H_root_calls=0, model_calls=0)
    for node in graph["nodes"]:
        name = node["name"]
        if name in values:
            raise ValueError("unique topological node")
        lengths = {len(node[key]) for key in ("children", "p", "cost", "gamma")}
        if len(lengths) != 1 or not 1 <= len(node["p"]) <= 8:
            raise ValueError("complete finite event arrays")
        p = tuple(x.value for x in node["p"])
        if any(x <= 0 for x in p) or sum(p, Q(0)) != 1:
            raise ValueError("fixed positive normalized law")
        if any(sum((x.derivative[j] for x in node["p"]), Q(0)) != 0
               for j in range(DIMENSION)):
            raise ValueError("full law Jacobian is tangent")
        y = tuple(bounded(g.value * values[child] - c.value)
                  for child, c, g in zip(node["children"], node["cost"], node["gamma"]))
        beta, delta, psi = node["beta"], node["delta"], node["declared_psi"]
        if beta < 0 or delta <= 0 or psi <= 0:
            raise ValueError("fixed risk profile")
        mu = bounded(sum((mass * yi for mass, yi in zip(p, y)), Q(0)))
        v = bounded(sum((mass * (yi - mu) * (yi - mu)
                         for mass, yi in zip(p, y)), Q(0)))
        if psi * psi != 1 + v / delta:
            raise ValueError("predeclared radical square mismatch")
        if beta * (max(y) - min(y)) > 1:
            raise ValueError("declared point is outside sufficient monotone box")
        q = tuple(bounded(mass * (1 - beta * (yi - mu) / psi))
                  for mass, yi in zip(p, y))
        ell = tuple(bounded((yi - mu) - beta * ((yi - mu) ** 2 - v) / (2 * psi))
                    for yi in y)
        if any(x < 0 for x in q) or sum(q, Q(0)) != 1:
            raise ArithmeticError("risk continuation weights")
        if sum((mass * li for mass, li in zip(p, ell)), Q(0)) != 0:
            raise ArithmeticError("centered law representative")
        f = bounded(mu - beta * delta * (psi - 1))
        slope = node["h_slope"].value
        if slope <= 0 or node["H_profile"] != "lambda=0; rho=(h_slope-1)/delta":
            raise ValueError("only declared original linear-H subprofile")
        value = bounded((f + node["outside_reward"].value) / slope)
        values[name] = value
        records[name] = dict(p=p, y=y, mean=mu, variance=v, psi=psi,
                             q=q, ell=ell, F=f, H_slope=slope, value=value)
        work["risk_base_evaluations"] += 1
        work["linear_H_divisions"] += 1
        work["atoms"] += len(p)
    return values, records, work

def reverse(graph, values, records):
    adjoint = {name: Q(0) for name in values}
    adjoint[graph["root"]] = Q(1)
    contribution = {role: [Q(0)] * DIMENSION for role in ROLES}
    local = {}
    def add(role, scale, jet, row):
        v = tuple(bounded(scale * x) for x in jet.derivative)
        row[role] = tuple(bounded(a + b) for a, b in zip(row[role], v))
        for j, x in enumerate(v):
            contribution[role][j] = bounded(contribution[role][j] + x)
    for node in reversed(graph["nodes"]):
        name = node["name"]
        rec = records[name]
        u = bounded(adjoint[name] / rec["H_slope"])
        row = {role: (Q(0),) * DIMENSION for role in ROLES}
        for i, child in enumerate(node["children"]):
            q, ell = rec["q"][i], rec["ell"][i]
            adjoint[child] = bounded(adjoint[child] + u * q * node["gamma"][i].value)
            add("law", u * ell, node["p"][i], row)
            add("cost", -u * q, node["cost"][i], row)
            add("discount", u * q * values[child], node["gamma"][i], row)
        add("reward", u, node["outside_reward"], row)
        add("h_direct", -u * values[name], node["h_slope"], row)
        local[name] = row
    for name, terminal in graph["leaves"].items():
        row = {role: (Q(0),) * DIMENSION for role in ROLES}
        add("terminal", adjoint[name], terminal, row)
        local[name] = row
    gradient = tuple(bounded(sum((contribution[role][j] for role in ROLES), Q(0)))
                     for j in range(DIMENSION))
    return dict(gradient=gradient, roles=contribution, value_adjoint=adjoint, local=local,
                reverse_nodes=len(graph["nodes"]), reverse_edges=sum(len(n["p"]) for n in graph["nodes"]),
                fixed_policy=True, initial_law_fixed=True)
