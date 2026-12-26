"""Exact additive accounting and prefix reserves for two frozen voting systems."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys

from cache_tasks import HERE,require

TRACE = "91d3383cc7e0646d4db2711836e60837e3840f8eb4e79fd75c4e5dae80faebf3"
SCORES = "0c6b9748d22206dae2c51acc51a5eb673e5dfa70dabd2c863751919e3ba369d5"
PRICES = dict(washington=20,seoul=100)


def fixture(name,digest):
    data = (HERE/name).read_bytes()
    require(sha256(data).hexdigest()==digest,"prior evidence")
    return json.loads(data)


def event_rows(folder,city,receipts):
    p = PRICES[city]
    trace = (folder/city/"continuous").read_bytes()
    require(sha256(trace).hexdigest()==receipts[city]["trace"],"observed actions")
    counts = Counter()
    for j,line in enumerate(trace.splitlines()):
        stamp,x,q = json.loads(line)
        t = datetime.fromisoformat(stamp)
        idx = (t.weekday()>=5,t.hour)
        one = counts[idx]==1
        counts[idx] += 1
        d,raw,w,f,b = [q[i] is not None for i in [13,14,16,17,20]]
        require(d or not raw,"nested read sets")
        if not d:
            continue
        group = 8*raw+4*w+2*f+b
        error = abs(x-q[1])
        deposit = 1 if raw else -1
        hit = deposit*(1 if error<=p else -1)
        yield group,one,deposit,hit,deposit*(p-error),j


def sums(rows,n):
    gains = [[0,0,0] for _ in range(n)]
    events = []
    for k,credit,hits,saving,_ in rows:
        gains[k][0] += credit
        gains[k][1] += hits
        gains[k][2] += saving
        events.append((1<<k,credit))
    # All masks after adding entry j consist of the previous half followed by
    # that same half with the gain at j added once to each previous total.
    totals = [(0,0,0)]
    for dc,dh,dg in gains:
        totals += [(c+dc,h+dh,g+dg) for c,h,g in totals]
    return gains,events,totals


def reserve(mask,events):
    balance = need = 0
    for flag,credit in events:
        if flag&mask:
            balance += credit
            need = max(need,-balance)
    return need


def solve(banks,books,split):
    separate = sorted({k for rows in banks.values() for k,one,*_ in rows if one and split})
    dims = 16+len(separate)
    stats = {}
    history = {}
    scores = {}
    passed = None
    for city,rows in banks.items():
        remap = [(16+separate.index(k) if one and split else k,*rest) for k,one,*rest in rows]
        values,history[city],scores[city] = sums(remap,dims)
        table = scores[city]
        raw = books[city]["metrics"]["raw"]
        d = books[city]["metrics"]["D"]
        minimum = raw["loss"]-min(raw["loss"],d["loss"])+1
        require(raw["hits"]>=d["hits"] and raw["reads"]<=d["reads"],"reference")
        feasible = {i for i,(c,h,g) in enumerate(table) if c>=0 and h>=0 and g>=minimum}
        passed = feasible if passed is None else passed&feasible
        def best(need_hits):
            gain = max(g for c,h,g in table if c>=0 and (h>=0 or not need_hits))
            top = min((i for i,(c,h,g) in enumerate(table)
                       if g==gain and c>=0 and (h>=0 or not need_hits)),key=lambda i:(i.bit_count(),i))
            return dict(mask=top,delta=table[top],start=reserve(top,history[city]))
        stats[city] = dict(groups=values,minimum=minimum,terminal=len(feasible),read_cap=best(False),
                           read_and_hits=best(True))
    needed = {}
    for mask in sorted(passed):
        needed[mask] = [reserve(mask,history[city]) for city in PRICES]
    pick = None
    if needed:
        mask = min(needed,key=lambda i:(max(needed[i]),i.bit_count(),i))
        pick = dict(mask=mask,bits=[i for i in range(dims) if mask>>i&1],start=needed[mask],
                    change={c:scores[c][mask] for c in PRICES})
    shared = dict(terminal=len(needed),prefix=sum(max(q)==0 for q in needed.values()),selected=pick,
                  starts=dict(sorted(Counter(max(q) for q in needed.values()).items())))
    return dict(separate=separate,masks=2**dims,conditions=stats,shared=shared)


def audit(folder):
    logs = fixture("direct_receipts.json",TRACE)
    books = fixture("direct_audit.json",SCORES)
    banks = {c:list(event_rows(folder,c,logs)) for c in PRICES}
    return dict(base=solve(banks,books,False),cold=solve(banks,books,True))


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
