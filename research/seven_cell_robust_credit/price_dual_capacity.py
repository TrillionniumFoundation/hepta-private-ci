"""Dispense with the common coefficient and even with the requirement not to look at C."""
from itertools import product
import json
from random import Random

from price_dual_review import LABELS,scans,score,sections
from price_memory_review import check,total


def advance(frontier,items):
    nxt = {}
    for (w,h),loss in frontier.items():
        for (v,k),cost in items.items():
            key = w+v,h+k
            x = loss+cost
            if key not in nxt or nxt[key]>x:
                nxt[key] = x
    return nxt


def table(lists,baseline):
    start = {(0,0):0}
    for data,b in zip(lists,baseline,strict=True):
        items = {}
        for loss,h in data:
            key = int(loss<b),h
            items[key] = min(loss,items.get(key,loss))
        start = advance(start,items)
    return start


def selftest():
    rnd = Random(8807964)
    for _ in range(100):
        blocks = [[(rnd.randrange(15),rnd.randrange(9)) for _ in range(3)] for _ in range(5)]
        caps = [rnd.randrange(15) for _ in blocks]
        actual = table(blocks,caps)
        expected = {}
        for seq in product(*blocks):
            key = sum(v[0]<b for v,b in zip(seq,caps,strict=True)),sum(h for _,h in seq)
            loss = sum(x for x,_ in seq)
            expected[key] = min(expected.get(key,loss),loss)
        check(actual==expected)
    return 100


def oracle(label):
    data = scans(label)
    options = [set() for _ in data["ref"]]
    for _,policies in sections({label:data}):
        for choices,point in zip(options,policies[label],strict=True):
            choices.add(point)
    least = [min(v,key=lambda x:(x[0],-x[1])) for v in options]
    cost = [r["G"][0] for r in data["ref"]]
    min_hits = max(total(data["ref"],k,1) for k in ("G",data["best"]))
    max_loss = total(data["ref"],data["best"],0)-1
    front = {(0,0):0}
    rejected = []
    for offset in (0,10,20):
        caps = cost[offset:offset+10]
        bounds = table(options[offset:offset+10],caps)
        allowed = {k:v for k,v in bounds.items() if v<sum(caps)}
        rejected.append(len(bounds)-len(allowed))
        front = advance(front,allowed)
    eligible = {(w,h):v for (w,h),v in front.items() if h>=min_hits and v<=max_loss}
    highest = max((w for w,h in eligible),default=None)
    achievable = [i for i,(v,b) in enumerate(zip(least,cost,strict=True)) if v[0]<b]
    result = score(data,least)
    check(result["wins"]==len(achievable))
    return dict(independent_min=result,unwinnable=[i for i in range(30) if i not in achievable],
                options=sum(map(len,options)),period_discarded=rejected,front=len(front),
                constrained_wins=highest,passed=highest is not None and highest>=24,
                required_hits=min_hits,loss_at_most=max_loss,
                min_loss_full_gate=min((v for (w,h),v in eligible.items() if w>=24),default=None))


if __name__=="__main__":
    print(json.dumps(dict(brute=selftest(),**{k:oracle(k) for k in LABELS}),sort_keys=True,indent=2))
