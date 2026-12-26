"""Independent small-dimensional original-row vertex and dual references.

No import of conditional_route_lp or its compilation/evaluation functions.
The fixed qualifier supplies at most four synthetic rows and three free classes.
Every corner/coordinate-edge attempt is returned, including duplicates.
"""
from fractions import Fraction as Q
from itertools import product

def partition(spec):
    groups = {}
    for row in spec["rows"]:
        groups.setdefault(row["visible_class"], []).append(row)
    free, fixed = [], {}
    for key, rows in groups.items():
        allowed = tuple(mode for mode in ("static", "dynamic")
                        if all(row[mode] is not None for row in rows))
        if not allowed:
            raise ValueError("Reference: no common mode")
        if len(allowed) == 2:
            free.append(key)
        else:
            fixed[key] = Q(allowed[0] == "dynamic")
    if len(free) > 3:
        raise ValueError("This independent fixed-matrix reference has at most three free classes")
    return groups, tuple(free), fixed

def evaluate_rows(spec, probabilities):
    loss = Q()
    external = Q()
    row_returns = []
    for row in spec["rows"]:
        q = probabilities[row["visible_class"]]
        if not Q(0) <= q <= Q(1):
            raise ValueError("Reference probability domain")
        a, b = row["static"], row["dynamic"]
        if a is None:
            if q != 1: raise ValueError("Reference missing static support")
            l, e = b["loss"], b["external"]
        elif b is None:
            if q != 0: raise ValueError("Reference missing dynamic support")
            l, e = a["loss"], a["external"]
        else:
            l = (1-q)*a["loss"] + q*b["loss"]
            e = (1-q)*a["external"] + q*b["external"]
        loss += row["weight"]*l
        external += row["weight"]*e
        row_returns.append({"identity":row["identity"],"visible_class":row["visible_class"],
                            "q":q,"weighted_loss":row["weight"]*l,
                            "weighted_external":row["weight"]*e})
    return {"loss":loss,"external":external,"rows":tuple(row_returns),
            "feasible":external <= spec["ceiling"]}

def enumerate_vertices(spec):
    groups, free, fixed = partition(spec)
    attempts, feasible, corners = [], [], []
    def visit(q, kind, detail):
        point = dict(fixed)
        point.update(zip(free, q))
        returned = evaluate_rows(spec, point)
        item = {"kind":kind,"q":q,"detail":detail,"return":returned}
        attempts.append(item)
        if returned["feasible"]:
            feasible.append(item)
        return item
    for bits in product((0,1), repeat=len(free)):
        q = tuple(Q(bit) for bit in bits)
        corners.append(visit(q,"corner",None))
    edge_attempts = 0
    for j, key in enumerate(free):
        other = tuple(k for k in range(len(free)) if k != j)
        for bits in product((0,1), repeat=len(other)):
            edge_attempts += 1
            q0 = [Q() for _ in free]
            for k, bit in zip(other,bits): q0[k] = Q(bit)
            q1 = list(q0); q1[j] = Q(1)
            p0, p1 = dict(fixed), dict(fixed)
            p0.update(zip(free,q0)); p1.update(zip(free,q1))
            e0 = evaluate_rows(spec,p0)["external"]
            e1 = evaluate_rows(spec,p1)["external"]
            denominator = e1-e0
            detail = {"class_index":j,"other_bits":tuple(bits),"endpoint_external":(e0,e1)}
            if denominator == 0:
                attempts.append({"kind":"parallel_edge","detail":detail,"reason":"zero risk slope"})
                continue
            q0[j] = (spec["ceiling"]-e0)/denominator
            if not Q(0) <= q0[j] <= Q(1):
                attempts.append({"kind":"outside_edge","detail":detail,"q":tuple(q0)})
                continue
            visit(tuple(q0),"constraint_edge",detail)
    selected = min(feasible,key=lambda r:(r["return"]["loss"],r["q"])) if feasible else None
    feasible_corners = tuple(r for r in corners if r["return"]["feasible"])
    deterministic = min(feasible_corners,key=lambda r:(r["return"]["loss"],r["q"])) if feasible_corners else None
    return {"feasible":selected is not None,"best":selected,"deterministic":deterministic,
            "minimum_external":min(r["return"]["external"] for r in corners),
            "attempts":tuple(attempts),"corner_count":len(corners),
            "edge_attempt_count":edge_attempts,
            "scope":"Original-row independent corner and one-active-plane intersection enumeration"}

def audit_dual(spec, result):
    groups, free, fixed = partition(spec)
    if result["feasible"] is False:
        return {"feasible":False,"claimed_minimum":result["minimum_external"],
                "scope":"Infeasibility independently compared against all corners by caller"}
    q = result["probabilities"]
    if len(q) != len(free):
        raise ValueError("Reference class count")
    probabilities = dict(fixed)
    probabilities.update(zip(free,q))
    primal = evaluate_rows(spec,probabilities)
    price = result["dual_price"]
    dual = -price*spec["ceiling"]
    minimized = []
    for key, rows in groups.items():
        entries = []
        for mode in ("static","dynamic"):
            if all(row[mode] is not None for row in rows):
                loss = sum((row["weight"]*row[mode]["loss"] for row in rows),Q())
                moment = sum((row["weight"]*row[mode]["external"] for row in rows),Q())
                entries.append((mode,loss, moment, loss+price*moment))
        minimum = min(item[3] for item in entries)
        dual += minimum
        minimized.append({"class":key,"mode_values":tuple(entries),"minimum":minimum})
    fractional = tuple(key for key in free if Q(0)<probabilities[key]<Q(1))
    row_q = tuple((row["identity"],probabilities[row["visible_class"]]) for row in spec["rows"])
    flags = {"nonnegative_dual":price>=0,"primal_feasible":primal["feasible"],
             "complementary":price*(spec["ceiling"]-primal["external"])==0,
             "equal_objective":primal["loss"]==result["loss"]==result["dual_value"]==dual,
             "equal_external":primal["external"]==result["external"],
             "complete_row_mapping":row_q==result["row_probabilities"],
             "at_most_one_fractional_class":len(fractional)<=1}
    return {"feasible":True,"checks":flags,"passed":all(flags.values()),
            "primal":primal,"dual":dual,"class_minima":tuple(minimized),
            "fractional_classes":fractional,"row_probabilities":row_q}
