"""Reconcile paid setup, restart boundaries, byte receipts and the full ordered service."""
from collections import Counter
import json
from pathlib import Path
import sys

from stream_owner import require
from ..allocation.run import project_panel
from ..insertion.model import rows
from ..ordered.audit import prior_count, lengths
from ..solo.audit import size, charge
from .codec import ARMS, CASES, DOMAINS


BASE = Path(__file__).parent


def saved():
    return (json.loads((BASE/"results.json").read_text()),
            json.loads((BASE.parent/"ranking"/"results.json").read_text()))


def geometry(archive):
    summary = Counter()
    lanes = {}
    for domain in DOMAINS:
        groups, _ = project_panel(archive, domain, False)
        for name, feed in groups.items():
            evidence = {case: {k: Counter() for k in ARMS} for case in CASES}
            cumulative = {case: {k: Counter() for k in ("R", "X")} for case in CASES}
            for t, key in enumerate(sorted(feed, key=lambda x: x[::-1])):
                observed = feed[key]
                symbols = list(rows(observed))
                n = len(symbols)
                proof = ((3**(n-1)-1).bit_length()+7)//8
                summary.update(trials=1, steps=n, windows=len(observed), proof=proof,
                               lost_proof=proof if t == 0 else 0)
                costs = {i: lengths(n, prior_count(observed, i)) for i in (31, 11, 9)}
                errors = {i: sum((i >> state & 1) != bool(y) for state, y in symbols) for i in costs}
                for case in CASES:
                    for k in ARMS:
                        if k in ("A", "P"):
                            table = 31 if k == "A" else 11
                        elif k == "X" and t >= len(feed)//2:
                            table = 9
                        else:
                            account = cumulative[case][k]
                            table = 31 if account[31] <= account[11] else 11
                            if k == "R" or t % 3 == 0:
                                account.update({i: costs[i][case] for i in (31, 11)})
                        m = costs[table][case]
                        evidence[case][k].update(octets=m, errors=errors[11], ranking_errors=errors[table],
                                                 empty=int(m == 0), lost=m if t == 0 else 0)
            lanes[domain+"_"+name] = evidence
    return dict(shape=summary, lanes=lanes)


def validate(k, link, streams, sessions, n):
    singles = ("attach", "outside_scope", "denied", "close")
    for key in singles:
        require(link[key]["n"] == sessions, "session control")
    for key in ("order", "lost_retry", "incomplete"):
        require(link[key]["n"] == streams, "obligation")
    require(link["pending"]["n"] == n+streams and link["repeat"]["n"] == n-streams, "repetitions")
    require(link["commit"]["n"] == link["read"]["n"] == streams*(1+int(k == "X")), "boundary control")
    if k == "X":
        for key in ("expired", "expired_start", "withdraw", "unauthorized"):
            require(link[key]["n"] == streams, "withdrawal")
    if k == "R":
        require(link["expired_final"]["n"] == sessions, "final expiry")
    grant_count = streams if k == "X" else sessions if k == "R" else 0
    require(charge(link, "grant") == 109*grant_count, "eligibility")
    for key in ("reset", "no_previous"):
        require(link.get(key, {}).get("n", 0) == streams-sessions, "handoff")
    for mode in ("minimal", "full"):
        require(size(link[mode+"_attach"]) == 2*sessions and size(link[mode+"_close"]) == 4*sessions,
                "verifier lifecycle")
        require(charge(link, mode+"_reset") == 4*(streams-sessions), "verifier boundary")
        require(charge(link, mode+"_retire") == 4*streams*int(k == "X"), "verifier expiry")


def account(link, steps, started):
    primary = size(link["first"])+size(link["prepare"])
    live = primary+size(link["lost_retry"])
    parts = dict(open=charge(link, "attach"), eligibility=charge(link, "grant", "expired_final"),
                 controls=charge(link, "commit", "read", "denied", "close", "withdraw", "reset"),
                 probes=charge(link, "incomplete", "order", "repeat", "pending", "outside_scope",
                               "no_previous", "unauthorized", "expired", "expired_start"))
    for mode in ("minimal", "full"):
        parts[mode] = charge(link, mode, mode+"_attach", mode+"_reset", mode+"_retire", mode+"_close")
    total = live+sum(parts.values())
    require(total == sum(size(x) for x in link.values()), "omitted exchange")
    cold = live+parts["open"]+parts["eligibility"]+parts["controls"]
    parts.update(hot=primary, live=live, cold=cold, all=total, symbols=steps, accepted=started)
    for mode in ("minimal", "full"):
        parts["live_"+mode] = live+parts[mode]
        parts["cold_"+mode] = cold+parts[mode]
    return parts


def reconcile(panel, before, design, case, grouped):
    services = panel["services"]
    streams = len(services)
    sessions = len(DOMAINS) if grouped else streams
    require(set(services) == set(design["lanes"]) == set(before["services"]), "panel")
    clocks = Counter(panel["clocks"])
    require(clocks["sessions"] == sessions, "groups")
    n, shape = design["shape"]["trials"], design["shape"]
    routes, bills = {k: Counter() for k in ARMS}, {}
    inactive = 0
    for key, service in services.items():
        old = before["services"][key]
        usage = service["usage"]
        require(all(usage[t] == old["usage"][t] for t in ("steps", "trials", "windows")), "different feed")
        clocks["sdk_ns"] += usage["sdk_ns"]
        inactive += sum(n for s, n in service["routes"]["X"]["states"].items() if s != "0")
        for k in ARMS:
            current, previous = service["routes"][k], old["routes"][k]
            exp = Counter(design["lanes"][key][case][k])
            require(previous["learned"] == current["learned"] and previous["states"] == current["states"], "scope")
            if k != "X":
                require(previous == current, "unmatched baseline")
            routes[k].update(retry=exp.pop("lost"), learned=current["learned"])
            require(current["costs"] == dict(exp), "ordering changed")
            routes[k].update(exp)
    for k, link in panel["traffic"].items():
        validate(k, link, streams, sessions, n)
        cost = routes[k]
        special = inactive if k == "X" else 0
        first, lost, repeat = link["first"], link["lost_retry"], link["repeat"]
        for field in ("n", "sent", "received"):
            require(link["prepare"][field] == n and first[field] == lost[field]+repeat[field], "order or retry")
        require(first["sent"] == 2*n+special*int(case == "K")+cost["octets"], "length")
        require(first["received"] == n+shape["proof"] and lost["received"] == streams+shape["lost_proof"], "ACK")
        require(lost["sent"] == 2*streams+cost["retry"], "loss")
        require(link["minimal"]["sent"] == n+special+first["received"], "short receipt")
        require(link["full"]["sent"] == 2*n+size(first), "full materials")
        for mode in ("minimal", "full"):
            require(link[mode]["n"] == link[mode]["received"] == n, "verification response")
        for op, report in link.items():
            clocks.update(sent=report["sent"], received=report["received"])
            clocks[op.split("_")[0]+"_ns"] += report["ns"]
        bills[k] = account(link, shape["steps"], cost["learned"])
        if k != "X":
            old_link = before["traffic"][k]
            for op in ("prepare", "first", "lost_retry"):
                require(size(link[op]) == size(old_link[op]), "changed first price")
            bills[k]["summary_saving"] = charge(old_link, "minimal", "minimal_close")-bills[k]["minimal"]
            bills[k]["full_saving"] = charge(old_link, "full", "full_close")-bills[k]["full"]
    require(clocks["sent"]+clocks["received"] == sum(x["all"] for x in bills.values()), "total")
    payback = {}
    for level in ("live", "live_minimal", "live_full"):
        best = min(bills[k][level] for k in ("A", "P"))
        gain = best-bills["R"][level]
        startup = bills["R"]["eligibility"]
        cold = level.replace("live", "cold")
        require(min(bills[k][cold] for k in ("A", "P"))-bills["R"][cold] == gain-startup, "extra cost")
        payback[level] = dict(gain=gain, eligibility=startup, cold_gain=gain-startup,
                              batches_for_profit=startup//gain+1 if gain > 0 else None)
    return dict(clocks=clocks, routes=routes, bills=bills, payback=payback)


def summarize(data, prior, design):
    out = {}
    for case in CASES:
        for mode in ("one", "group"):
            label = case+"_"+mode
            out[label] = reconcile(data["runs"][label], prior["runs"][case], design, case, mode == "group")
        require(out[case+"_one"]["routes"] == out[case+"_group"]["routes"], "cross-flow evidence")
    return out


if __name__ == "__main__":
    design = geometry(sys.argv[1])
    print(json.dumps(dict(geometry=design, analysis=summarize(*saved(), design)), separators=(",", ":"),
                     sort_keys=True))
