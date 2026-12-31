"""Independent saved relations. Never imports constructors or constructs a square root."""
from fractions import Fraction
from copy import deepcopy


class Rejected(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise Rejected(code)


def f(x):
    need(type(x) is str and len(x) <= 80, "RATIONAL_TEXT")
    try:
        y = Fraction(x)
    except (ValueError, ZeroDivisionError):
        raise Rejected("RATIONAL_TEXT")
    need(str(y) == x and max(abs(y.numerator).bit_length(), y.denominator.bit_length()) <= 256,
         "CANONICAL_RATIONAL")
    return y


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None)) and a == b


def pack(x):
    if type(x) is Fraction:
        return str(x)
    if type(x) in (tuple, list):
        return [pack(y) for y in x]
    if type(x) is dict:
        return {k: pack(v) for k, v in x.items()}
    return x


def eq(a, b, code):
    need(same(a, pack(b)), code)


def box(x):
    need(type(x) is list and len(x) == 2, "INTERVAL_SCHEMA")
    lo, hi = map(f, x)
    need(lo <= hi, "INTERVAL_ORDER")
    return lo, hi


def root_check(r, rad):
    need(type(r) is dict and set(r) == {"radicand", "bits", "lower", "upper"}, "ROOT_SCHEMA")
    need(type(r["bits"]) is int and r["bits"] == 96, "Q96_BITS")
    eq(r["radicand"], rad, "ROOT_RADICAND")
    lo, hi = f(r["lower"]), f(r["upper"])
    scale = 1 << 96
    need(0 <= lo <= hi and (lo * scale).denominator == (hi * scale).denominator == 1,
         "ROOT_GRID")
    need(lo * lo <= rad <= hi * hi, "ROOT_SQUARES")
    need((lo == hi and lo * lo == rad) or
         (hi - lo == Fraction(1, scale) and lo * lo < rad < hi * hi), "ROOT_ADJACENCY")
    return lo, hi


def row_check(row, p, values, beta, h):
    keys = {"p", "values", "beta", "h", "mean", "variance", "deviations",
            "support_density_lower", "root", "tau", "q", "value", "mode"}
    need(type(row) is dict and set(row) == keys, "ROW_SCHEMA")
    need(1 <= len(p) == len(values) <= 4 and min(p) >= 0 and sum(p) == 1, "PROBABILITY")
    need(h > 0 and beta >= 0, "RISK_PARAMETERS")
    mean = sum((a * v for a, v in zip(p, values)), Fraction())
    variance = sum((p[i] * p[j] * (values[i] - values[j]) ** 2
                    for i in range(len(p)) for j in range(i + 1, len(p))), Fraction())
    deviations = [v - mean for v in values]
    lower = 1 - beta * max(map(abs, deviations))
    need(lower > 0, "REGISTERED_FULL_SUPPORT_ONLY")
    for key, value in {"p": p, "values": values, "beta": beta, "h": h, "mean": mean,
                       "variance": variance, "deviations": deviations,
                       "support_density_lower": lower}.items():
        eq(row[key], value, "ROW_" + key.upper())
    if beta == 0 or variance == 0:
        need(row["root"] is None, "UNNEEDED_ROOT")
        tau = (beta, beta) if variance == 0 else (Fraction(), Fraction())
        value, qs = (mean, mean), [(a, a) for a in p]
        mode = "BETA_ZERO" if beta == 0 else "CONSTANT_ROW"
    else:
        lo, hi = root_check(row["root"], h * (h + variance))
        need(lo > 0, "ROOT_LOWER_ZERO")
        tau = h * beta / hi, h * beta / lo
        value = mean + h * beta - beta * hi, mean + h * beta - beta * lo
        qs = [tuple(sorted((a * (1 - tau[0] * d), a * (1 - tau[1] * d))))
              for a, d in zip(p, deviations)]
        mode = "POSITIVE_FULL_SUPPORT"
    eq(row["tau"], tau, "TAU_INTERVAL")
    eq(row["q"], qs, "Q_INTERVAL")
    eq(row["value"], value, "RISK_VALUE")
    need(row["mode"] == mode, "RISK_MODE")
    return value


def graph_check(graph, saved, gamma, beta, h):
    need(type(graph) is dict and set(graph) == {"root", "setup", "nodes"}, "GRAPH_SCHEMA")
    need(f(graph["setup"]) >= 0, "NEGATIVE_FEE")
    nodes = graph["nodes"]
    need(type(nodes) is list and 1 <= len(nodes) <= 8, "NODE_CAP")
    table = {}
    for node in nodes:
        need(type(node) is dict and type(node.get("id")) is str and node["id"] not in table,
             "NODE_ID")
        kind = node.get("kind")
        extra = {"stop": {"quality", "origin", "stop_fee"}, "reset": {"child", "reset_fee"},
                 "flow": {"pre_fee", "edges"}}.get(kind)
        need(extra is not None and set(node) == {"id", "rank", "kind"} | extra, "NODE_SCHEMA")
        need(type(node["rank"]) is int and 0 <= node["rank"] <= 8, "FINITE_RANK")
        table[node["id"]] = node
    need(graph["root"] in table, "GRAPH_ROOT")
    edges = 0
    for node in nodes:
        kind = node["kind"]
        if kind == "flow":
            es = node["edges"]
            need(type(es) is list and 1 <= len(es) <= 4, "EDGE_CAP")
            need(all(type(e) is dict and set(e) == {"child", "p", "post_fee"} for e in es),
                 "EDGE_SCHEMA")
            probs = [f(e["p"]) for e in es]
            need(min(probs) > 0 and sum(probs) == 1, "PROBABILITY")
            children, fees = [e["child"] for e in es], [node["pre_fee"]] + [e["post_fee"] for e in es]
        elif kind == "reset":
            children, fees = [node["child"]], [node["reset_fee"]]
        else:
            children, fees = [], [node["stop_fee"]]
            f(node["quality"]); f(node["origin"])
        need(all(f(v) >= 0 for v in fees), "NEGATIVE_FEE")
        need(all(type(c) is str and c in table and table[c]["rank"] < node["rank"]
                 for c in children), "STRICT_RANK_DECREASE")
        edges += len(children)
    need(edges <= 8, "EDGE_CAP")
    need(type(saved) is dict and set(saved) == {"rows", "root_value", "paths", "nominal"},
         "GRAPH_RESULT_SCHEMA")
    order = sorted(nodes, key=lambda n: (n["rank"], n["id"]))
    need(type(saved["rows"]) is list and len(saved["rows"]) == len(order), "ALL_NODE_ROWS")
    values = {}
    for node, row in zip(order, saved["rows"]):
        need(type(row) is dict and set(row) == {"node", "value", "risk_row"}, "NODE_ROW_SCHEMA")
        eq(row["node"], node, "ORIGINAL_NODE")
        if node["kind"] == "stop":
            value = (f(node["quality"]) - f(node["origin"]) - f(node["stop_fee"]),) * 2
            need(row["risk_row"] is None, "STOP_NO_RISK")
        elif node["kind"] == "reset":
            value = tuple(x - f(node["reset_fee"]) for x in values[node["child"]])
            need(row["risk_row"] is None, "RESET_NO_RISK")
        else:
            es = node["edges"]
            child = [values[e["child"]] for e in es]
            need(all(a == b for a, b in child), "NONEXACT_CHILD_NOT_REGISTERED")
            rv = row_check(row["risk_row"], [f(e["p"]) for e in es],
                           [v[0] - f(e["post_fee"]) for v, e in zip(child, es)], beta, h)
            value = tuple(-f(node["pre_fee"]) + gamma * x for x in rv)
        eq(row["value"], value, "NODE_VALUE")
        values[node["id"]] = value
    eq(saved["root_value"], tuple(x - f(graph["setup"]) for x in values[graph["root"]]),
       "ROOT_SETUP_ONCE")
    paths = []
    def visit(name, probability, n, route, fees):
        node = table[name]
        route = route + [name]
        kind = node["kind"]
        if kind == "stop":
            full = fees + [{"kind": "stop", "node": name, "amount": f(node["stop_fee"]),
                            "flow_exponent": n}]
            paths.append({"route": route, "p": probability, "N": n, "discount": gamma ** n,
                          "quality": f(node["quality"]), "origin": f(node["origin"]), "fees": full})
        elif kind == "reset":
            visit(node["child"], probability, n, route, fees + [
                {"kind": "reset", "node": name, "amount": f(node["reset_fee"]), "flow_exponent": n}])
        else:
            paid = fees + [{"kind": "pre", "node": name, "amount": f(node["pre_fee"]), "flow_exponent": n}]
            for e in node["edges"]:
                visit(e["child"], probability * f(e["p"]), n + 1, route, paid + [
                    {"kind": "post", "node": name, "amount": f(e["post_fee"]), "flow_exponent": n + 1}])
    visit(graph["root"], Fraction(1), 0, [], [
        {"kind": "setup", "node": graph["root"], "amount": f(graph["setup"]), "flow_exponent": 0}])
    need(1 <= len(paths) <= 8 and {x for t in paths for x in t["route"]} == set(table),
         "COMPLETE_REACHABLE_PATHS")
    for path in paths:
        need(len(path["fees"]) <= 8, "FEE_EVENT_CAP")
        for fee in path["fees"]:
            fee["discounted"] = fee["amount"] * gamma ** fee["flow_exponent"]
    eq(saved["paths"], paths, "FULL_NOMINAL_PATHS_AND_TIMING")
    totals = {}
    measures = {"undiscounted_quality": lambda t: t["quality"],
        "discounted_quality": lambda t: t["discount"] * t["quality"],
        "discounted_origin": lambda t: t["discount"] * t["origin"],
        "discount_moment": lambda t: t["discount"], "mean_N": lambda t: Fraction(t["N"]),
        "undiscounted_fees": lambda t: sum(x["amount"] for x in t["fees"]),
        "discounted_fees": lambda t: sum(x["discounted"] for x in t["fees"])}
    for name, fn in measures.items():
        totals[name] = sum((t["p"] * fn(t) for t in paths), Fraction())
    totals["J0"] = totals["discounted_quality"] - totals["discounted_origin"] - totals["discounted_fees"]
    totals["N_distribution"] = [{"N": n, "p": sum(t["p"] for t in paths if t["N"] == n)}
                                for n in sorted({t["N"] for t in paths})]
    eq(saved["nominal"], totals, "NOMINAL_DECOMPOSITION")
    if beta == 0:
        eq(saved["root_value"], (totals["J0"],) * 2, "BETA_ZERO_IDENTITY")
    return values, totals


def transfer_reason(c):
    keys = {"current_information_measurable", "same_conditional_law_and_parameters",
            "same_feasible_actions", "current_terminal_quality", "future_terminal_quality",
            "current_future_fees", "future_future_fees"}
    need(type(c) is dict and set(c) == keys, "TRANSFER_SCHEMA")
    flags = [("current_information_measurable", "TRANSFER_NOT_ADAPTED"),
             ("same_conditional_law_and_parameters", "TRANSFER_LAW_CHANGED"),
             ("same_feasible_actions", "TRANSFER_INFEASIBLE")]
    need(all(type(c[k]) is bool for k, _ in flags), "TRANSFER_FLAG_TYPE")
    for key, reason in flags:
        if not c[key]:
            return reason
    if f(c["current_terminal_quality"]) < f(c["future_terminal_quality"]):
        return "TRANSFER_TERMINAL_DOMINANCE"
    if f(c["current_future_fees"]) > f(c["future_future_fees"]):
        return "TRANSFER_COST_DOMINANCE"
    return None


def verify_case(record):
    need(type(record) is dict and set(record) == {"input", "output"}, "CASE_RECORD_SCHEMA")
    case, out = record["input"], record["output"]
    need(type(case) is dict and type(out) is dict, "CASE_SCHEMA")
    base = {"id", "kind", "gamma", "rho", "h", "beta"}
    extras = {"noop": {"graph", "expected_delta"}, "compensation": {"graph", "shift"},
        "ready": {"current_raw", "future_raw", "current_ready", "future_ready",
                  "wait_fee", "certificate", "expected_rejection"},
        "information": {"hidden_p", "payoff", "wait_fee", "certificate", "expected_rejection"},
        "nominal": {"graph"}, "risk_graph": {"graph", "expected_premium", "expected_wrong_q_premium"},
        "risk_row": {"p", "values", "expected_radicand"},
        "discount_moment": {"old", "new", "expected_old_moment", "expected_new_moment"}}
    kind = case.get("kind")
    need(type(kind) is str and kind in extras and set(case) == base | extras[kind], "CASE_INPUT_KEYS")
    need(type(case["id"]) is str and len(case["id"]) <= 64, "CASE_ID")
    gamma, rho, h, beta = (f(case[k]) for k in ("gamma", "rho", "h", "beta"))
    need(rho >= 0 and h > 0 and beta >= 0 and 0 < gamma <= 1 and gamma == 1 / (1 + rho * h),
         "CLOCK_RELATION")
    if kind == "noop":
        need(set(out) == {"graph", "immediate_stop", "wait", "delta",
                         "nonnegative_origin_quality", "criterion_margin"}, "NOOP_OUTPUT")
        values, _ = graph_check(case["graph"], out["graph"], gamma, beta, h)
        nodes = {n["id"]: n for n in case["graph"]["nodes"]}
        need(set(nodes) == {"stop", "wait"}, "NOOP_GRAPH")
        stop, wait = values["stop"][0], values["wait"][0]
        pre, post = f(nodes["wait"]["pre_fee"]), f(nodes["wait"]["edges"][0]["post_fee"])
        margin = pre + gamma * post - (1 - gamma) * f(nodes["stop"]["stop_fee"])
        delta = wait - stop
        eq(out["immediate_stop"], stop, "IMMEDIATE_STOP")
        eq(out["wait"], wait, "WAIT_VALUE")
        eq(out["delta"], delta, "WAIT_DELTA")
        eq(case["expected_delta"], delta, "REGISTERED_WAIT_DELTA")
        eq(out["criterion_margin"], margin, "STOP_FEE_CRITERION")
        nonnegative = f(nodes["stop"]["quality"]) - f(nodes["stop"]["origin"]) >= 0
        need(type(out["nonnegative_origin_quality"]) is bool
             and out["nonnegative_origin_quality"] is nonnegative, "QUALITY_BASELINE")
        need(not (nonnegative and margin >= 0) or delta <= 0, "WAIT_DOMINATION")
        need(not (nonnegative and margin > 0) or delta < 0, "STRICT_WAIT_DOMINATION")
    elif kind == "compensation":
        need(set(out) == {"original", "shifted_graph", "shifted", "node_differences", "root_difference"},
             "COMPENSATION_OUTPUT")
        shift = f(case["shift"])
        expected = deepcopy(case["graph"])
        for n in expected["nodes"]:
            if n["kind"] == "stop":
                n["origin"] = str(f(n["origin"]) - shift)
            elif n["kind"] == "flow":
                fee = f(n["pre_fee"]) - (1 - gamma) * shift
                need(fee >= 0, "COMPENSATION_OUTSIDE_NONNEGATIVE_DOMAIN")
                n["pre_fee"] = str(fee)
        eq(out["shifted_graph"], expected, "EXACT_COMPENSATED_GRAPH")
        old, _ = graph_check(case["graph"], out["original"], gamma, beta, h)
        new, _ = graph_check(expected, out["shifted"], gamma, beta, h)
        differences = [{"node": n, "difference": tuple(b - a for a, b in zip(old[n], new[n]))}
                       for n in old]
        need(all(new[n] == tuple(x + shift for x in old[n]) for n in old), "UNIFORM_ORIGIN_SHIFT")
        eq(out["node_differences"], differences, "ALL_SHIFTED_NODES")
        eq(out["root_difference"], (shift, shift), "ROOT_SHIFT")
    elif kind in ("ready", "information"):
        need(set(out) == {"direct_policy_values", "direct", "future", "wait",
                         "improvement", "transfer_rejection"}, "TRANSFER_OUTPUT")
        if kind == "ready":
            need(case["current_ready"] is False and case["future_ready"] is True
                 and f(case["current_raw"]) == f(case["future_raw"]), "READY_FIXTURE")
            direct = f(case["certificate"]["current_terminal_quality"])
            future = f(case["certificate"]["future_terminal_quality"])
            policy_values = [direct]
        else:
            ps = list(map(f, case["hidden_p"]))
            pay = [list(map(f, r)) for r in case["payoff"]]
            need(len(ps) == len(pay) == 2 and all(len(r) == 2 for r in pay)
                 and min(ps) > 0 and sum(ps) == 1, "INFORMATION_FIXTURE")
            policy_values = [sum((p * v for p, v in zip(ps, r)), Fraction()) for r in pay]
            direct = max(policy_values)
            future = sum((ps[i] * max(r[i] for r in pay) for i in range(2)), Fraction())
        reason = transfer_reason(case["certificate"])
        need(reason is not None and reason == case["expected_rejection"], "TRANSFER_COUNTEREXAMPLE")
        eq(out["direct_policy_values"], policy_values, "CURRENT_ADAPTED_POLICIES")
        for key, value in {"direct": direct, "future": future, "wait": future - f(case["wait_fee"]),
                           "improvement": future - f(case["wait_fee"]) - direct}.items():
            eq(out[key], value, "TRANSFER_" + key.upper())
        need(out["transfer_rejection"] == reason and f(out["improvement"]) > 0,
             "NONTRANSFERABLE_WAIT_BENEFIT")
    elif kind == "nominal":
        need(set(out) == {"graph"} and beta == 0, "NOMINAL_OUTPUT")
        graph_check(case["graph"], out["graph"], gamma, beta, h)
    elif kind == "risk_graph":
        need(set(out) == {"risky", "nominal", "accumulation", "premium", "wrong_tilted_accumulation"},
             "RISK_GRAPH_OUTPUT")
        rv, _ = graph_check(case["graph"], out["risky"], gamma, beta, h)
        nv, _ = graph_check(case["graph"], out["nominal"], gamma, Fraction(), h)
        need(all(rv[k][0] == rv[k][1] and nv[k][0] == nv[k][1] for k in rv), "EXACT_RISK_FIXTURE")
        differences = {k: nv[k][0] - rv[k][0] for k in rv}
        expected = []
        rrows = {r["node"]["id"]: r for r in out["risky"]["rows"]}
        for name, value in rv.items():
            n, local = rrows[name]["node"], rrows[name]["risk_row"]
            if n["kind"] == "flow":
                delta = f(local["mean"]) - box(local["value"])[0]
                cont = sum((f(e["p"]) * differences[e["child"]] for e in n["edges"]), Fraction())
                rhs = gamma * (cont + delta)
            elif n["kind"] == "reset":
                delta, cont, rhs = Fraction(), differences[n["child"]], differences[n["child"]]
            else:
                delta = cont = rhs = Fraction()
            need(differences[name] == rhs and delta >= 0, "LOCAL_NOMINAL_RISK_IDENTITY")
            expected.append({"node": name, "D": differences[name], "local_delta": delta,
                             "nominal_continuation": cont, "rhs": rhs})
        eq(out["accumulation"], expected, "ALL_LOCAL_RISK_PREMIA")
        root = rrows[case["graph"]["root"]]
        premium = differences[case["graph"]["root"]]
        local = root["risk_row"]
        wrong = gamma * (f(local["mean"]) - box(local["value"])[0] +
                 sum((box(qi)[0] * differences[e["child"]]
                     for qi, e in zip(local["q"], root["node"]["edges"])), Fraction()))
        eq(out["premium"], premium, "ROOT_RISK_PREMIUM")
        eq(case["expected_premium"], premium, "REGISTERED_PREMIUM")
        eq(out["wrong_tilted_accumulation"], wrong, "WRONG_Q_DIAGNOSTIC")
        eq(case["expected_wrong_q_premium"], wrong, "REGISTERED_WRONG_Q")
        need(premium > 0 and wrong != premium, "NOMINAL_NOT_TILTED_ACCUMULATION")
    elif kind == "risk_row":
        need(set(out) == {"row"}, "ROW_OUTPUT")
        p, values = list(map(f, case["p"])), list(map(f, case["values"]))
        row_check(out["row"], p, values, beta, h)
        eq(out["row"]["root"]["radicand"], f(case["expected_radicand"]), "REGISTERED_RADICAND")
        need(f(out["row"]["root"]["lower"]) < f(out["row"]["root"]["upper"]), "NONSQUARE_FIXTURE")
    else:
        need(set(out) == {"old", "new"}, "MOMENT_OUTPUT")
        for name in ("old", "new"):
            law = case[name]
            need(type(law) is list and 1 <= len(law) <= 4, "FLOW_LAW")
            need(all(type(r) is dict and set(r) == {"N", "p"} and type(r["N"]) is int
                     and 0 <= r["N"] <= 8 for r in law), "FLOW_COUNT_TYPE")
            need(sum(f(r["p"]) for r in law) == 1 and min(f(r["p"]) for r in law) > 0,
                 "PROBABILITY")
            mean = sum((f(r["p"]) * r["N"] for r in law), Fraction())
            moment = sum((f(r["p"]) * gamma ** r["N"] for r in law), Fraction())
            eq(out[name], {"mean_N": mean, "discount_moment": moment}, "FLOW_MOMENTS")
            eq(case["expected_" + name + "_moment"], moment, "REGISTERED_MOMENT")
        need(f(out["new"]["mean_N"]) > f(out["old"]["mean_N"]) and
             f(out["new"]["discount_moment"]) > f(out["old"]["discount_moment"]),
             "MEAN_N_DOES_NOT_ORDER_DISCOUNT_MOMENT")
    return {"case_id": case["id"], "relations_verified": True, "root_constructions": 0,
            "producer_imports": 0}


def at(value, path):
    for key in path:
        need(type(key) in (str, int) and type(key) is not bool, "MUTATION_PATH_TYPE")
        value = value[key]
    return value


def differences(a, b, path=()):
    if same(a, b):
        return []
    if type(a) is dict and type(b) is dict and set(a) == set(b):
        return [d for k in sorted(a) for d in differences(a[k], b[k], path + (k,))]
    if type(a) is list and type(b) is list and len(a) == len(b):
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in differences(x, y, path + (i,))]
    return [path]


def verify_negative(saved, positive, spec):
    need(type(saved) is dict and set(saved) == {"id", "case_id", "mutation", "record",
             "expected_code", "actual_code", "rejected"}, "NEGATIVE_SCHEMA")
    need(saved["id"] == spec["id"] and saved["case_id"] == spec["case_id"] and
         saved["rejected"] is True, "NEGATIVE_IDENTITY")
    need(type(saved["mutation"]) is dict and set(saved["mutation"]) == {"path", "old", "new"},
         "MUTATION_SCHEMA")
    path = spec["path"]
    eq(saved["mutation"]["path"], path, "REGISTERED_MUTATION_PATH")
    old, new = at(positive, path), at(saved["record"], path)
    eq(saved["mutation"]["old"], old, "MUTATION_OLD")
    eq(saved["mutation"]["new"], new, "MUTATION_NEW")
    need(differences(positive, saved["record"]) == [tuple(path)], "ONE_NON_NOOP_MUTATION")
    if spec["operation"] == "literal":
        eq(new, spec["value"], "REGISTERED_MUTATION_VALUE")
    elif spec["operation"] == "copy_path":
        eq(new, at(positive, spec["value"]), "REGISTERED_MUTATION_VALUE")
    else:
        need(spec["operation"] == "add_q96_unit" and f(new) - f(old) == Fraction(1, 1 << 96),
             "REGISTERED_MUTATION_VALUE")
    need(saved["expected_code"] == saved["actual_code"] == spec["expected_code"],
         "REGISTERED_REJECTION_CODE")
    try:
        verify_case(saved["record"])
    except Rejected as error:
        actual_code = str(error)
        need(actual_code == spec["expected_code"], "INDEPENDENT_REJECTION_CODE")
    else:
        raise Rejected("MUTATION_WAS_ACCEPTED")
    return {"id": spec["id"], "rejected": True, "code": actual_code}
