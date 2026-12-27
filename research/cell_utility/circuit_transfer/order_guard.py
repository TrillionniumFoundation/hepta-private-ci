"""Forward-only gating from completed simulated teacher outcomes. No access to input text."""
from collections import Counter,defaultdict
from itertools import product
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
PIN = "045329291a2e2958edc9312a05e37c2cf2d43b941d14df0c4af9e0066a89ddbe"
OPTIONS = tuple(product(("self","domain"),("depth","length"),(0,1)))
MODELS = ("local","shared")
TEACHERS = ("claude","gpt","mini","o4")
MAIN = "domain/length/1"


def check(ok):
    if not ok:
        raise ValueError("historical gate mismatch")


def key(d,size,scheme):
    return d,size if scheme=="length" else 0


def update(table,rows,scheme):
    for d,(_,size,gate,hit) in enumerate(rows):
        if gate:
            check(size>0)
            bucket = key(d,size,scheme)
            table[bucket,0] += size*hit
            table[bucket,1] += 1-hit


def joined(banks,providers):
    out = Counter()
    for j in providers:
        out.update(banks[j])
    check(all(0<=x<2**32 for x in out.values()))
    return +out


def test(extra,batch):
    check(0<=extra<=1)
    return [int(good>2*(bad+extra)) for good,bad in batch]


def decide(panels,table,scheme,extra,kernel):
    # Check only active prefixes. Depth d never observes step d before committing.
    picks = [None]*len(panels)
    for d in range(5):
        ids,block = [],[]
        for j,rows in enumerate(panels):
            if picks[j] is not None or d>=len(rows):
                continue
            _,size,eligible,_ = rows[d]
            if not eligible:
                continue
            k = key(d,size,scheme)
            ids.append(j)
            block.append((table[k,0],table[k,1]))
        if not block:
            continue
        flags = kernel(extra,block)
        for i,x in zip(ids,flags,strict=True):
            check(x in (0,1))
            if x:
                picks[i] = d
    return picks


def stats(length,rows,pick):
    out = [1,length,0,0,0,0,0,0,0,0,0,0,0]
    if pick is not None:
        _,size,gate,ok = rows[pick]
        check(gate and size>0)
        out[2:8] = [1,ok,1-ok,ok*size,ok*size-2*(1-ok),int(pick==length)]
        out[8+pick] = 1
    return out


def add(out,row):
    for i,x in enumerate(row):
        out[i] += x


def empty():
    return {k:[0]*13 for k in ("all","first","repeat","known","unseen")}


def replay(events,option,arm,kernel):
    owners,scheme,extra = option
    daily = defaultdict(list)
    for tick,name,items in events:
        daily[tick].append((TEACHERS.index(name),items))
    counts = [Counter() for _ in TEACHERS]
    whole = empty()
    drops = [[0]*13 for _ in TEACHERS]
    checks = 0
    for tick in sorted(daily):
        pool = joined(counts,range(4))
        check(pool==joined(counts,reversed(range(4))))
        for h,items in daily[tick]:
            seqs = [row[arm] for row in items]
            own = joined(counts,[h])
            original = own if owners=="self" else pool
            picks = decide(seqs,original,scheme,extra,kernel)
            for row,path,pick in zip(items,seqs,picks,strict=True):
                values = stats(row[1],path,pick)
                for g in ("all","first" if row[0] else "repeat","unseen" if row[0]==2 else "known"):
                    add(whole[g],values)
            for absent in range(4):
                if owners=="self" or h==absent:
                    other = picks
                else:
                    check(counts[absent]<=pool)
                    reduced = pool-counts[absent]
                    check(reduced==joined(counts,[j for j in range(4) if j!=absent]))
                    checks += 1
                    other = decide(seqs,reduced,scheme,extra,kernel)
                for row,path,pick in zip(items,seqs,other,strict=True):
                    add(drops[absent],stats(row[1],path,pick))
        # Outcomes from this round are only installed after every receiver has chosen.
        for h,items in daily[tick]:
            for row in items:
                update(counts[h],row[arm],scheme)
    return whole,drops,checks


def source():
    raw = (HERE/"order_value_events.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN)
    return json.loads(raw)


def report(kernel=test):
    events = source()
    by_arm = {}
    for arm,name in enumerate(MODELS,2):
        entries = {}
        for option in OPTIONS:
            tag = "/".join(map(str,option))
            total,per_area,checks = empty(),{},0
            lost = [[0]*13 for _ in TEACHERS]
            for domain,data in events.items():
                group,drops,visits = replay(data,option,arm,kernel)
                checks += visits
                per_area[domain] = group["all"]
                for g,v in group.items():
                    add(total[g],v)
                for a,b in zip(lost,drops,strict=True):
                    add(a,b)
            for v in [*total.values(),*per_area.values(),*lost]:
                check(v[2]==v[4]+v[3]==sum(v[8:]) and v[6]==v[5]-2*v[4])
            entries[tag] = dict(summary=total,domains=per_area,without=lost,checks=checks)
        by_arm[name] = entries
    primary = by_arm["shared"][MAIN]
    ok = (primary["summary"]["all"][6]>max(0,by_arm["local"][MAIN]["summary"]["all"][6])
          and primary["summary"]["unseen"][6]>=0 and all(v[6]>=0 for v in primary["domains"].values()))
    return dict(results=by_arm,passed=ok,live=False)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,separators=(",",":")))
