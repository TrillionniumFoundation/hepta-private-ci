"""Recompute decisions without using the student, the branch selector, or the word codec."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import sys

from prefix import Q
from stream_owner import require


MODELS = ("L", "C", "F", "J", "G", "H", "pool", "half", "always")
ARMS = (*MODELS, "plain")
PAIRS = tuple(combinations(MODELS, 2))
SIMULATORS = ("gpt", "claude", "o4")


def events(windows):
    for w in windows:
        for j, value in enumerate([*w, 0]):
            cell = 0 if not j else w[j-1]+(2 if j >= 2 else 0)
            yield cell, value


def probability(a, b):
    return int(Q*Fraction(b+1, a+b+2)+Fraction(1, 2))


def refit(prior, own, other):
    estimates = {}
    for name, feed in (("L", ()), ("C", own), ("F", other), ("J", (*other, *own))):
        seen = Counter((state, int(y != 0)) for state, y in events((*prior, *feed)))
        estimates[name] = [probability(seen[i, 0], seen[i, 1]) for i in range(5)]
    covered = {s for s, _ in events(own)}
    for name, use_local in (("G", covered), ("H", set(range(5))-covered)):
        estimates[name] = [estimates["C" if s in use_local else "F"][s] for s in range(5)]
    n_calls = sum(sum(1 for _ in w) for w in (*prior, *own, *other))
    estimates["pool"] = [probability(len(prior)+len(own)+len(other), n_calls)]*5
    estimates["half"] = [Q//2]*5
    estimates["always"] = [Q]*5
    return estimates, covered


def matrix(archive, data):
    from ..drift.panel import load

    bins = defaultdict(list)
    trials = defaultdict(list)
    for name, service in data["services"].items():
        snapshot, students, held = load(archive, name)
        require(service["inventory"] == snapshot, "different input")
        prior = [w for _, w in students["equal"]]
        for teacher, adjacent in zip(SIMULATORS, ("claude", "o4", "gpt"), strict=True):
            for i, target in enumerate(held[teacher]):
                m = min(4, len(held[teacher][i-1]), len(held[adjacent][i-1])) if i else 0
                own = held[teacher][i-1][-m:] if m else ()
                other = held[adjacent][i-1][-m:] if m else ()
                q, covered = refit(prior, own, other)
                a = sum(map(len, own))
                b = sum(map(len, other))
                tags = ("all", name, teacher, "warm" if m else "cold")
                if m:
                    tags += (name+"_warm", teacher+"_warm", "same" if a == b else "different")
                bill = Counter()
                for s, y in events(target):
                    values = {k: q[k][s] for k in MODELS}
                    for k, v in values.items():
                        bill[k] += (1, 2, 2)[y] if v <= Q//2 else (2, 1, 2)[y]
                    bill["plain"] += 2
                    cells = ("state"+str(s),)
                    if m:
                        cells += ("warm_state"+str(s), "covered" if s in covered else "gap")
                    for t in tags+cells:
                        bins[t].append((values, y))
                length = {k: (z+7)//8 for k, z in bill.items()}
                for t in tags:
                    trials[t].append((m, a, b, length))
    saved = data["decisions"]
    require(bins.keys() == saved["steps"]["groups"].keys() and trials.keys()
            == saved["trials"]["groups"].keys(), "different strata")
    for tag, items in bins.items():
        summary, arms, pairs = saved["steps"]["groups"][tag]
        n = len(items)
        require([n, sum(y == 2 for _, y in items), sum(y > 0 for _, y in items)]
                == [summary[0], *summary[3:]], "service totals")
        logits = {k: [v[k] for v, _ in items] for k in MODELS}
        labels = {k: [int(p > Q//2) for p in logits[k]] for k in MODELS}
        errors = {k: [pred != bool(y) for pred, (_, y) in zip(labels[k], items)] for k in MODELS}
        for k, row in zip(ARMS, arms, strict=True):
            expected = [None, None, n*2] if k == "plain" else [
                sum(labels[k]), sum(errors[k]), n+sum(pred != y for pred, (_, y) in zip(labels[k], items))]
            require(row == expected, "wrong reconstructed decision")
        for (l, r), actual in zip(PAIRS, pairs, strict=True):
            changed = sum(a != b for a, b in zip(logits[l], logits[r]))
            delta = Counter((a-b, y == 2) for a, b, (_, y) in zip(errors[l], errors[r], items))
            require(actual == [changed, delta[1, False]+delta[1, True], delta[-1, False]+delta[-1, True],
                               delta[1, True], delta[-1, True]], "wrong reconstructed flip")
    for tag, items in trials.items():
        summary, arms, pairs = saved["trials"]["groups"][tag]
        require(summary == [len(items), *(sum(x[j] for x in items) for j in range(3))], "window size")
        for k, actual in zip(ARMS, arms, strict=True):
            require(actual == [sum(x[k] for *_, x in items)], "wrong byte length")
        for (l, r), row in zip(PAIRS, pairs, strict=True):
            shorter = sum(x[l] > x[r] for *_, x in items)
            longer = sum(x[l] < x[r] for *_, x in items)
            require(row == [shorter, longer, len(items)-shorter-longer], "wrong packet charges")
    return dict(step_groups=len(bins), trials_groups=len(trials), pairs=len(PAIRS))


def parse(data, group="all"):
    summary, arms, pairs = data["steps"]["groups"][group]
    return dict(total=summary, arms=dict(zip(ARMS, arms, strict=True)),
                pairs=dict(zip(PAIRS, pairs, strict=True)))


def totals(data):
    d = data["decisions"]
    require(d["arms"] == list(ARMS) and d["pairs"] == [list(row) for row in PAIRS], "column order")
    for summary, arms, pairs in d["steps"]["groups"].values():
        m = dict(zip(ARMS, arms, strict=True))
        for (l, r), (changed, gain, harm, pg, ph) in zip(PAIRS, pairs, strict=True):
            require(gain+harm <= changed <= summary[0], "readout")
            require(m[l][1]-m[r][1] == gain-harm, "decision sum")
            require(m[l][2]-m[r][2] == gain-harm-pg+ph, "parallel escape")
    ipc = defaultdict(Counter)
    native, stages = defaultdict(Counter), defaultdict(Counter)
    services = Counter()
    for domain, panel in data["services"].items():
        for key, row in panel["ipc"].items():
            packet = ipc[key]
            packet.update(row)
            packet["B"] += row["sent"]+row["received"]
        for k in "LCFJ":
            stages[k].update(panel["stages"][k])
            for owner, table in (("send", panel["senders"]), ("read", panel["outcome"]["readers"])):
                native[k].update({owner+"_"+label: val for label, val in table[k].items()})
                native[k]["B"] += sum(v for name, v in table[k].items() if name.endswith(("_in", "_out")))
        count = parse(d, domain)["total"][0]
        require(panel["outcome"]["stats"]["symbols"] == count*len(ARMS), "unverified events")
        services.update(panel["usage"])
    n, windows, _, _ = d["trials"]["groups"]["all"][0]
    updates = d["trials"]["groups"]["warm"][0][0]
    steps = parse(d)["total"][0]
    require(n == services["trials"] == 165 and steps == ipc["decision"]["n"] == 1933, "panel size")
    require(ipc["fallback"]["n"] == ipc["fallback_verify"]["n"] == n, "fallback coverage")
    for k in "LCFJ":
        source, rust = stages[k], native[k]
        inserts = (int(k in "CJ")+int(k in "FJ"))
        require(source["prior_windows"] == 24 and rust["send_Learn_processes"]
                == 24+inserts*windows, "native fit count")
        require(source["revokes"] == inserts*updates, "missing lease return")
        expired = (inserts+int(k != "L"))*updates+2*int(k == "J")
        require(ipc.get("stale/"+k, Counter())["n"] == expired, "stale key coverage")
        require(rust["read_Score_processes"] == rust["send_Score_processes"]
                == ipc["bind/"+k]["n"] == expired+2, "independent binding")
    require(stages["J"]["same_equal_table"] == 2, "no equal-table invalidation")
    for i, k in enumerate(ARMS):
        served = ipc["deliver/"+k]
        payload = d["trials"]["groups"]["all"][1][i][0]
        require(served["sent"] == 10*n+payload and served["received"] == 8*n, "service bytes")
        require(served["B"] == ipc["duplicate/"+k]["B"], "repeat fee")
        require(ipc["verify/"+k]["B"] == 13*n+steps, "verification fee")
        if k in ("C", "F", "J", "G", "H", "pool"):
            hot = d["trials"]["groups"]["warm"][1][i][0]
            require(ipc["retired/"+k]["B"] == 15*updates+hot and ipc["denied/"+k]["B"]
                    == 13*updates, "stale verification fee")
    phases = defaultdict(Counter)
    for method, counter in ipc.items():
        phases[method.split("/")[0]].update(counter)
    return dict(native=native, stages=stages, messages=phases, sdk=services,
                native_B=sum(v["B"] for v in native.values()), ipc_B=sum(v["B"] for v in ipc.values()))


def saved():
    return json.loads(Path(__file__).with_name("results.json").read_text())


if __name__ == "__main__":
    data = saved()
    report = dict(complete=matrix(sys.argv[1], data), **totals(data))
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
