"""Recreate ordered price dissemination. Reconstruct each directory independently."""
from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check
from ..direct_flight_witness.price import INF
from ..direct_flight_stop.bounds import certificate
from ..direct_flight_stop.verify import separate, verify_one, METHODS
from .codec import Directory, exchange, MODES

COLUMNS = ("buyers", "hidden", "full_split", "full_joined", *METHODS)


def history(actual):
    records = [{} for _ in range(8)]
    for t in sorted(actual):
        if t % 12 == 1:
            states = [{} for _ in range(8)]
        else:
            check(t-1 in actual, "missing delivered publication")
        for i, state in enumerate(states):
            records[i][t] = state.copy()
        changes = {}
        for row in actual[t]:
            for k, price in row.items():
                if price < states[0].get(k, INF):
                    changes[k] = min(changes.get(k, INF), price)
        for i, state in enumerate(states):
            if i == 0:
                state.update(changes)
                continue
            own = actual[t][i]
            reply = {k: v for k, v in changes.items() if v < own.get(k, INF)}
            state.update(own)
            state.update(reply)
            check(state == states[0], "peer publication")
    return records


def directories(records):
    out = [Directory(rows) for rows in records]
    check(all(d.entries == out[0].entries for d in out), "common context")
    return out


def reports(mode, notices, hidden, idx, clocks):
    basic, extra, combined = [], [], []
    decoded, rows = [notices[0]], {}
    start = tick()
    for i in range(1, 8):
        src, dst = idx[i], idx[0]
        _, n = exchange(1, mode, notices[i], [], src, dst)
        basic.append(n)
        _, n = exchange(2, mode, [], hidden[i], src, dst)
        extra.append(n)
    clocks.setdefault(mode+"_split", []).append(elapsed(start))
    start = tick()
    for i in range(1, 8):
        src, dst = idx[i], idx[0]
        (buyers, changes), n = exchange(3, mode, notices[i], hidden[i], src, dst)
        combined.append(n)
        decoded.append(buyers)
        rows[i] = changes
        if mode != "legacy":
            b, h = len(buyers), len(changes)
            check(n <= 7+7*b+6*h and basic[i-1]+extra[i-1] <= 12+7*b+6*h, "envelope")
    clocks.setdefault(mode+"_joined", []).append(elapsed(start))
    return basic, extra, combined, decoded, rows


def assess(frames, notices, prior, reference, reverse, clocks):
    t = tick()
    actual, notices, basic, reply = separate(frames, notices)
    hidden = {i: reply(i)[0] for i in range(1, 8)}
    clocks.setdefault("separate", []).append(elapsed(t))
    check(basic == prior["basic"], "original buyer notice charge")
    t = tick()
    records = history(actual)
    clocks.setdefault("public", []).append(elapsed(t))
    t = tick()
    idx = directories(records)
    clocks.setdefault("directory", []).append(elapsed(t))
    paths = {}
    charges = {}
    for mode in reversed(MODES) if reverse else MODES:
        t = tick()
        base, extra, combined, seen, changes = reports(mode, notices, hidden, idx, clocks)
        clocks.setdefault(mode, []).append(elapsed(t))
        paths[mode] = (seen, changes)
        a, b = sum(base), sum(extra)
        selective = [a+sum(extra[i-1] for i in prior["methods"][k]["order"]) for k in METHODS]
        charges[mode] = [a, b, a+b, sum(combined), *selective]
    legacy = charges["legacy"]
    check(legacy[:2] == [basic, prior["full"]] and legacy[2]-legacy[3] == 28, "legacy transfer")
    depth = []
    for j, key in enumerate(METHODS):
        case = prior["methods"][key]
        check(legacy[4+j] == basic+case["stages"][-1]["charge"], "actual queried peers")
        depth.append(1+len(case["order"]))
    t = tick()
    # All five exact decoded histories coincide. Evaluate their common integer tables once.
    for observed in paths.values():
        check(observed == paths["context"], "identical reports")
    cert, costs = certificate(actual, *paths["context"])
    verify_one(cert, costs, reference, True)
    check(cert["signs"] == prior["signs"], "same endpoint signs")
    clocks.setdefault("verify", []).append(elapsed(t))
    return dict(lengths=charges, depth=depth, before=prior["before"],
                counts=[sum(map(len, notices[1:])), sum(map(len, hidden.values())),
                        len(idx[0].entries), idx[0].bits])
