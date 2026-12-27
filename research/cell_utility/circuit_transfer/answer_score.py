"""Separate observed responses, count-only bounds and sharpened slot-level evidence."""
from itertools import chain
import json
from pathlib import Path
import sys

from answer_data import read,RUNS
from answer_ranges import aggregate,limits,need,shared


def least(residual,weights):
    if residual<=0:
        return 0
    for n,value in enumerate(sorted(weights,reverse=True),1):
        residual -= value
        if residual<=0:
            return n
    raise ValueError("partial instruction counts are infeasible")


def sharp(batch,old,new):
    # A wrong but visible response can meet anywhere from 0 to n-1 of n constraints.
    # Require visibility on as few newly corrected positions as allowed by partial credit.
    row = batch.counts[old]
    needed = row["inst_ok"]-sum(k*sum(r[old][0]) for k,r in zip(batch.questions,batch.records))
    need(needed>=0)
    free = irreducible = total = 0
    extra = []
    for k,record in zip(batch.questions,batch.records):
        grade,first = record[old]
        for j,hit in enumerate(grade):
            if hit:
                continue
            target = any(record[m][0][j] for m in new)
            flag = first if j==0 else None
            total += int(target)
            if flag is False:
                continue
            if target and flag is None:
                extra.append(k-1)
            else:
                free += k-1
                irreducible += int(target)
    minimum = irreducible+least(needed-free,extra)
    return [minimum,irreducible+len(extra),total,needed,free]


def sumrows(rows):
    return list(map(sum,zip(*rows)))


def summarize(records,i):
    first = [r for r in records if r[0][1] is not None]
    unknown = [r for r in records if r[0][1] is None]
    result = {}
    for a in (False,True):
        for b in (False,True):
            group = [r for r in first if r[0][1]==a and r[i][1]==b]
            first_delta = sum(r[i][0][0]-r[0][0][0] for r in group)
            both_delta = sum(sum(r[i][0])-sum(r[0][0]) for r in group)
            wins = sum(r[i][0][0]>r[0][0][0] for r in group)
            losses = sum(r[i][0][0]<r[0][0][0] for r in group)
            need(first_delta==wins-losses)
            result[f"{int(a)}{int(b)}"] = [len(group),wins,losses,first_delta,both_delta]
    rest = sum(sum(r[i][0])-sum(r[0][0]) for r in unknown)
    return dict(first=result,unseen_text_delta=rest)


def run(data):
    records = list(chain.from_iterable(b.records for b in data))
    sparse = [tuple((sum(v),a) for v,a in record) for record in records]
    shared_floor = aggregate(shared(s) for s in sparse)
    union = sumrows(sharp(b,0,(1,2,3)) for b in data)
    details = {}
    for i,label in enumerate(RUNS[1:],1):
        interval = aggregate(limits(s[0],s[i]) for s in sparse)
        evidence = summarize(records,i)
        gained = sumrows(sharp(b,0,(i,)) for b in data)
        lost = sumrows(sharp(b,i,(0,)) for b in data)
        signed = [gained[0]-lost[1],gained[1]-lost[0]]
        changes = [gained[0]+lost[0],gained[1]+lost[1]]
        positions = [sum(r[i][0][j]-r[0][0][j] for r in records) for j in (0,1)]
        need(gained[2]-lost[2]==sum(positions)==sum(b.counts[i]["ok"]-b.counts[0]["ok"] for b in data))
        need(sum(row[-1] for row in evidence["first"].values())+evidence["unseen_text_delta"]==sum(positions))
        for k,v in (("answered_gain",gained),("answered_loss",lost),("answered_net",signed),
                    ("changed",changes),("first",[positions[0]]*2)):
            need(interval[k][0]<=v[0]<=v[1]<=interval[k][1])
        details[label] = dict(coarse=interval,by_position=positions,gain=gained,loss=lost,visible_net=signed,
                              changed=changes,**evidence)
    check = [sum(b.counts[i]["ok"] for b in data) for i in range(4)]
    available = [sum(r[i][1] is True for r in records) for i in range(4)]
    return dict(questions=len(records),observed=sum(r[0][1] is not None for r in records),
                ordering=RUNS,first_visible=available,hits=check,patches=details,
                joint_coarse=shared_floor,joint_gain=union,causal=False,new_generation=False)


if __name__=="__main__":
    print(json.dumps(run(read(*map(Path,sys.argv[1:3]))),sort_keys=True,separators=(",",":")))
