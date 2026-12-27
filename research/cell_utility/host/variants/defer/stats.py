"""Matched economics. A missed opportunity still charges all recorded reads."""
from collections import Counter, defaultdict
from random import Random
from statistics import mean
from .service import LABELS, PATHS


def totals(rows):
    count = Counter()
    books = Counter()
    for mark, charge in rows:
        count.update(charge)
        books.update(mark["bill"])
        for key in ("orders", "products", "waits", "arrived", "usable"):
            count[key] += mark[key]
        count["with_old_query"] += int(mark["arrived"] and mark["bill"]["count"] > 0)
        count["approved_old_query"] += int(mark["usable"] and mark["bill"]["count"] > 0)
        count["read_cases"] += int(mark["orders"] > 0)
    n = len(rows)
    return dict(count, n=n, gap=books, missed=count["waits"]-count["usable"],
                restricted=count["arrived"]-count["usable"], empty=n-count["ok"]-count["wrong"],
                score=count["cents"]/(100*n), all_score=count["history_cents"]/(100*n),
                arrival_rate=count["arrived"]/count["waits"] if count["waits"] else None,
                usable_rate=count["usable"]/count["waits"] if count["waits"] else None)


def describe(cases, history, scores, changed):
    full, clean, owners = {}, {}, {}
    for tag in PATHS:
        group = defaultdict(list)
        for case, who in cases:
            group[who].append(scores[tag][case][1]["cents"])
        owners[tag] = [mean(values)/100 for values in group.values()]
        rows = list(scores[tag].values())
        full[tag] = dict(totals(rows), account=mean(owners[tag]))
        clean[tag] = totals([v for v in rows if v[1]["good"]])
    rng = Random(79207)
    pairs = {}
    for label in LABELS:
        for action, baseline in ("WL", "AW"):
            a, b = action+"."+label, baseline+"."+label
            delta = [x-y for x, y in zip(owners[a], owners[b], strict=True)]
            bootstrap = sorted(sum(rng.choices(delta, k=len(delta)))/len(delta) for _ in range(4000))
            diff = [scores[a][k][1]["cents"]-scores[b][k][1]["cents"] for k, _ in cases]
            gap = full[a]["gap"]["count"]-full[b]["gap"]["count"]
            fixed = sum(diff)+gap
            pairs[a+"-"+baseline] = dict(account=mean(delta), low=bootstrap[100], high=bootstrap[3899],
                                           up=sum(v > 0 for v in diff), down=sum(v < 0 for v in diff),
                                           delta_cents=sum(diff), before_old_charge=fixed, delta_calls=gap,
                                           boundary=fixed/(100*gap) if gap else None)
    return dict(all=full, no_conflict=clean, comparisons=pairs, prefix=history, changes=changed)
