"""Rebuild the calendar independently and execute every selected swap through HIA."""
from collections import Counter,defaultdict
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import recorded
from hour_numeric import Kernel,MAX
from margin_cpu import OPTIONS,PIN
from margin_pairs import blocks
from margin_review import ledger
from quarter_bare import mapped
from scale_audit import check
from settle_split_check import digest


def features(rows,api):
    # Integer dates, exact hour lookups. The visible panel contains only the delayed cache.
    calendar = {}
    sequence = []
    for i,(s,x) in enumerate(rows):
        d,h = date.fromisoformat(s[:10]).toordinal(),int(s[11:])
        check((d,h) not in calendar and (not sequence or (d,h)>sequence[-1]))
        calendar[d,h] = x
        sequence.append((d,h))
    vectors = []
    scores = []
    days = defaultdict(list)
    def average(v):
        return sum(v)//len(v) if v else 0
    def weekday(n):
        return (n-1)%7<5
    for i,(d,h) in enumerate(sequence):
        days[d].append(i)
        x = calendar[d,h]
        recent = {k:calendar[d-k,h] for k in range(1,29) if (d-k,h) in calendar}
        past = sorted(y for k,y in recent.items() if weekday(d-k)==weekday(d))
        lag = abs(x-past[(len(past)-1)//2]) if past else 0
        low = max(0,past[(len(past)-1)//2]-x) if past else 0
        week = average([abs(x-y) for k,y in recent.items() if k%7==0])
        spread = average([abs(y-recent[k+7]) for k,y in recent.items()
                          if k+7 in recent and weekday(d-k)==weekday(d)])
        near = [calendar[d,j] for j in range(h-2,h+3) if j!=h and (d,j) in calendar]
        vectors.append((x,lag,low,week,spread,abs(x-average(near)) if near else 0))
        deviation = sum(abs(x-y) for y in past)
        value = api("cache_risk",x,deviation,len(past),16)
        scores.append(min(MAX,value+lag*512))
    mask = set()
    steps = []
    ties = 0
    for day,group in days.items():
        n = len(group)//4
        if n==0:
            continue
        # Ties go to the first timestamp. Use the reverse of ascending rank.
        order = sorted(group,key=lambda i:(scores[i],-i))
        mask.update(order[-n:])
        i,j = order[-n-1],order[-n]
        change = tuple(max(-127,min(127,a-b)) for a,b in zip(vectors[i],vectors[j],strict=True))
        gap = -((scores[i]-scores[j])//512)
        ties += int(gap==0)
        steps.append((i,j,change,gap))
    return mask,steps,ties


def decision(fn,base,pairs,weights):
    proposal = base.copy()
    for i,j,signal,gap in pairs:
        total = sum(fn["term"](a+127,b+4) for a,b in zip(signal,weights,strict=True))
        chosen = fn["prefer"](total,gap)
        check(chosen==int(sum(a*b for a,b in zip(signal,weights,strict=True))>gap))
        if chosen:
            proposal.remove(j)
            proposal.add(i)
    check(len(proposal)==len(base))
    return proposal


def grade(mask,truth):
    return (sum(int((x>20)==(i in mask)) for i,x in enumerate(truth)),
            sum(20 if i in mask else x for i,x in enumerate(truth)),len(mask))


def replay(root,base,image,full):
    keys,table = ledger(full)
    selected = recorded("margin_review.json")
    ids = sorted(set([r["index"] for r in selected["rules"].values()]+
                     [r["rule"] for r in selected["rolling"]]))
    active = Kernel(base)
    files = []
    checked = Counter()
    receipt = sha256()
    try:
        fn = mapped(image,PIN,"margin",files)
        for city,visible,hidden,control in blocks(root):
            roster = json.loads(visible.read_bytes())
            check(digest(wire(roster))==control["roster"])
            plans = {}
            for tag,rows in sorted(roster["requests"].items()):
                j = checked["sites"]
                mask,steps,ties = features(rows,active)
                c,t,n,h,l,r,seal = keys[j]
                check((c,t,n,r)==(city,tag,len(steps),len(mask)) and seal==digest(wire(steps)))
                actions = {k:decision(fn,mask,steps,OPTIONS[k]) for k in ids}
                receipt.update(wire([tag,sorted(mask),[(k,sorted(actions[k])) for k in ids]]))
                plans[tag] = j,mask,actions,(h,l,r)
                checked.update(sites=1,positions=n,ties=ties,hours=len(rows),reads=len(mask))
            outcome = json.loads(hidden.read_bytes())
            check(digest(wire(outcome))==control["answers"])
            for tag,(j,mask,actions,ref) in plans.items():
                truth = outcome["answer"][tag]
                check(len(truth)==len(roster["requests"][tag]) and grade(mask,truth)==ref)
                for k,trial in actions.items():
                    h,l,r = grade(trial,truth)
                    check([ref[1]-l,h-ref[0],len(trial-mask)]==table[k,j].tolist() and r==ref[2])
                    checked["rows"] += 1
    finally:
        while files:
            os.close(files.pop())
        active.close()
    check(checked["sites"]==len(keys) and checked["rows"]==len(keys)*len(ids))
    return dict(checked=checked,programs=ids,masks=receipt.hexdigest(),base_calls=active.calls,
                margin_calls=checked["positions"]*len(ids)*7)


if __name__=="__main__":
    print(json.dumps(replay(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
