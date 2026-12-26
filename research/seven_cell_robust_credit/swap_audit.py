"""Source-side reconstruction and a separate split enumeration of all possible votes."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys

from scale_audit import HERE,source,check


def categories(path,city,root):
    (_,_,c),_ = source(path,city)
    tasks = sorted(r for col in c for r in col)
    trace = (root/city/"continuous").read_bytes()
    logs = json.loads((HERE/"direct_receipts.json").read_bytes())
    check(sha256(trace).hexdigest()==logs[city]["trace"])
    p = 20 if city=="washington" else 100
    values = {}
    rows = []
    daily,weekly,lag = defaultdict(list),defaultdict(list),defaultdict(list)
    for (stamp,x,y),entry in zip(tasks,trace.splitlines(),strict=True):
        t = datetime.fromisoformat(stamp)
        d = (t.hour,t.isoweekday()>5)
        w = (t.hour,t.isoweekday())
        before = t-timedelta(hours=168)
        if before in values:
            lag[d].append(abs(values[before]-x))
        def recommend(items):
            return sum(abs(z-x)-p for z in items)>=0
        history = daily[d][-16:]
        near = min(history,key=lambda z:abs(z-x),default=None)
        removed = history.copy()
        if near is not None:
            removed.remove(near)
        actions = [recommend(removed),recommend(history),recommend(weekly[w][-16:]),
                   recommend(history[-4:]),sum(lag[d][-16:])>=p*len(lag[d][-16:])]
        time,visible,out = json.loads(entry)
        check(time==stamp and visible==x and out[1]==y)
        check([out[j] is not None for j in [13,14,16,17,20]]==actions)
        if actions[0]:
            raw = actions[1]
            tag = int("".join(str(int(a)) for a in actions[1:]),2)
            initial = p if raw else abs(x-y)
            final = abs(x-y) if raw else p
            correct = abs(x-y)>p
            rows.append((tag,len(history)==1,2*int(raw)-1,int(correct!=raw)-int(correct==raw),initial-final))
        values[t] = x
        daily[d].append(x)
        weekly[w].append(x)
    return rows


def enumerate_side(group,indices):
    items = []
    for flags in range(1<<len(indices)):
        mask = count = hits = gain = 0
        for j,k in enumerate(indices):
            if flags>>j&1:
                mask |= 1<<k
                t,u,v = group[k]
                count += t
                hits += u
                gain += v
        items.append((mask,count,hits,gain))
    return items


def certify(rows,floor,record,split):
    order = list(range(16))+split
    table = [[0,0,0] for k in order]
    events = []
    for k,cold,*changes in rows:
        code = 16+split.index(k) if cold and split else k
        for j,r in enumerate(changes):
            table[code][j] += r
        events.append((code,changes[0]))
    check(record["groups"]==table and record["minimum"]==floor)
    buys,saves = [enumerate_side(table,[j for j,key in enumerate(order) if key//8==side]) for side in [0,1]]
    winners = set()
    top = {}
    visited = 0
    for a,budget,hits,amount in buys:
        for b,funds,extra,effect in saves:
            visited += 1
            delta = [budget+funds,hits+extra,amount+effect]
            if delta[0]<0:
                continue
            mask = a+b
            if delta[1]>=0 and delta[2]>=floor:
                winners.add(mask)
            rank = (-delta[2],mask.bit_count(),mask)
            for key in ("read_cap","read_and_hits"):
                if key=="read_and_hits" and delta[1]<0:
                    continue
                if key not in top or rank<top[key][0]:
                    top[key] = rank,delta
    def needed(mask):
        low = count = 0
        for key,credit in events:
            if mask>>key&1:
                count += credit
                low = min(low,count)
        return -low
    for key,((_,_,mask),delta) in top.items():
        check(record[key]==dict(mask=mask,delta=delta,start=needed(mask)))
    check(len(winners)==record["terminal"] and visited==2**len(order))
    return winners,needed,visited


def run(dc,seoul,folder):
    data = json.loads((HERE/"swap_budget.json").read_bytes())
    a,b = (categories(p,c,folder) for p,c in [(dc,"washington"),(seoul,"seoul")])
    result = {}
    for label,split in [("base",[]),("cold",sorted({k for row in [a,b] for k,one,*_ in row if one}))]:
        report = data[label]
        check(report["separate"]==split)
        x,fx,n = certify(a,1,report["conditions"]["washington"],split)
        y,fy,m = certify(b,6372,report["conditions"]["seoul"],split)
        check(n==m==report["masks"])
        common = {i:max(fx(i),fy(i)) for i in x&y}
        r = report["shared"]
        check(r["terminal"]==len(common) and r["prefix"]==sum(q==0 for q in common.values()))
        check(r["starts"]=={str(k):v for k,v in Counter(common.values()).items()})
        if not common:
            check(r["selected"] is None)
        else:
            check(r["selected"]["mask"]==min(common,key=lambda i:(common[i],i.bit_count(),i)))
        result[label] = dict(pairs=n+m,common=len(common),checked_events=[len(a),len(b)])
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
