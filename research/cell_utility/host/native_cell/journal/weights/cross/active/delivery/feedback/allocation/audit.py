"""Re-project all trials and count each candidate's wrong steps and bit lengths directly."""
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import sys

from host.native_cell.utility.windows import project
from prefix import read, split, task_root
from stream_owner import require


FIXED = dict(N=0, A=31, P=11, D=9)
NAMES = ("B", "I", "O", *FIXED, "R", "plain")
PAIRS = tuple(combinations(NAMES, 2))


def cost(mask, windows):
    wrong, width, prepared = 0, 0, 0
    for window in windows:
        for i, symbol in enumerate((*window, 0)):
            state = 0 if not i else window[i-1]+2*int(i != 1)
            if mask is None:
                width += 2
                continue
            act = int(bool(mask & (1 << state)))
            wrong += act != int(symbol != 0)
            prepared += act
            width += (2, 1, 2)[symbol] if act else (1, 2, 2)[symbol]
    result = Counter(bits=width, octets=(width+7)//8, padding=-width % 8)
    if mask is not None:
        result.update(error=wrong, prepares=prepared)
    return result


def targets(stats):
    idx = range(32)
    wrong = min(idx, key=lambda i: (stats[i][0], i))
    width = min(idx, key=lambda i: (stats[i][1], stats[i][0], i))
    def by_packet(i):
        return tuple(stats[i][::-1])+(i,)
    return dict(B=wrong, I=width, O=min(idx, key=by_packet), **FIXED,
                R=min(FIXED.values(), key=by_packet), plain=None)


def verify(root, report):
    labels = defaultdict(Counter)
    measurements, pairs = defaultdict(Counter), defaultdict(Counter)
    for domain, item in report["domains"].items():
        for teaching in (True, False):
            total = [Counter() for _ in range(32)]
            for teacher in ("gpt", "claude", "o4"):
                tasks, entries = read(root, domain, teacher)
                early, late = split(tasks)
                wanted = set(early if teaching else late)
                grouped = defaultdict(list)
                for e in entries:
                    k = task_root(domain, e["task_id"])
                    if k in wanted:
                        grouped[k].append(e)
                for queue in grouped.values():
                    require(len(queue) == 4, "different trial count")
                    for rank, e in enumerate(sorted(queue, key=lambda e: e["trial"]), 1):
                        if (rank == 1) != teaching or teaching and e["reward_info"]["reward"] != 1:
                            continue
                        trial = tuple(project(e["messages"], Counter()))
                        if not trial:
                            continue
                        for mask in range(32):
                            total[mask].update(cost(mask, trial))
                        if teaching:
                            continue
                        order = "trial"+str(rank)
                        stem = (domain, teacher, order)
                        rows = {k: cost(item["masks"][k], trial) for k in NAMES}
                        for block in (s for n in range(4) for s in combinations(stem, n)):
                            tag = "_".join(block) or "all"
                            labels[tag].update(trials=1, windows=len(trial), parallel=sum(x.count(2) for x in trial),
                                               steps=sum(len(x)+1 for x in trial))
                            for k, info in rows.items():
                                measurements[tag, k].update(info)
                            for a, b in PAIRS:
                                gap = rows[a]["octets"]-rows[b]["octets"]
                                pairs[tag, a, b][0 if gap > 0 else 1 if gap < 0 else 2] += 1
            stats = [[x["error"], x["bits"], x["octets"]] for x in total]
            require(item["training" if teaching else "hindsight"] == stats, "changed candidate costs")
            if teaching:
                require(targets(stats) == item["masks"], "unreproduced deployment choice")
    require(labels.keys() == report["groups"].keys(), "missing partitions")
    for key, indicator in report["groups"].items():
        require(indicator["summary"] == labels[key], "outcome count")
        for name in NAMES:
            require(indicator["lanes"][name] == measurements[key, name], "budget mismatch")
        for (a, b), row in zip(PAIRS, indicator["comparisons"], strict=True):
            require(row == [pairs[key, a, b][i] for i in range(3)], "changed trial pair")
    return dict(groups=len(labels), alternatives=32, comparisons=len(PAIRS))


def summary(report):
    require(report["pairs"] == [list(k) for k in PAIRS], "pair order")
    native, extra, methods, stages, timing, hindsight = Counter(), defaultdict(Counter), {}, Counter(), Counter(), {}
    for domain, d in report["domains"].items():
        stages.update(d["stages"])
        timing.update(d["timing"])
        fitting, test = d["fit"], d["test"]
        n = sum(s.get("complete", 0) for s in test.values())
        size = sum(s.get("windows", 0) for s in fitting.values())
        total = report["groups"][domain]
        steps = total["summary"]["steps"]
        require(steps == sum(s["decisions"] for s in test.values()), "evaluation coverage")
        require(d["sender"]["Learn_processes"] == size and d["sender"]["Score_processes"]
                == d["receiver"]["work"]["Score_processes"] == 1, "training and readout")
        require(n == total["summary"]["trials"] and d["receiver"]["deliveries"] == n*len(NAMES),
                "receipt coverage")
        for name, entry in d["ipc"].items():
            extra[name.split("/")[0]].update(entry)
            extra[name.split("/")[0]]["B"] += entry["received"]+entry["sent"]
        for k in NAMES:
            delivery = d["ipc"]["deliver/"+k]
            require(delivery["n"] == n and delivery["sent"] == total["lanes"][k]["octets"]+n*10
                    and delivery["received"] == 8*n, "delivery overhead")
            require(all(delivery[f] == d["ipc"]["repeat/"+k][f] for f in ("n", "sent", "received")),
                    "repeat discrepancy")
            audit = d["ipc"]["audit/"+k]
            require(audit["n"] == n and audit["sent"] == n*8 and audit["received"] == n*5+steps, "audit")
            require(d["ipc"]["revoked/"+k]["n"] == d["ipc"]["denied/"+k]["n"] == 1, "revoked")
        for w in (d["sender"], d["receiver"]["work"]):
            native.update(w)
        hindsight[domain] = {k: [v, *d["hindsight"][v]] for k, v in targets(d["hindsight"]).items()
                             if k in ("B", "I", "O", "R")}
        require(d["masks"] == targets(d["training"]), "training minimizer")
        for k in NAMES[:-1]:
            issue = total["lanes"][k]
            require(d["hindsight"][d["masks"][k]] == [issue[s] for s in ("error", "bits", "octets")],
                    "service estimate vs live delivery")
    native_B = sum(v for k, v in native.items() if k.endswith(("_in", "_out")))
    require(extra["parallel"]["B"] == 40 and extra["bills"]["B"] == 2*(64+10+len(NAMES)-1), "statistic fees")
    full = report["groups"]["all"]
    for k in NAMES:
        lane = full["lanes"][k]
        overhead = full["summary"]["trials"]*18
        primary = lane["octets"]+overhead
        permitted = extra["parallel"]["B"]*int(k in ("I", "R", "O"))+extra["bills"]["B"]*int(k in ("O", "R"))
        fitting = native_B+extra["bind"]["B"] if k in ("B", "I", "O", "R") else 0
        methods[k] = dict(usage_B=primary, extra_B=permitted, fit_B=fitting,
                          conditional_B=primary+permitted+fitting)
    for k, v in methods.items():
        diff = v["usage_B"]-methods["O"]["usage_B"]
        startup = methods["O"]["fit_B"]+methods["O"]["extra_B"]-v["extra_B"]-v["fit_B"]
        v.update(saving_B=diff, required=(startup//diff+1) if diff > 0 else None)
    return dict(hindsight=hindsight, stages=stages, timing=timing, native=native, ipc=extra,
                native_B=native_B, ipc_B=sum(o["B"] for o in extra.values()), methods=methods)


def saved():
    return json.loads(Path(__file__).with_name("results.json").read_text())


if __name__ == "__main__":
    report = saved()
    print(json.dumps(dict(check=verify(sys.argv[1], report), **summary(report)),
                     sort_keys=True, separators=(",", ":")))
