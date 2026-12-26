"""Offline accounting after the assignment and receipt roots are frozen."""
from collections import defaultdict,Counter
from fractions import Fraction as F
import numpy as np
from prefix import DOMAINS,root
from ..direct_repeated.scoring import price
from ..direct_repeated.study import bit,FEE,TEACHERS,check,serialize
from .replay import OFFSETS,ZERO


def records(tasks,choices,leader):
    out = defaultdict(Counter)
    last = {}
    for k,t,i,wait,service in choices:
        if k not in tasks:
            continue
        ep = tasks[k][i][t]
        z = bit(ep)
        row = out[k]
        row["switches"] += i!=last.get(k,leader)
        row["calls"] += 1
        row["solved"] += z
        row["nominal_fourth"] += z if t==3 else 0
        row["last"] += z if row["calls"]==4 else 0
        row["wait_us"] += wait
        row["service_us"] += service
        row["immediate"] += wait==0
        for field in ("agent_cost","user_cost"):
            cost = price(ep.get(field))
            row[field] += F(0) if cost is None else cost
            row[field+"_unavailable"] += cost is None
        last[k] = i
    check(set(out)==set(tasks) and all(r["calls"]==4 for r in out.values()),"coverage")
    for row in out.values():
        row["net"] = row["solved"]-FEE*row["switches"]
    return [out[k] for k in sorted(out)]


def sumrows(rows):
    total = Counter()
    for row in rows:
        total.update({k:v for k,v in row.items() if v is not None})
    for field in ("agent_cost","user_cost"):
        if total[field+"_unavailable"]:
            total[field] = None
    return dict(total)


def totals(rows):
    return {name:sumrows(panel) for name,panel in rows.items()}


def frontier(counts):
    return {score:max(TEACHERS,key=lambda name:counts[name][score]) for score in ("solved","net")}


def intervals(groups,counts,rng):
    # Pair entire four-request paths. Sample within domain, reuse the draw for all arms.
    keys = tuple(sorted(counts))
    winners = frontier(counts)
    size = sum(len(g["leader"]) for g in groups)
    matrix = np.zeros((20000,len(keys),2),dtype=np.int32)
    for group in groups:
        col = len(group["leader"])
        draws = rng.integers(col,size=(20000,col))
        weights = np.stack([(draws==j).sum(axis=1) for j in range(col)],axis=1).astype(np.int32)
        for h,field in enumerate(("solved","net")):
            differences = np.array([[int(10*(a[field]-b[field])) for a,b in
                                     zip(group[k],group[winners[field]],strict=True)]
                                    for k in keys],dtype=np.int32)
            matrix[:,:,h] += weights@differences.T
    matrix.sort(axis=0)
    return {name:{field:[round(int(matrix[n,i,j])/(40*size),8) for n in (499,19500)]
                  for j,field in enumerate(("solved","net"))} for i,name in enumerate(keys)}


def contrast(counts):
    reference = frontier(counts)
    out = {}
    for name,row in counts.items():
        item = {}
        for metric in ("solved","net"):
            base = counts[reference[metric]]
            item[metric] = row[metric]-base[metric]
        item["vs_leader"] = row["solved"]-counts["leader"]["solved"]
        item["net_vs_leader"] = row["net"]-counts["leader"]["net"]
        out[name] = item
    return out


def bounds(records):
    out = {}
    for name in records[ZERO]:
        if name not in records[OFFSETS[0]]:
            continue
        scores = [records[offset][name] for offset in OFFSETS]
        fields = ("solved","net","switches","nominal_fourth","last","wait_us","service_us")
        out[name] = {k:[min(r[k] for r in scores),max(r[k] for r in scores)] for k in fields}
        out[name]["raw_cases"] = [r["solved"] for r in scores]
        out[name]["net_cases"] = [r["net"] for r in scores]
        out[name]["distinct_score_pairs"] = len({(r["solved"],r["net"]) for r in scores})
        out[name]["full"] = root(serialize(scores))
    return out


def compare(work):
    train_totals,held_by_offset,main = {},{},{}
    for d in DOMAINS:
        train,held,leader,cases = work[d]
        train_totals[d] = {k:sumrows(records(train,a,leader))
                           for k,(a,_) in cases[ZERO].items() if not k.startswith("warm/")}
        held_by_offset[d] = {}
        for offset in OFFSETS:
            rows = {k:records(held,a,leader) for k,(a,_) in cases[offset].items()}
            held_by_offset[d][offset] = totals(rows)
            if offset==ZERO:
                main[d] = rows
    rng = np.random.default_rng(91307)
    out = {}
    for label in (*DOMAINS,"pooled"):
        names = DOMAINS if label=="pooled" else (label,)
        combined = {o:{k:sumrows([held_by_offset[d][o][k] for d in names])
                       for k in held_by_offset[names[0]][o]} for o in OFFSETS}
        scores = combined[ZERO]
        out[label] = dict(counts=scores,reference=frontier(scores),gain=contrast(scores),
                          interval=intervals([main[d] for d in names],scores,rng),
                          shifts=bounds(combined))
    return dict(training=train_totals,held=out,ordering=OFFSETS)
