from itertools import product
from ..direct_flight.simulator import check, encode
from ..direct_flight_float.ledger import TIMES, publication
from ..direct_flight_grant.grant import FEES
from .admission import account, describe, plans, upper, CAPS, POLICIES, HOLD, FIELDS

STRESS = ("histories","admitted","sales","zero_sales_open","lowest_final","highest_final")


def eligibility(m, wire, fee):
    return [int(m > 2), int(wire+fee+13*m > HOLD)]


def measure(items, paths, costs, balance, mode, wire, fee):
    paid = (3,)*len(items)
    given, observed = upper(costs,balance)
    policies = []
    for rule in POLICIES:
        original = account(items,paid,balance,mode,rule,wire,fee)
        stress_rows = [account(items,answers,balance,mode,rule,wire,fee) for answers in paths]
        stress = [len(paths),sum(row[8] for row in stress_rows),sum(row[9] for row in stress_rows),
                  sum(row[18] for row in stress_rows),min(row[16]+balance for row in stress_rows),
                  max(row[16]+balance for row in stress_rows)]
        check(0 <= original[9] == original[8] <= given <= observed and stress[4] >= 0, "upper bounds")
        policies.append([original,stress])
    counts = [p[0][8] for p in policies]
    check(counts[-1] == given, "two-event protected optimum")
    return [given,observed,*policies]


def deployment(actual, days, reference, capital, reverse):
    prices = publication(actual,reverse)
    wire = sum(prices.values())
    events = [r for rights,_ in days for r in rights]
    items = [describe(e) for e in events]
    m = len(items)
    check(m == reference["paid"] and wire == reference["wire"], "same recorded cost")
    fees = reference["fees"]
    output = dict(m=m,wire=wire,info={})
    for method in FEES:
        fee = fees[method]
        flags = eligibility(m,wire,fee)
        if any(flags):
            output["info"][method] = dict(outside=flags,fee=fee)
            continue
        paths = list(product(*(range(len(z.outcomes)) for z in items)))
        info = dict(outside=flags,fee=fee,paths=len(paths),methods={})
        for mode in TIMES:
            bounds = plans(items,prices,fee,mode)
            k = (4*FEES.index(method)+1)*len(TIMES)+TIMES.index(mode)
            check(bounds[-1][1] == capital["scenarios"]["paid"]["readings"][k][2], "old all-serve minimum")
            check(all(a >= b for a,b in bounds), "fixed hold provides recorded funding")
            values = []
            for balance in CAPS:
                state = measure(items,paths,bounds,balance,mode,wire,fee)
                for case in state[2:]:
                    row = case[0]
                    if row[0] and row[8] == m:
                        old = reference["policies"]["first"]["funds"][FEES.index(method)]["budget"]
                        check(row[16] == old-8000*m, "old all-admit net")
                values.append(state)
            info["methods"][mode] = dict(plans=bounds,values=values)
        output["info"][method] = info
    return output


def compact(panel):
    """Dictionary coding identical cost rows within one deployment."""
    keys, lookup = [], {}
    for item in panel["info"].values():
        for row in item.get("methods", {}).values():
            indices = []
            for given, observed, *variants in row["values"]:
                points = [given,observed]
                for actual,stress in variants:
                    data = [actual,stress[:4]]
                    key = encode(data)
                    if key not in lookup:
                        lookup[key] = len(keys)
                        keys.append(data)
                    points.extend([lookup[key], *stress[4:]])
                indices.append(points)
            row["values"] = indices
    panel["keys"] = keys
    return panel


def restore(panel, method, mode, balance):
    record = panel["info"][method]
    if any(record["outside"]):
        return None
    a,b,*values = record["methods"][mode]["values"][CAPS.index(balance)]
    variants = []
    for idx in range(0,len(values),3):
        key, low, high = values[idx:idx+3]
        row, stress = panel["keys"][key]
        variants.append((row, [*stress,low,high]))
    return a,b,variants


def summary(panels, method, mode, balance):
    def total(rows):
        return list(map(sum,zip(*rows,strict=True)))
    fits = [restore(p,method,mode,balance) for p in panels]
    rows = [r for r in fits if r is not None]
    check(rows, "no applicable history in report")
    result = dict(outside=len(panels)-len(rows), protected=sum(r[0] for r in rows), informed=sum(r[1] for r in rows))
    for i,k in enumerate(POLICIES):
        actual = total(r[2][i][0] for r in rows)
        stress = [r[2][i][1] for r in rows]
        totals = total(row[:4] for row in stress)+[min(row[4] for row in stress),max(row[5] for row in stress)]
        result[k] = dict(replay=dict(zip(FIELDS,actual,strict=True)),stress=dict(zip(STRESS,totals,strict=True)))
    return result
