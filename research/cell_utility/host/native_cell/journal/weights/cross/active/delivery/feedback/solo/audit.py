"""Rebuild the byte counts from measured traffic, previous charges and public prefix shapes."""
from collections import Counter
import json
from pathlib import Path
import sys

from stream_owner import require
from ..allocation.run import project_panel


BASE = Path(__file__).parent
ROUTES = ("N", "A", "P", "D", "Fs", "Xs", "Fc", "Xc")


def saved():
    return (json.loads((BASE/"results.json").read_text()),
            json.loads((BASE.parent/"joint"/"results.json").read_text()))


def shapes(archive):
    from ..insertion.model import rows
    totals = Counter()
    for domain in ("airline", "retail"):
        groups, _ = project_panel(archive, domain, False)
        for feed in groups.values():
            for i, key in enumerate(sorted(feed, key=lambda x: x[::-1])):
                windows = feed[key]
                states, symbols = zip(*rows(windows))
                s = len(states)
                require(1 <= s <= 64 and 1 <= len(windows) <= 32, "bounded projection")
                recovered = tuple(0 if not z else 2-z % 2 for z in states[1:])+(0,)
                require(recovered == symbols and states.count(0) == len(windows), "prefix identity")
                octets = ((3**(s-1)-1).bit_length()+7)//8
                totals.update(trials=1, steps=s, windows=len(windows), proof=octets,
                              loss_proof=octets if i == 0 else 0)
                totals["max_steps"] = max(totals["max_steps"], s)
    return totals


def size(row):
    return row["sent"]+row["received"]


def charge(t, *legs):
    return sum(size(t.get(k, Counter())) for k in legs)


def summarize(report, prior, geometry):
    require(report["services"].keys() == prior["services"].keys(), "lane coverage")
    streams = len(report["services"])
    observed = Counter()
    by_arm = {k: Counter() for k in ROUTES}
    conditions = {k: Counter() for k in ROUTES}
    by_lane = {}
    for key, service in report["services"].items():
        previous = prior["services"][key]
        usage = service["usage"]
        n = usage["trials"]
        require(all(usage[k] == previous["usage"][k] for k in ("steps", "trials", "windows")), "panel changed")
        observed.update(usage)
        branches = service["routes"]
        by_lane[key] = {k: branches["D"]["costs"]["octets"]-x["costs"]["octets"]
                        for k, x in branches.items()}
        for k in ROUTES:
            record = branches[k]
            if k.startswith("X"):
                half = n//2
                accepted = (half+2)//3
                expected = {"0": accepted, "1": (half+1)//3, "2": half//3, "3": n-half}
            else:
                dynamic = k.startswith("F")
                accepted = n if dynamic else 0
                expected = {"0" if dynamic else "3": n}
                require(record["costs"] == previous["costs"]["full" if dynamic else k], "different actions")
            require(record["learned"] == accepted and record["states"] == expected, "invalid feedback ledger")
            if k.endswith("s"):
                require(record == branches[k[0]+"c"], "receipt-dependent control")
            conditions[k].update(expected)
            by_arm[k].update(record["costs"])
            by_arm[k]["learned"] += accepted
    require(all(observed[k] == geometry[k] for k in ("steps", "trials", "windows")), "panel geometry")
    n = geometry["trials"]
    prices, timed = {}, {}
    for k in ROUTES:
        traffic = report["traffic"][k]
        first, lost, repeats = (traffic[z] for z in ("first", "lost_retry", "repeat"))
        width = 1+int(k.endswith("s"))
        measured = by_arm[k]
        require(first["sent"] == 2*n+measured["octets"], "request header not paid")
        require(first["received"] == width*n+geometry["proof"], "receipt width")
        require(first["n"] == n and lost["n"] == streams, "opportunities")
        require(lost["received"] == width*streams+geometry["loss_proof"], "lost receipt")
        for item in ("sent", "received", "n"):
            require(first[item] == lost[item]+repeats[item], "repeat differs")
            require(traffic["prepare"][item] == geometry["steps"], "barrier count")
        for review, extra in (("minimal", n*int(k.endswith("c"))), ("full", first["sent"])):
            test = traffic[review]
            require(test["sent"] == 2*n+first["received"]+extra and test["n"] == test["received"] == n,
                    "verification traffic")
            require(size(traffic[review+"_close"]) == 3*streams, "review closure")
            if k.startswith("X"):
                require(size(traffic[review+"_retire"]) == 3*streams, "review retirement")
        require(("grant" in traffic) == (len(k) == 2), "learning control")
        for leg in ("conflict", "truncated", "denied", "close", "attach"):
            require(traffic[leg]["n"] == streams, "required control absent")
        require(traffic["pending"]["n"] == n+streams, "missing staged receipts")
        if k.startswith("X"):
            for leg in ("unauthorized", "expired_business", "expired", "withdraw"):
                require(traffic[leg]["n"] == streams, "missing negative controls")
        amounts = dict(
            deliver=size(first), barrier=size(traffic["prepare"]), recovery=size(lost),
            enrollment=charge(traffic, "attach", "grant"),
            lifecycle=charge(traffic, "commit", "close", "read", "denied", "withdraw"),
            probes=charge(traffic, "truncated", "conflict", "repeat", "expired_business",
                          "expired", "unauthorized", "pending"),
            minimal=charge(traffic, "minimal", "minimal_retire", "minimal_close"),
            full=charge(traffic, "full", "full_retire", "full_close"))
        total = sum(amounts.values())
        require(total == sum(map(size, traffic.values())), "extra uncharged bytes")
        hot = amounts["deliver"]+amounts["barrier"]
        live = hot+amounts["recovery"]
        cold = live+amounts["enrollment"]+amounts["lifecycle"]
        amounts.update(hot=hot, live=live, cold=cold, all=total)
        for case in ("hot", "live", "cold"):
            for method in ("minimal", "full"):
                amounts[case+"_"+method] = amounts[case]+amounts[method]
        prices[k] = amounts
        timed[k] = sum(x["ns"] for x in traffic.values())
    savings = {k: {case: prices["D"][case]-value for case, value in p.items()} for k, p in prices.items()}
    return dict(sdk=observed, states=conditions, bills=by_arm, prices=prices, saved_over_D=savings,
                payload_saved=by_lane, ipc_ns=timed, measured_B=sum(v["all"] for v in prices.values()))


if __name__ == "__main__":
    shape = shapes(sys.argv[1])
    print(json.dumps(dict(geometry=shape, **summarize(*saved(), shape)), sort_keys=True, separators=(",", ":")))
