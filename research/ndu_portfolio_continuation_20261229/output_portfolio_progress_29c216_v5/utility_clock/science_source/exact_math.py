"""Registered exact objective-clock examples; not an arbitrary G+ support solver."""
from fractions import Fraction
from math import isqrt

BITS, RATIONAL_BITS = 96, 256
MAX_NODES, MAX_EDGES, MAX_PATHS = 8, 8, 8


class Rejected(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise Rejected(code)


def bounded(value):
    need(type(value) is Fraction, "EXACT_FRACTION")
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
         <= RATIONAL_BITS, "RATIONAL_BITS")
    return value


def q(value):
    need(type(value) is str and len(value) <= 80, "RATIONAL_TEXT")
    try:
        result = Fraction(value)
    except (ValueError, ZeroDivisionError):
        raise Rejected("RATIONAL_TEXT")
    need(str(result) == value, "CANONICAL_RATIONAL")
    return bounded(result)


def wire(value):
    if type(value) is Fraction:
        return str(bounded(value))
    if type(value) in (list, tuple):
        return [wire(x) for x in value]
    if type(value) is dict:
        return {k: wire(v) for k, v in value.items()}
    need(type(value) in (str, int, bool, type(None)), "WIRE_TYPE")
    return value


def sqrt_box(rad, counts):
    bounded(rad)
    need(rad >= 0, "ROOT_NEGATIVE")
    counts["root_constructions"] += 1
    need(counts["root_constructions"] <= 8, "ROOT_COUNT")
    scale = 1 << BITS
    k = isqrt((rad.numerator << (2 * BITS)) // rad.denominator)
    lo = Fraction(k, scale)
    hi = lo if lo * lo == rad else Fraction(k + 1, scale)
    return {"radicand": rad, "bits": BITS, "lower": lo, "upper": hi}


def risk_row(p, values, beta, h, counts):
    counts["row_calls"] += 1
    need(1 <= len(p) == len(values) <= 4, "ROW_SIZE")
    need(all(x >= 0 for x in p) and sum(p) == 1, "PROBABILITY")
    need(beta >= 0 and h > 0, "RISK_PARAMETERS")
    mean = sum((a * b for a, b in zip(p, values)), Fraction())
    variance = sum((a * b * b for a, b in zip(p, values)), Fraction()) - mean * mean
    deviations = [v - mean for v in values]
    support_lower = 1 - beta * max(map(abs, deviations))
    need(support_lower > 0, "REGISTERED_FULL_SUPPORT_ONLY")
    root = None
    if beta == 0 or variance == 0:
        value = (mean, mean)
        tau = (beta, beta) if variance == 0 else (Fraction(), Fraction())
        q_boxes = [(a, a) for a in p]
        mode = "BETA_ZERO" if beta == 0 else "CONSTANT_ROW"
    else:
        root = sqrt_box(h * (h + variance), counts)
        lo, hi = root["lower"], root["upper"]
        need(lo > 0, "ROOT_LOWER_ZERO")
        value = (mean + h * beta - beta * hi, mean + h * beta - beta * lo)
        tau = (h * beta / hi, h * beta / lo)
        q_boxes = []
        for a, d in zip(p, deviations):
            candidates = (a * (1 - tau[0] * d), a * (1 - tau[1] * d))
            q_boxes.append((min(candidates), max(candidates)))
        mode = "POSITIVE_FULL_SUPPORT"
    return {"p": p, "values": values, "beta": beta, "h": h,
            "mean": mean, "variance": variance, "deviations": deviations,
            "support_density_lower": support_lower, "root": root, "tau": tau,
            "q": q_boxes, "value": value, "mode": mode}


def validate_graph(graph):
    need(type(graph) is dict and set(graph) == {"root", "setup", "nodes"}, "GRAPH_SCHEMA")
    need(q(graph["setup"]) >= 0, "NEGATIVE_FEE")
    nodes = graph["nodes"]
    need(type(nodes) is list and 1 <= len(nodes) <= MAX_NODES, "NODE_CAP")
    table, edge_count = {}, 0
    for node in nodes:
        need(type(node) is dict and type(node.get("id")) is str
             and len(node["id"]) <= 24 and node["id"] not in table, "NODE_ID")
        need(type(node.get("rank")) is int and 0 <= node["rank"] <= 8, "FINITE_RANK")
        kind = node.get("kind")
        keys = {"id", "rank", "kind"} | {
            "stop": {"quality", "origin", "stop_fee"},
            "reset": {"child", "reset_fee"}, "flow": {"pre_fee", "edges"}
        }.get(kind, set())
        need(kind in ("stop", "reset", "flow") and set(node) == keys, "NODE_SCHEMA")
        if kind == "stop":
            q(node["quality"]); q(node["origin"])
            fees = [node["stop_fee"]]
        elif kind == "reset":
            fees = [node["reset_fee"]]
            edge_count += 1
        else:
            need(type(node["edges"]) is list and 1 <= len(node["edges"]) <= 4, "EDGE_CAP")
            need(all(type(e) is dict and set(e) == {"child", "p", "post_fee"}
                     for e in node["edges"]), "EDGE_SCHEMA")
            probs = [q(e["p"]) for e in node["edges"]]
            need(all(p > 0 for p in probs) and sum(probs) == 1, "PROBABILITY")
            fees = [node["pre_fee"]] + [e["post_fee"] for e in node["edges"]]
            edge_count += len(node["edges"])
        need(all(q(f) >= 0 for f in fees), "NEGATIVE_FEE")
        table[node["id"]] = node
    need(edge_count <= MAX_EDGES and graph["root"] in table, "GRAPH_CAP")
    def children(node):
        return ([node["child"]] if node["kind"] == "reset" else
                [e["child"] for e in node["edges"]] if node["kind"] == "flow" else [])
    for node in nodes:
        need(all(type(c) is str and c in table and table[c]["rank"] < node["rank"]
                 for c in children(node)), "STRICT_RANK_DECREASE")
    seen, todo = set(), [graph["root"]]
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name); todo.extend(children(table[name]))
    need(seen == set(table), "ALL_NODES_REACHABLE")
    return table


def nominal_paths(graph, gamma):
    table = validate_graph(graph)
    paths = []
    start = [{"kind": "setup", "node": graph["root"], "amount": q(graph["setup"]),
              "flow_exponent": 0}]
    pending = [(graph["root"], Fraction(1), 0, [], start)]
    while pending:
        name, p, n, route, fees = pending.pop()
        node = table[name]
        route = route + [name]
        if node["kind"] == "stop":
            full = fees + [{"kind": "stop", "node": name, "amount": q(node["stop_fee"]),
                            "flow_exponent": n}]
            paths.append({"route": route, "p": p, "N": n, "discount": gamma ** n,
                          "quality": q(node["quality"]), "origin": q(node["origin"]),
                          "fees": full})
        elif node["kind"] == "reset":
            pending.append((node["child"], p, n, route, fees + [
                {"kind": "reset", "node": name, "amount": q(node["reset_fee"]),
                 "flow_exponent": n}]))
        else:
            paid = fees + [{"kind": "pre", "node": name, "amount": q(node["pre_fee"]),
                            "flow_exponent": n}]
            for edge in reversed(node["edges"]):
                pending.append((edge["child"], p * q(edge["p"]), n + 1, route, paid + [
                    {"kind": "post", "node": name, "amount": q(edge["post_fee"]),
                     "flow_exponent": n + 1}]))
        need(len(paths) + len(pending) <= MAX_PATHS, "PATH_CAP")
    for path in paths:
        need(len(path["fees"]) <= 8, "FEE_EVENT_CAP")
        for fee in path["fees"]:
            fee["discounted"] = fee["amount"] * gamma ** fee["flow_exponent"]
    totals = {}
    functions = {
        "undiscounted_quality": lambda t: t["quality"],
        "discounted_quality": lambda t: t["discount"] * t["quality"],
        "discounted_origin": lambda t: t["discount"] * t["origin"],
        "discount_moment": lambda t: t["discount"],
        "mean_N": lambda t: Fraction(t["N"]),
        "undiscounted_fees": lambda t: sum(f["amount"] for f in t["fees"]),
        "discounted_fees": lambda t: sum(f["discounted"] for f in t["fees"])
    }
    for key, fn in functions.items():
        totals[key] = sum((t["p"] * fn(t) for t in paths), Fraction())
    totals["J0"] = totals["discounted_quality"] - totals["discounted_origin"] - totals["discounted_fees"]
    totals["N_distribution"] = [
        {"N": n, "p": sum((t["p"] for t in paths if t["N"] == n), Fraction())}
        for n in sorted({t["N"] for t in paths})]
    return paths, totals


def graph_value(graph, gamma, beta, h, counts):
    table = validate_graph(graph)
    need(0 < gamma <= 1, "DISCOUNT_DOMAIN")
    values, rows = {}, []
    for node in sorted(table.values(), key=lambda n: (n["rank"], n["id"])):
        kind, local = node["kind"], None
        if kind == "stop":
            v = q(node["quality"]) - q(node["origin"]) - q(node["stop_fee"])
            value = (v, v)
        elif kind == "reset":
            value = tuple(v - q(node["reset_fee"]) for v in values[node["child"]])
        else:
            children = [values[e["child"]] for e in node["edges"]]
            need(all(lo == hi for lo, hi in children), "NONEXACT_CHILD_NOT_REGISTERED")
            net = [v[0] - q(e["post_fee"]) for v, e in zip(children, node["edges"])]
            local = risk_row([q(e["p"]) for e in node["edges"]], net, beta, h, counts)
            value = tuple(-q(node["pre_fee"]) + gamma * v for v in local["value"])
        values[node["id"]] = value
        rows.append({"node": node, "value": value, "risk_row": local})
    paths, totals = nominal_paths(graph, gamma)
    counts["graph_evaluations"] += 1
    counts["node_rows"] += len(rows)
    counts["nominal_paths"] += len(paths)
    return {"rows": rows, "root_value": tuple(v - q(graph["setup"]) for v in values[graph["root"]]),
            "paths": paths, "nominal": totals}


def shift_graph(graph, shift, gamma):
    from copy import deepcopy
    result = deepcopy(graph)
    for node in result["nodes"]:
        if node["kind"] == "stop":
            node["origin"] = str(q(node["origin"]) - shift)
        elif node["kind"] == "flow":
            fee = q(node["pre_fee"]) - (1 - gamma) * shift
            need(fee >= 0, "COMPENSATION_OUTSIDE_NONNEGATIVE_DOMAIN")
            node["pre_fee"] = str(fee)
    validate_graph(result)
    return result


def transfer_certificate(certificate):
    need(certificate["current_information_measurable"] is True, "TRANSFER_NOT_ADAPTED")
    need(certificate["same_conditional_law_and_parameters"] is True, "TRANSFER_LAW_CHANGED")
    need(certificate["same_feasible_actions"] is True, "TRANSFER_INFEASIBLE")
    need(q(certificate["current_terminal_quality"]) >= q(certificate["future_terminal_quality"]),
         "TRANSFER_TERMINAL_DOMINANCE")
    need(q(certificate["current_future_fees"]) <= q(certificate["future_future_fees"]),
         "TRANSFER_COST_DOMINANCE")
    return True
