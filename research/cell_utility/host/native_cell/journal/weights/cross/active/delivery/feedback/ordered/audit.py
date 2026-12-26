"""Independent forward enumeration of earlier strings by cost and lexical order, plus IPC reconciliation."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys

from stream_owner import require
from ..allocation.run import project_panel
from ..barrier.codec import ARMS, rule
from ..insertion.model import rows
from ..solo.audit import charge, size
from ..solo.verifier import Review


BASE = Path(__file__).parent
CASES = ("K", "C")


def saved():
    return (json.loads((BASE/"results.json").read_text()),
            json.loads((BASE.parent/"barrier"/"results.json").read_text())["runs"]["L"])


def prior_count(observed, mode):
    """Count lower-cost words and lexical ties. The sender uses suffix unranking instead."""
    pairs = list(rows(observed))
    if mode is None:
        return sum(y*3**i for i, (_, y) in enumerate(reversed(pairs[:-1])))
    cost = sum(y != (mode >> s & 1) for s, y in pairs)
    active = Counter({(0, 0, 0): 1})
    for i, (_, target) in enumerate(pairs):
        updated = Counter()
        for (state, errors, comparison), n in active.items():
            for y in range(3 if i+1 < len(pairs) else 1):
                err = errors+int(y != (mode >> state & 1))
                cmp = comparison or ((y > target)-(y < target))
                if err > cost or (err == cost and cmp > 0):
                    continue
                following = 0 if not y else y+(2 if state else 0)
                updated[following, err, cmp] += n
        active = updated
    require(active[0, cost, 0] == 1, "observed string missing")
    return sum(n for (_, e, order), n in active.items() if e < cost or order < 0)


def lengths(n, order):
    size = 3**(n-1)
    require(0 <= order < size, "outside alphabet")
    w = ((size-1).bit_length()+7)//8
    cursor, count = 0, 1
    while order >= count:
        cursor += 1
        count += 256**cursor
    prefix = w-int(255*(order+1) <= 256**w-size)
    require(cursor <= prefix <= w, "length inequality")
    return dict(K=cursor, C=prefix)


def uniform(n):
    size = 3**(n-1)
    w = ((size-1).bit_length()+7)//8
    total, rest = 0, size
    for width in range(w+1):
        take = min(256**width, rest)
        total += width*take
        rest -= take
    return dict(K=Fraction(total, size), C=w-Fraction((256**w-size)//255, size))


def geometry(archive):
    shape = Counter()
    uniform_sum = Counter()
    expected = {}
    for domain in ("airline", "retail"):
        groups, _ = project_panel(archive, domain, False)
        for name, stream in groups.items():
            key = domain+"_"+name
            lane = {case: {k: Counter() for k in ARMS} for case in CASES}
            ref = {k: Review(rule(k)) for k in ARMS}
            for i, index in enumerate(sorted(stream, key=lambda x: x[::-1])):
                observed = stream[index]
                s = sum(len(w)+1 for w in observed)
                require(1 <= s <= 64, "size range")
                proof = ((3**(s-1)-1).bit_length()+7)//8
                shape.update(trials=1, steps=s, windows=len(observed), proof=proof,
                             lost_proof=proof if i == 0 else 0)
                uniform_sum.update(uniform(s))
                if i == len(stream)//2:
                    ref["Xc"].fixed = 9
                # These intermediate values never leave this local calculation.
                ranks = {}
                for k in ARMS:
                    mode = None if k == "T" else ref[k].mask()
                    if mode not in ranks:
                        ranks[mode] = prior_count(observed, mode)
                    for case, m in lengths(s, ranks[mode]).items():
                        lane[case][k].update(octets=m, empty=int(m == 0), retry=m if i == 0 else 0)
                    if k == "Fc" or (k == "Xc" and i < len(stream)//2 and i % 3 == 0):
                        ref[k].update(observed)
            expected[key] = lane
    return dict(summary=shape, expected=expected, uniform={k: str(v) for k, v in uniform_sum.items()})


def reconcile(panel, before, design, case):
    n = design["summary"]["trials"]
    streams = len(panel["services"])
    require(before["services"].keys() == panel["services"].keys() == design["expected"].keys(), "panel changed")
    clocks, totals = Counter(), {k: Counter() for k in ARMS}
    by_lane = {}
    outside = 0
    for key, trial in panel["services"].items():
        old = before["services"][key]
        require(all(old["usage"][z] == trial["usage"][z] for z in ("trials", "steps", "windows")), "shape")
        clocks.update(service_ns=trial["elapsed_ns"], sdk_ns=trial["usage"]["sdk_ns"])
        outside += sum(amount for tag, amount in trial["routes"]["Xc"]["states"].items() if tag != "0")
        for k in ARMS:
            previous, current = old["routes"][k], trial["routes"][k]
            require(all(current[z] == previous[z] for z in ("learned", "states")), "training scope")
            exp = design["expected"][key][case][k]
            require(current["costs"] == dict(errors=previous["costs"]["errors"],
                    octets=exp["octets"], empty=exp["empty"]), "different order, length or preparation")
            totals[k].update(current["costs"])
            totals[k].update(retry=exp["retry"], learned=current["learned"])
        by_lane[key] = {k: trial["routes"][k]["costs"]["octets"]-trial["routes"]["Fc"]["costs"]["octets"]
                        for k in ("D", "P", "T")}
    bills = {}
    for k, link in panel["traffic"].items():
        first, lost, repeat = (link[z] for z in ("first", "lost_retry", "repeat"))
        escapes = outside if k == "Xc" and case == "K" else 0
        require(first["sent"] == 2*n+escapes+totals[k]["octets"], "length not paid")
        require(first["received"] == n+design["summary"]["proof"], "receipt")
        require(lost["sent"] == 2*streams+totals[k]["retry"], "retry body")
        require(lost["received"] == streams+design["summary"]["lost_proof"], "retry proof")
        for col in ("n", "sent", "received"):
            require(first[col] == lost[col]+repeat[col] and link["prepare"][col] == n, "repeat or activation")
        for phase in ("attach", "order", "incomplete", "lost_retry", "denied", "close"):
            require(link[phase]["n"] == streams, "negative controls")
        if k == "Xc":
            for phase in ("expired", "expired_start", "withdraw", "unauthorized"):
                require(link[phase]["n"] == streams, "withdrawal")
        require(("grant" in link) == (k in ("Fc", "Xc")), "scope")
        for mode, extra in (("minimal", n*int(k in ("Fc", "Xc"))), ("full", first["sent"]+2*n)):
            require(link[mode]["sent"] == 2*n+extra+first["received"], "audit material")
            require(link[mode]["received"] == link[mode]["n"] == n, "audit counts")
        parts = dict(activate=2*n, deliver=size(first), lost=size(lost), enroll=charge(link, "attach", "grant"),
                     close=charge(link, "commit", "close", "read", "denied", "withdraw"),
                     probes=charge(link, "pending", "incomplete", "repeat", "order", "expired", "expired_start",
                                   "unauthorized"),
                     minimal=charge(link, "minimal", "minimal_close", "minimal_retire"),
                     full=charge(link, "full", "full_close", "full_retire"))
        actual = sum(parts.values())
        require(actual == sum(map(size, link.values())), "unpaid exchange")
        hot = parts["activate"]+parts["deliver"]
        live = hot+parts["lost"]
        cold = live+parts["enroll"]+parts["close"]
        parts.update(all=actual, hot=hot, live=live, cold=cold, header=2*n+escapes)
        for level in ("hot", "live", "cold"):
            for mode in ("minimal", "full"):
                parts[level+"_"+mode] = parts[level]+parts[mode]
        if case == "K":
            # Explicit 1 B m in addition to a 2 B (seq,s,status) header, with no exceptional prefix.
            parts.update(dedicated_hot=hot+n-escapes, dedicated_live=live+n-escapes+streams,
                         dedicated_live_full=parts["live_full"]+2*(n-escapes)+streams)
        parts["saved_over_L"] = charge(before["traffic"][k], "first", "prepare")-hot
        bills[k] = parts
        for leg, measured in link.items():
            clocks[leg.split("_")[0]+"_ns"] += measured["ns"]
            clocks.update(sent=measured["sent"], received=measured["received"])
    require(clocks["sent"]+clocks["received"] == sum(v["all"] for v in bills.values()), "IPC total")
    return dict(clocks=clocks, outcomes=totals, margins=by_lane, bills=bills)


def summarize(results, before, design):
    return {case: reconcile(results["runs"][case], before, design, case) for case in CASES}


if __name__ == "__main__":
    design = geometry(sys.argv[1])
    print(json.dumps(dict(geometry=design, analysis=summarize(*saved(), design)), separators=(",", ":"),
                     sort_keys=True))
