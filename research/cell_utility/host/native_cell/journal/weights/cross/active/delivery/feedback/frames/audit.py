"""Integer bounds, direct lengths and fee checks. No SDK run, reader or receipt codec here."""
from collections import Counter, defaultdict
import json
from math import comb
from pathlib import Path
import sys


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def bits(states):
    check(states >= 1, "empty support")
    return (states-1).bit_length()


def octets(states):
    return (bits(states)+7)//8


def wire(leg):
    return leg["sent"]+leg["received"]


def native(d):
    return sum(v for k, v in d.items() if k.endswith(("_in", "_out")))


def invariant(d):
    return {k: v for k, v in d.items() if k != "ns" and not k.endswith("_ns")}


def conditional():
    rows = dict(header=10*120*32*2*64, receipt=120*2+1, long_receipt=65535*2+1,
                matched_receipt=3, q24=((1 << 24)-1)**5)
    return {k: dict(states=n, bits=bits(n), octets=octets(n)) for k, n in rows.items()}


# Post-run constructive witness. This was not used by the measured pipes.
MAX_SYMBOLS = 256*65


def population(n, zeros):
    return comb(n, zeros) << (n-zeros) if 0 <= zeros <= n else 0


def witness(symbols):
    s, m = len(symbols), symbols.count(0)
    check(1 <= s <= 65 and symbols[-1] == 0, "small complete audit")
    shape = MAX_SYMBOLS+s*(s-1)//2+m
    zeros, rank = m-1, 0
    for left, y in zip(range(s-2, -1, -1), symbols[:-1], strict=True):
        check(y in (0, 1, 2), "trial symbol")
        rank += sum(population(left, zeros-(c == 0)) for c in range(y))
        zeros -= y == 0
    return shape.to_bytes(2, "big")+rank.to_bytes(octets(population(s-1, m-1)), "big")


def decode_witness(packet):
    ordinal = int.from_bytes(packet[:2], "big")-MAX_SYMBOLS
    check(0 < ordinal <= 65*66//2, "shape")
    s = 1
    while ordinal > s:
        ordinal -= s
        s += 1
    zeros = ordinal-1
    count = population(s-1, zeros)
    rank = int.from_bytes(packet[2:], "big")
    check(len(packet) == 2+octets(count) and rank < count, "rank")
    out = []
    for left in range(s-2, -1, -1):
        for c in (0, 1, 2):
            block = population(left, zeros-(c == 0))
            if rank < block:
                out.append(c)
                zeros -= c == 0
                break
            rank -= block
    return out+[0]


def evidence(archive, domain, saved):
    # Reconstruct exact audit sizes from the public projection without
    # reading measured packets, private approval material or host state.
    from ..drift.audit import direct, observations
    from ..drift.panel import load, schedule

    inventory, students, held = load(archive, domain)
    check(inventory == saved["inventory"], "archive mismatch")
    info = Counter()
    original = Counter()
    for rotation in range(3):
        past = []
        for i, teacher, _ in schedule(len(held["gpt"]), rotation):
            actual = held[teacher][i]
            if not actual:
                continue
            y = [v for _, v in observations(actual)]
            s, m = len(y), len(actual)
            check(y[-1] == 0 and y.count(0) == m and s <= 65, "trial support")
            # No more than 64 calls in total here. The per-window cap is inactive.
            ternary = 3**(s-1)
            windows_known = comb(s-1, m-1)*2**(s-m)
            alternative = witness(y)
            check(decode_witness(alternative) == y and len(alternative) == 2+octets(windows_known),
                  "count-conditioned audit")
            info.update(trials=1, symbols=s, windows=m, minimum_bits=bits(ternary),
                        symbol_B=octets(ternary), with_count_bits=bits(windows_known),
                        with_count_B=octets(windows_known))
            info["largest"] = max(s, info["largest"])
            for name in saved["arms"]:
                q = direct(past, students, name)
                token = [info["trials"], q, y]
                original[name] += 4+len(json.dumps(token, separators=(",", ":")).encode())
            past.append(actual)
    for name, arm in saved["arms"].items():
        check(arm["old"]["audit"]["received"] == original[name], "original transcript length")
        size = info["symbol_B"]+(6+15*(name != "packed"))*info["trials"]
        check(arm["short"]["audit"]["received"] == size, "compact transcript length")
    return dict(info)


def verify_arm(name, x, previous, n):
    trained = name in {"gpt", "claude", "o4", "equal", "pool", "blend"}
    online = name in {"all", "four", "blend"}
    rolling = name in {"four", "blend"}
    old, short = x["old"], x["short"]
    check(x["tests"] == previous["groups"]["all"]["trials"] == n, "different trial count")
    check(x["payload"] == previous["groups"]["all"]["payload"], "different payload")
    for k, target in (("source", "training"), ("sender", "sender"), ("old_reader", "receiver")):
        check(invariant(x[k]) == invariant(previous[target]), "work mismatch")
    counts = dict(attach=1, serve=n, repeat=n, audit=n, retired=1, denied=1)
    for legs in (old, short):
        check({k: v["n"] for k, v in legs.items()} == counts, "missing check")
        check(invariant(legs["repeat"]) == invariant(legs["serve"]), "repeat cost")
    for label in set(counts)-{"attach"}:
        check(invariant(old[label]) == invariant(previous["ipc"][label]), "prior service cost")
    expected = dict(invariant(x["old_reader"]))
    if online:
        expected.update(added=n, resets=3, cleared=8 if rolling else 0)
    if rolling:
        expected.update(checked=n, evicted=n-3*4)
    check(expected == invariant(x["short_reader"]), "missed update, expiration or reset")
    check(old["attach"]["received"] == 5 and short["attach"]["received"] == 1, "registration ACK")
    check(short["attach"]["sent"] == 3+32+8+32+8+96+96*online+15*trained, "enrollment size")
    for legs, header, receipt, query, denial in ((old, 11, 7, 6, 5), (short, 3, 1, 2, 1)):
        check(legs["serve"]["sent"] == header*n+x["payload"], "delivery length")
        check(legs["serve"]["received"] == receipt*n, "receipt length")
        check(legs["audit"]["sent"] == query*n, "audit length")
        check(legs["denied"]["sent"] == query and legs["denied"]["received"]
              == legs["retired"]["received"] == denial, "closed source")
    check(short["retired"]["sent"] == old["retired"]["sent"]-8, "retired copy")
    check(short["audit"]["received"] >= n*(6+15*(name != "packed")), "omitted table")


def fees(row, side, share):
    ipc = row[side]
    rust = native(row["sender"])+native(row[side+"_reader"])
    out = Counter({k+"_B": wire(v) for k, v in ipc.items()})
    out.update({k+"_ns": v["ns"] for k, v in ipc.items()})
    out.update(prelude_B=share, native_B=rust, ack_B=ipc["serve"]["received"],
               payload_B=row["payload"], encode_ns=sum(v.get("encode_ns", 0) for v in ipc.values()))
    out.update(registration_B=share+wire(ipc["attach"]))
    app = out["registration_B"]+wire(ipc["serve"])
    out.update(application_B=app, with_native_B=app+rust, full_B=share+sum(map(wire, ipc.values()))+rust)
    return out


def summarize(results, previous):
    report = {}
    totals = {s: defaultdict(Counter) for s in ("old", "short")}
    domains = results["domains"]
    check(domains.keys() == previous["domains"].keys() == {"airline", "retail"}, "domains")
    events, work = defaultdict(Counter), Counter()
    for domain, part in domains.items():
        before = previous["domains"][domain]
        check(part["phases"] == before["phases"] and part["inventory"] == before["source"],
              "projection changed")
        check(invariant(part["sdk"]) == invariant(before["sdk"]), "SDK tasks")
        n = part["sdk"]["trials"]
        check(n == (51 if domain == "airline" else 114), "trials")
        check(part["paired_messages"] == 10*(3+3*n), "missing pairs")
        check(part["arms"].keys() == before["arms"].keys() and len(part["arms"]) == 10,
              "comparison arms")
        check(part["common"]["received"] == part["common"]["n"] == 1, "common ready")
        common = wire(part["common"])
        work.update(part["sdk"])
        work.update(paired=part["paired_messages"], common_B=common)
        for side in totals:
            close = part[side+"_close"]
            check(close["n"] == 1 and close["sent"] == (5 if side == "old" else 1), "close")
            work[side+"_close_B"] += wire(close)
        for name, row in part["arms"].items():
            verify_arm(name, row, before["arms"][name], n)
            for k in ("added", "checked", "evicted", "cleared", "resets"):
                if k in row["short_reader"]:
                    events[name][k] += row["short_reader"][k]
            work["shared_sender_B"] += native(row["sender"])
            for side, group in totals.items():
                group[name].update(fees(row, side, common if side == "short" else 0))
    for side, arms in totals.items():
        shared = work["common_B"]*9 if side == "short" else 0
        bundle = Counter()
        for key in ("registration_B", "application_B", "with_native_B", "full_B"):
            bundle[key] = sum(cost[key] for cost in arms.values())-shared
        bundle["with_close_B"] = bundle["full_B"]+work[side+"_close_B"]
        report[side] = dict(arms=arms, bundle=bundle)
    work["paired_B"] = sum(report[k]["bundle"]["with_close_B"] for k in totals)-work["shared_sender_B"]
    return dict(costs=report, common=work, updates=events, lower=conditional())


def read():
    root = Path(__file__).parent
    data = json.loads((root/"results.json").read_text())
    previous = json.loads((root.parent/"drift"/"results.json").read_text())
    return data, previous


def main(archive):
    results, previous = read()
    report = summarize(results, previous)
    report["evidence"] = {d: evidence(archive, d, p) for d, p in results["domains"].items()}
    return report


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), separators=(",", ":"), sort_keys=True))
