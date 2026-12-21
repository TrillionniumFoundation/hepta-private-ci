"""Independent scalar node ledger; the predecessor is never imported here."""
from fractions import Fraction as F
from exact_math import absolute_interval, log_bound, log_interval, need

INTERNAL = ((), (1,), (1, 1))
LEAVES = ((0,), (1, 0), (1, 1, 0), (1, 1, 1))
NODES = ((), (0,), (1,), (1, 0), (1, 1), (1, 1, 0), (1, 1, 1))
COST = {((), 0): 1, ((), 1): 2, ((1,), 0): 1, ((1,), 1): 2,
        ((1, 1), 0): 2, ((1, 1), 1): 3}
CONSTANTS = {"affine": (F(32, 33), F(1, 3), F(0)),
             "entropic": (F(1), F(2, 9), F(1)),
             "implicit": (F(8), F(76, 21), F(3, 14))}


def local_fields(history, hidden, dh, theta):
    phi = F(1, 2)
    probability, dp = (1 + phi + hidden) / 4, dh / 4
    beta = tuple(1 / (1 + (theta + hidden) / 8 + i * phi / 16)
                 for i in (0, 1))
    return {"q": (1 - probability, probability), "dq": (-dp, dp),
            "a": F(1, 8) + (hidden + theta * phi) / 16,
            "da": (dh + phi) / 16,
            "beta": beta, "dbeta": tuple(-(1 + dh) * b * b / 8 for b in beta),
            "fee": tuple(F(COST[history, i], 32) for i in (0, 1)),
            "gamma": (phi + hidden) / 16, "dgamma": dh / 16,
            "chi": (theta + hidden) / 16, "dchi": (1 + dh) / 16}


def local_operator(profile, fields, child_witness):
    """Child slots are held fixed in k; entropic witnesses are exp(-v)."""
    q, dq = fields["q"], fields["dq"]
    if profile == "entropic":
        z = sum((p * t for p, t in zip(q, child_witness)), F(0))
        need(z > 0, "positive_entropic_mixture")
        alpha = tuple(p * t / z for p, t in zip(q, child_witness))
        score = tuple(d / p for d, p in zip(dq, q))
        mean_score = sum((p * s for p, s in zip(alpha, score)), F(0))
        dk = tuple(p * (s - mean_score) for p, s in zip(alpha, score))
        # For exactly two children, this is the exact infinity-to-one norm.
        return {"witness": z, "alpha": alpha, "k": -mean_score,
                "Dvk_l1": sum(map(abs, dk), F(0)),
                "Dvalpha_inf1": 4 * alpha[0] * alpha[1], "score": score}
    if profile == "affine":
        beta, dbeta = fields["beta"], fields["dbeta"]
        terms = tuple(b * v - fee for b, v, fee
                      in zip(beta, child_witness, fields["fee"]))
        value = fields["a"] + sum((p * v for p, v in zip(q, terms)), F(0))
        k = fields["da"] + sum((d * term + p * db * v
             for d, term, p, db, v in zip(dq, terms, q, dbeta, child_witness)), F(0))
        return {"witness": value, "alpha": tuple(p * b for p, b in zip(q, beta)),
                "k": k, "Dvk_l1": sum((abs(d * b + p * db)
                 for d, b, p, db in zip(dq, beta, q, dbeta)), F(0)),
                "Dvalpha_inf1": F(0)}
    need(profile == "implicit", "known_profile")
    gamma, dg, dc = fields["gamma"], fields["dgamma"], fields["dchi"]
    denominator = 1 - fields["chi"]
    terms = tuple(v + gamma * v * v - fee for v, fee
                  in zip(child_witness, fields["fee"]))
    value = (fields["a"] + sum((p * v for p, v in zip(q, terms)), F(0))) / denominator
    alpha = tuple(p * (1 + 2 * gamma * v) / denominator
                  for p, v in zip(q, child_witness))
    k = (fields["da"] + sum((d * term + p * dg * v * v
         for d, term, p, v in zip(dq, terms, q, child_witness)), F(0))
         + dc * value) / denominator
    dk = tuple((d * (1 + 2 * gamma * v) + 2 * p * dg * v + dc * al) / denominator
               for d, p, v, al in zip(dq, q, child_witness, alpha))
    return {"witness": value, "alpha": alpha, "k": k,
            "Dvk_l1": sum(map(abs, dk), F(0)), "Dvalpha_inf1": 2 * gamma / denominator}


def construct(profile, theta, delta):
    """Seven exact true nodes, then an independently specified critic snapshot."""
    need(profile in CONSTANTS and theta in (F(1, 4), F(1, 2), F(3, 4))
         and delta in (F(1, 16), F(1, 8)), "fixed_tree_case")
    nodes = {}

    def visit(history, hidden, dh):
        row = {"history": history, "hidden": hidden, "dh": dh}
        nodes[history] = row
        if history in LEAVES:
            row["witness"] = 1 + hidden + theta / 2 + F(LEAVES.index(history), 8)
            row["d_witness"] = dh + F(1, 2)
            row["g"] = (-row["d_witness"] / row["witness"]
                        if profile == "entropic" else row["d_witness"])
            return
        for action in (0, 1):
            visit(history + (action,), (hidden + theta + action) / 4, (dh + 1) / 4)
        fields = local_fields(history, hidden, dh, theta)
        children = [nodes[history + (a,)] for a in (0, 1)]
        evaluated = local_operator(profile, fields, [c["witness"] for c in children])
        row.update(fields=fields, truth_operator=evaluated, witness=evaluated["witness"])
        if profile == "entropic":
            dt = sum((dq * c["witness"] + q * c["d_witness"]
                      for q, dq, c in zip(fields["q"], fields["dq"], children)), F(0))
            row.update(d_witness=dt, g=-dt / row["witness"])
        else:
            gradient = evaluated["k"] + sum((a * c["g"]
                       for a, c in zip(evaluated["alpha"], children)), F(0))
            row.update(d_witness=gradient, g=gradient)

    visit((), theta / 4, F(1, 4))
    for rank, history in enumerate(NODES):
        row = nodes[history]
        sigma = F(1 if rank % 2 == 0 else -1)
        row.update(rank=rank, sigma=sigma)
        if profile == "entropic":
            factor = 1 + delta * sigma * theta
            row.update(factor=factor, critic_witness=row["witness"] * factor,
                       critic_gradient=row["g"] - delta * sigma / factor,
                       critic_d_witness=row["d_witness"] * factor + row["witness"] * delta * sigma)
            signed_error = log_interval(row["witness"] / row["critic_witness"])
        else:
            row.update(critic_witness=row["witness"] + delta * sigma * theta,
                       critic_gradient=row["g"] + delta * sigma)
            err = row["critic_witness"] - row["witness"]
            signed_error = (err, err)
        row["signed_value_error_interval"] = signed_error
        row["value_error_interval"] = absolute_interval(signed_error)
        row["gradient_error"] = abs(row["critic_gradient"] - row["g"])
    return nodes


def ledger_case(profile, theta, delta):
    nodes = construct(profile, theta, delta)
    kappa, lk, la = CONSTANTS[profile]
    for history in sorted(NODES, key=len, reverse=True):
        row = nodes[history]
        children = [nodes[history + (a,)] for a in (0, 1)] if history in INTERNAL else []
        if children:
            evaluated = local_operator(profile, row["fields"], [c["critic_witness"] for c in children])
            predicted_gradient = evaluated["k"] + sum((a * c["critic_gradient"]
                                  for a, c in zip(evaluated["alpha"], children)), F(0))
            row["critic_operator"] = evaluated
            rhs_witness = evaluated["witness"]
            b = lk + la * max(abs(c["critic_gradient"]) for c in children)
        else:
            rhs_witness, predicted_gradient, b = row["witness"], row["g"], F(0)
        rho = row["critic_gradient"] - predicted_gradient
        if profile == "entropic":
            ratio = rhs_witness / row["critic_witness"]
            residual_interval, residual_bound = log_interval(ratio), log_bound(ratio)
        else:
            residual = row["critic_witness"] - rhs_witness
            residual_interval, residual_bound = (residual, residual), abs(residual)
        row.update(residual_interval=residual_interval, R=residual_bound,
                   rho=rho, S=abs(rho), kappa=kappa if children else F(0), B=b)
        row["ebar"] = residual_bound + (kappa * max(c["ebar"] for c in children) if children else 0)
        row["Ebar"] = abs(rho) + (kappa * max(c["Ebar"] for c in children)
                        + b * max(c["ebar"] for c in children) if children else 0)
    domain = all(F(0) <= n["hidden"] <= 1 and F(0) <= n["dh"] <= F(1, 3) for n in nodes.values())
    domain = domain and all(min(n["fields"]["q"]) >= F(3, 8)
             and sum(n["fields"]["q"]) == 1 and sum(n["fields"]["dq"]) == 0
             and max(map(abs, n["fields"]["dq"])) <= F(1, 12)
             for h, n in nodes.items() if h in INTERNAL)
    if profile == "entropic":
        domain = domain and all(n["witness"] > 0 and n["critic_witness"] > 0
                 and F(29, 32) <= n["factor"] <= F(35, 32)
                 and n["critic_gradient"] == -n["critic_d_witness"] / n["critic_witness"]
                 for n in nodes.values())
    elif profile == "affine":
        domain = domain and all(0 < b <= F(32, 33) and abs(db) <= F(1, 6)
                 for h, n in nodes.items() if h in INTERNAL
                 for b, db in zip(n["fields"]["beta"], n["fields"]["dbeta"]))
    elif profile == "implicit":
        domain = domain and all(0 <= n["witness"] <= 32 and 0 <= n["critic_witness"] <= 32
                 for n in nodes.values())
        domain = domain and all(1 - n["fields"]["chi"] >= F(7, 8)
                 and 0 <= n["fields"]["gamma"] <= F(3, 32)
                 and abs(n["fields"]["dgamma"]) <= F(1, 48)
                 and abs(n["fields"]["dchi"]) <= F(1, 12)
                 for h, n in nodes.items() if h in INTERNAL)
    local_bounds = all(sum(map(abs, op["alpha"]), F(0)) <= kappa
                      and op["Dvk_l1"] <= lk and op["Dvalpha_inf1"] <= la
                      for h, n in nodes.items() if h in INTERNAL
                      for op in (n["truth_operator"], n["critic_operator"]))
    max_r = max(n["R"] for n in nodes.values())
    max_s = max(n["S"] for n in nodes.values())
    max_b = max(n["B"] for n in nodes.values())
    s4 = sum((kappa ** j for j in range(4)), F(0))
    t3 = sum(((j + 1) * kappa ** j for j in range(3)), F(0))
    uniform_value, uniform_gradient = max_r * s4, max_s * s4 + max_b * max_r * t3
    checks = {
        "domain_and_parameter_chain": domain,
        "all_node_value_error_bounded": all(n["value_error_interval"][1] <= n["ebar"]
              and absolute_interval(n["residual_interval"])[1] <= n["R"] for n in nodes.values()),
        "all_node_gradient_error_bounded": all(n["gradient_error"] <= n["Ebar"] for n in nodes.values()),
        "local_derivative_constants": local_bounds,
        "uniform_root_value": nodes[()]["value_error_interval"][1] <= uniform_value,
        "uniform_root_gradient": nodes[()]["gradient_error"] <= uniform_gradient}
    return {"nodes": [nodes[h] for h in NODES], "checks": checks,
            "root_witness": nodes[()]["witness"], "root_gradient": nodes[()]["g"],
            "uniform": {"H": 3, "rbar": max_r, "sbar": max_s, "B": max_b,
                        "S4": s4, "T3": t3, "value": uniform_value, "gradient": uniform_gradient}}
