"""Independently derive the hourly questions, charges, day prefixes and declared gates."""
from collections import Counter
import csv
from datetime import datetime,timedelta
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from joint_read_build import project
from share_core import HERE, W, digest, encode, require

H = W//2
UNIT = W*W
ARMS = ("latest","persist","frozen","live","trend","guard_trend","guard_live","zero_trend")
LOCKED = ("guard_trend","guard_live","zero_trend")
CUTOFF = datetime(2013,1,1)
HOUR = timedelta(hours=1)


def even(a,b):
    q,r = divmod(a,b)
    return q + int(2*r>b or (2*r == b and q%2 == 1))


def group(k):
    return 6 if k is None else sum(k>=cut for cut in (25,50,75,100,150))


def truth(source):
    setup = json.loads((HERE/"joint_views.json").read_bytes())
    require(digest(source) == setup["source"], "csv")
    series = {}
    with source.open(encoding="ascii") as fd:
        for r in csv.DictReader(fd):
            stamp = datetime(*(int(r[name]) for name in ("year","month","day","hour")))
            series[stamp] = None if r["pm2.5"]=="NaN" else int(r["pm2.5"])
    require(len(series)==43824, "hour count")
    n,s = Counter(),Counter()
    for t,x in series.items():
        if t+HOUR >= CUTOFF or series[t+HOUR] is None:
            continue
        keys = [group(x)]
        if t-HOUR in series:
            keys.append((group(series[t-HOUR]),group(x)))
        for k in keys:
            n[k] += 1
            s[k] += int(series[t+HOUR]>=75)
    rates = [even((2*s[j]+1)*W,2*n[j]+2) for j in range(7)]
    p = [[even(s[i,j]*W+32*rates[j], n[i,j]+32) for j in range(7)] for i in range(7)]
    table = dict(rates=rates, conditioned=p, pairs=sum(n[j] for j in range(7)))
    require(sha256(encode(table)).hexdigest() == setup["table"], "training")
    return series,rates,p


def estimate(a,b,c,acc):
    v = [(a+2)//4,(b+2)//4,(c+2)//4,(a+b+4)//8,(a+c+4)//8,
         (b+c+4)//8,(a+b+c+6)//12,(min(a,b,c)+2)//4,(max(a,b,c)+2)//4]
    u = 2**52
    def w(loss):
        d = loss-min(acc)
        x = u
        for k in range(8,0,-1):
            z = (2*d*x+u)//(2*u)
            x = u - (2*z+k)//(2*k)
        for _ in range(7):
            x = (2*x*x+u)//(2*u)
        return (x+16384)//32768
    weights = list(map(w,acc))
    y = sum(t*z for t,z in zip(v,weights,strict=True))
    den = sum(weights)
    return v,4*((y+den//2)//den)


def panel(series,rates,grid):
    for day in range(730):
        date = CUTOFF+timedelta(days=day)
        cohort = "old" if date.day==15 else str(date.year)
        losses = [0]*9
        raw = []
        for i in range(10):
            t = date+(8+i)*HOUR
            x,y = series[t],series[t+HOUR]
            b = rates[group(x)]
            f = 2 if x is None else 1+2*int(x>=75)
            if not i:
                early,first = f*(W//4),b
                tr = b
            else:
                require(x is not None, "cannot issue after empty")
                tr = grid[group(series[t-HOUR])][group(x)]
            v,live = estimate(early,first,b,losses)
            _,frozen = estimate(early,first,b,[0]*9)
            bit = None if y is None else int(y>=75)
            values = [b,(f-1)*H,frozen,live,tr,tr,live,tr]
            raw.append((int((t+HOUR).strftime("%Y%m%d%H")),f,b,values,y,bit))
            if y is None:
                break
            losses = [(15*l+8)//16+(j-bit*W//4)**2 for j,l in zip(v,losses,strict=True)]
        yield cohort,raw


def trial(day,arm,col,records,trace):
    a = Counter()
    fees,loss = (0,0) if arm == "zero_trend" else (1,UNIT//8)
    for stamp,f,b,values,y,bit in day:
        raw = values[col]
        p = project(b,raw,fees,loss) if arm in LOCKED else raw
        first = int(p>=H)
        n = 2-int(first==bit)
        require(next(records)==[stamp,f,b,raw,p,n,bit], "issued view, choice or payment")
        trace.update(struct.pack(">QBI",stamp,f,b)+encode([stamp,raw,p]))
        for pos in range(n):
            side = first^pos
            value = y if side == bit else 0xffffffff
            trace.update(struct.pack(">B4sQI",side,[b"PMR0",b"PMR1"][side],stamp,value))
        a["attempts"] += 1
        a["reads"] += n
        a["hits"] += 2-n
        a["changed"] += int(first != int(b>=H))
        a["altered"] += int(p != b)
        a["projected"] += int(p != raw)
        a["blocked_switch"] += int(first != int(raw>=H))
        a["pending"] += int(y is None)
        a["verified"] += int(y is not None)
        a["extra"] += n-(2-int(int(b>=H) == bit))
        if bit is not None:
            a["squared"] += (p-W*bit)**2
            a["relative"] += (p-W*bit)**2-(b-W*bit)**2
        a["max_read_debt"] = max(a["max_read_debt"],a["extra"])
        a["max_loss_debt"] = max(a["max_loss_debt"],a["relative"])
        if arm in LOCKED:
            init = 0 if arm=="zero_trend" else 1
            fees = init-a["extra"]
            loss = init*(UNIT//8)-a["relative"]
            require(fees>=0 and loss>=0, "prefix exceeded")
    return a


def summarize(values):
    total = Counter()
    for a in values:
        total.update(a)
    for k in ("max_loss_debt","max_read_debt"):
        total[k] = max(x[k] for x in values)
    pairs = {key:[sum((a[key]>0)-(a[key]<0) == sign for a in values) for sign in (-1,0,1)]
             for key in ("extra","relative")}
    return dict(total,days=len(values),brier=total["squared"]/(UNIT*total["verified"]),day_wtl=pairs)


def review(source,paid):
    series,rates,grid = truth(source)
    table = []
    for k,b in enumerate(rates):
        p = [row[k] for row in grid]
        table.append(dict(current=k, reference=b, lower=min(p), upper=max(p),
                          switches=[j for j,x in enumerate(p) if (x>=H)!=(b>=H)]))
    require(all(not t["switches"] for t in table[:6]) and len(table[6]["switches"])==3, "reachable bins")
    days = list(panel(series,rates,grid))
    original = [[f,b,y,p[2]//4,p[3]//4,int(p[2]>=H),int(p[3]>=H),2-int(int(p[3]>=H)==y)]
                for group_id,day in days if group_id=="old" for _,f,b,p,_,y in day]
    old = sha256(encode(original).rstrip(b"\n")).hexdigest()
    require(old=="935ab5d58e9d3c63a292a024e05d3485cc0b9a21c0fe96dd4e7cb3004f9ba4b8","Agentd rows")
    ledger = json.loads((HERE/"joint_dispatch.json").read_bytes())
    result = {}
    for col,method in enumerate(ARMS):
        q = paid/(method+".jsonl")
        require(digest(q)==ledger[method]["file"], "first choice receipts")
        records = map(json.loads,q.read_bytes().splitlines())
        trace = sha256()
        counts = {g:[] for g in ("old","2013","2014")}
        for tag,day in days:
            counts[tag].append(trial(day,method,col,records,trace))
        require(next(records,None) is None, "surplus")
        groups = {tag:summarize(v) for tag,v in counts.items()}
        reads = sum(a["reads"] for a in groups.values())
        require(ledger[method] == dict(file=digest(q),trace=trace.hexdigest(),reads=reads,bytes=16*reads),
                "paid transcript")
        for group in groups.values():
            if method in ("zero_trend","trend","guard_trend"):
                require(group["changed"]==0, "no access to crossing states")
            if method == "zero_trend":
                require(group["altered"]==0, "zero budget induction")
        result[method] = groups
    for name,pair in {"latest":(260,212),"frozen":(277,195),"live":(269,203)}.items():
        g = result[name]["old"]
        require((g["reads"],g["hits"])==pair and g["pending"]==2, "old bill")
    yearly = {year:result["guard_trend"][year]["extra"]<0 and result["guard_trend"][year]["relative"]<0
              for year in ("2013","2014")}
    n = sum(r["attempts"] for r in result["latest"].values())
    require(n==sum(len(day) for _,day in days), "attempt count")
    reads = sum(r["reads"] for r in ledger.values())
    return dict(plan="835241f08e8683b1260f7764bbbe64c41be25ce1",agentd_order_sha256=old,
                bins=table,per_policy_questions=n,projection_calls=n*len(LOCKED),
                reads=reads,bytes=16*reads,yearly=yearly,passed=all(yearly.values()),methods=result)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review(*map(Path,sys.argv[1:]))))
