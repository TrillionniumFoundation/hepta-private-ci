"""Publish aggregates only. All prices are integer hundredths of a full match."""
from collections import Counter, defaultdict
from random import Random
from statistics import mean

from .policy import ARMS, POLICIES


def tally(rows):
    n = len(rows)
    stats = {k: sum(r[k] for r in rows) for k in rows[0]}
    arrivals = [r for r in rows if r["waits"] and not r["missed"]]
    waiting = stats["waits"]
    return dict(stats, n=n, queries=sum(r["orders"] > 0 for r in rows),
                unqueried=sum(r["orders"] == 0 for r in rows),
                no_candidate=sum(r["orders"] > 0 and not r["eligible"] for r in rows),
                immediate=stats["eligible"]-waiting, arrived=len(arrivals),
                arrived_target=sum(r["positive"] for r in arrivals),
                arrived_full=sum(r["full"] for r in arrivals),
                arrived_wrong=sum(r["wrong"] for r in arrivals),
                arrival_rate=len(arrivals)/waiting if waiting else None,
                empty=n-stats["full"]-stats["wrong"],
                perfect_cents=stats["cents"]+100*(stats["reachable"]-stats["full"]+stats["wrong"]),
                score=stats["cents"]/(100*n))


def upper(cases, groups, scores):
    menu = ("N",)+ARMS

    def best(resolve):
        cells = defaultdict(Counter)
        for key, account in cases:
            block = cells[resolve(key, account)]
            for tag in menu:
                block[tag] += scores[tag][key]["cents"]
        return sum(max(v.values()) for v in cells.values())

    return dict(fixed=best(lambda k, a: 0), cell=best(lambda k, a: groups[k]),
                cell_and_fold=best(lambda k, a: (a, groups[k])), individual=best(lambda k, a: k))


def describe(cases, groups, scores, selected):
    data, clean, averages = {}, {}, {}
    for tag in POLICIES:
        per = defaultdict(list)
        for key, owner in cases:
            per[owner].append(scores[tag][key]["cents"])
        values = [mean(v)/100 for v in per.values()]
        averages[tag] = values
        records = list(scores[tag].values())
        data[tag] = dict(tally(records), account=mean(values))
        clean[tag] = tally([v for v in records if v["valid"]])
    rng = Random(71525)
    paired = {}
    for tag in POLICIES:
        if tag == "J":
            continue
        diff = [x-y for x, y in zip(averages["J"], averages[tag], strict=True)]
        boot = sorted(sum(rng.choices(diff, k=len(diff)))/len(diff) for _ in range(4000))
        differences = [scores["J"][key]["cents"]-scores[tag][key]["cents"] for key, _ in cases]
        paired[tag] = dict(better=sum(d > 0 for d in differences), worse=sum(d < 0 for d in differences),
                           per_task=mean(differences)/100, account=mean(diff), low=boot[100], high=boot[3899])
    return dict(all=data, no_conflict=clean, J_versus=paired, chosen=selected,
                posthoc_cents=upper(cases, groups, scores))
