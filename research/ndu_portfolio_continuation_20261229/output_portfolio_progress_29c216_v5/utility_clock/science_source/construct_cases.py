"""Registered case construction. No case runs at import."""
from fractions import Fraction
import exact_math as M


def construct(case, counts):
    gamma, rho, h, beta = (M.q(case[k]) for k in ("gamma", "rho", "h", "beta"))
    M.need(gamma == 1 / (1 + rho * h) and rho >= 0, "CLOCK_RELATION")
    kind = case["kind"]
    if kind == "noop":
        graph = M.graph_value(case["graph"], gamma, beta, h, counts)
        rows = {r["node"]["id"]: r for r in graph["rows"]}
        stop = rows["stop"]["value"][0]
        wait = rows["wait"]["value"][0]
        node = rows["stop"]["node"]
        pre = M.q(case["graph"]["nodes"][1]["pre_fee"])
        post = M.q(case["graph"]["nodes"][1]["edges"][0]["post_fee"])
        stop_fee = M.q(node["stop_fee"])
        margin = pre + gamma * post - (1 - gamma) * stop_fee
        return {"graph": graph, "immediate_stop": stop, "wait": wait, "delta": wait - stop,
                "nonnegative_origin_quality": M.q(node["quality"]) - M.q(node["origin"]) >= 0,
                "criterion_margin": margin}
    if kind == "compensation":
        shift = M.q(case["shift"])
        shifted = M.shift_graph(case["graph"], shift, gamma)
        old = M.graph_value(case["graph"], gamma, beta, h, counts)
        new = M.graph_value(shifted, gamma, beta, h, counts)
        differences = [{"node": a["node"]["id"],
                        "difference": (b["value"][0] - a["value"][0],
                                       b["value"][1] - a["value"][1])}
                       for a, b in zip(old["rows"], new["rows"])]
        return {"original": old, "shifted_graph": shifted, "shifted": new,
                "node_differences": differences,
                "root_difference": (new["root_value"][0] - old["root_value"][0],
                                    new["root_value"][1] - old["root_value"][1])}
    if kind in ("ready", "information"):
        try:
            M.transfer_certificate(case["certificate"])
        except M.Rejected as error:
            rejection = str(error)
        else:
            raise M.Rejected("EXPECTED_TRANSFER_REJECTION")
        if kind == "ready":
            direct = M.q(case["certificate"]["current_terminal_quality"])
            future = M.q(case["certificate"]["future_terminal_quality"])
            policy_values = [direct]
        else:
            probs = list(map(M.q, case["hidden_p"]))
            pay = [list(map(M.q, row)) for row in case["payoff"]]
            policy_values = [sum((p * v for p, v in zip(probs, row)), Fraction()) for row in pay]
            direct = max(policy_values)
            future = sum((p * max(row[i] for row in pay) for i, p in enumerate(probs)), Fraction())
        wait = future - M.q(case["wait_fee"])
        return {"direct_policy_values": policy_values, "direct": direct, "future": future,
                "wait": wait, "improvement": wait - direct, "transfer_rejection": rejection}
    if kind == "nominal":
        return {"graph": M.graph_value(case["graph"], gamma, beta, h, counts)}
    if kind == "risk_graph":
        risky = M.graph_value(case["graph"], gamma, beta, h, counts)
        nominal = M.graph_value(case["graph"], gamma, Fraction(), h, counts)
        rrows = {r["node"]["id"]: r for r in risky["rows"]}
        nrows = {r["node"]["id"]: r for r in nominal["rows"]}
        differences = {name: nrows[name]["value"][0] - row["value"][0]
                       for name, row in rrows.items()}
        accumulation = []
        for row in risky["rows"]:
            node, local = row["node"], row["risk_row"]
            if node["kind"] == "flow":
                delta = local["mean"] - local["value"][0]
                continuation = sum((M.q(e["p"]) * differences[e["child"]]
                                    for e in node["edges"]), Fraction())
                rhs = gamma * (continuation + delta)
            elif node["kind"] == "reset":
                delta, continuation, rhs = Fraction(), differences[node["child"]], differences[node["child"]]
            else:
                delta = continuation = rhs = Fraction()
            accumulation.append({"node": node["id"], "D": differences[node["id"]],
                                 "local_delta": delta, "nominal_continuation": continuation, "rhs": rhs})
        root = rrows[case["graph"]["root"]]
        tilted = [box[0] for box in root["risk_row"]["q"]]
        root_delta = root["risk_row"]["mean"] - root["risk_row"]["value"][0]
        wrong = gamma * (root_delta + sum((q * differences[e["child"]]
                    for q, e in zip(tilted, root["node"]["edges"])), Fraction()))
        premium = nominal["root_value"][0] - risky["root_value"][0]
        return {"risky": risky, "nominal": nominal, "accumulation": accumulation,
                "premium": premium, "wrong_tilted_accumulation": wrong}
    if kind == "risk_row":
        return {"row": M.risk_row(list(map(M.q, case["p"])), list(map(M.q, case["values"])),
                                  beta, h, counts)}
    M.need(kind == "discount_moment", "CASE_KIND")
    summaries = {}
    for name in ("old", "new"):
        law = case[name]
        summaries[name] = {
            "mean_N": sum((M.q(r["p"]) * r["N"] for r in law), Fraction()),
            "discount_moment": sum((M.q(r["p"]) * gamma ** r["N"] for r in law), Fraction())}
    return summaries
