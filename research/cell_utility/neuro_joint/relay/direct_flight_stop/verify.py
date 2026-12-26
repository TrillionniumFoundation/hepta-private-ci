"""Split the previously paid tape before any query. Only reply to actual requests."""
import numpy as np
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check
from ..direct_flight_evidence.evidence import batch
from ..direct_flight_witness.price import INF
from .bounds import certificate

METHODS = ("ascending", "unresolved")


def separate(frames, notices):
    actual, hidden = {}, {i: [] for i in range(1, 8)}
    for t in sorted(frames):
        if t % 12 == 1:
            public = {}
        visible = [{} for _ in range(8)]
        for i, row in enumerate(frames[t]):
            for k, value in row.items():
                if not i or value < public.get(k, INF):
                    visible[i][k] = value
                else:
                    hidden[i].append((t, k, value))
        for row in visible:
            for k, value in row.items():
                public[k] = min(public.get(k, INF), value)
        actual[t] = visible
    reports, basic = [list(notices[0])], 0
    for rows in notices[1:]:
        received, n = batch(1, rows)
        reports.append(received)
        basic += n

    def reply(i):
        return batch(2, hidden[i])

    return actual, reports, basic, reply


def request(actual, notices, respond, method):
    check(method in METHODS, "protocol")
    seen, order, observations = {}, [], []
    charge = 0
    while True:
        cert, prices = certificate(actual, notices, seen)
        observations.append((dict(cert, charge=charge), prices))
        if "unresolved" not in cert["signs"]:
            break
        pending = [i for i in range(1, 8) if i not in seen]
        check(pending, "incomplete after all replies")
        if method == "unresolved":
            pending.sort(key=lambda i: cert["signs"][i] != "unresolved")
        sender = pending[0]
        seen[sender], n = respond(sender)
        charge += n
        order.append(sender)
    return order, observations


def verify_one(cert, prices, previous, exact=False):
    table = np.array(previous["values"])[:, 1:3]
    check((prices[0] <= table).all() and (table <= prices[1]).all(), "subset price envelopes")
    if exact:
        check((prices[0] == prices[1]).all(), "exact prices")
    for i, row in enumerate(previous["shares"]):
        for j, k in enumerate(("gross", "wire", "net")):
            a, b = cert[k][i]
            check(a <= row[j] <= b, "covered share")
            if exact:
                check(a == b, "full recovery")


def audit(actual, notices, reply, previous, prior, reverse, clocks):
    # Frozen full-table values never enter request().
    records = {}
    for method in reversed(METHODS) if reverse else METHODS:
        t = tick()
        order, stages = request(actual, notices, reply, method)
        clocks.setdefault(method, []).append(elapsed(t))
        records[method] = (order, stages)
    t = tick()
    full = {}
    charge = 0
    for i in range(1, 8):
        full[i], n = reply(i)
        charge += n
    complete, prices = certificate(actual, notices, full)
    verify_one(complete, prices, previous, True)
    check(charge == prior["costs"][2], "full disclosure charge")
    data = {}
    for name, (order, stages) in records.items():
        for cert, amounts in stages:
            verify_one(cert, amounts, previous)
            for i, (a, b) in enumerate(cert["net"]):
                lo, hi = prior["intervals"][i][4]
                check(lo <= 8*a <= 8*b <= hi, "contained in older net bounds")
        last = stages[-1][0]
        check(last["signs"] == complete["signs"], "valid stopping")
        check(last["charge"] == 6*len(order)+8*sum(len(full[i]) for i in order), "no free check")
        data[name] = dict(order=order, stages=[v for v, _ in stages])
    clocks.setdefault("verification", []).append(elapsed(t))
    return dict(full=charge, methods=data, signs=complete["signs"])
