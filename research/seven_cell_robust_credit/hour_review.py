"""Independent grid, calendar and search replay. No importer of the tested policy."""
from collections import Counter
from datetime import datetime,timedelta
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest

ORDER = ["X","A16","A8","A4","D4","S8"]
SITES = ("2z5v-ecg8","4qej-qvrz","avwm-i8ym","u38e-ybnc","upms-nr8w")
FIELDS = {k:[r[0] for r in v["columns"][:2]] for k,v in recorded("hour_sites.json").items()}
FIELDS["65db-xm6k"] = ["date","fremont_bridge"]


def names(block):
    if block==5:
        return [k+"_2025" for k in ["m2yw-err8","t8i6-tipf","65db-xm6k"]]
    return [k+"_"+str(y) for y in range(2016+block*2,2018+block*2) for k in SITES]


def grid(folder,record,siteyear,phase):
    site,y = siteyear.split("_")
    year = int(y)
    starts = [datetime(year,t,1) for t in (1,5,9)]+[datetime(year+1,1,1)]
    start,end = starts["ABC".index(phase):][:2]
    key = siteyear+phase
    raw = (folder/(key+".csv")).read_bytes()
    header,*rows = raw.decode("ascii").replace('"',"").splitlines()
    check(header.split(",")==FIELDS[site])
    meta = dict(sha256=digest(raw),bytes=len(raw),rows=len(rows))
    if key=="upms-nr8w_2022B":
        check(meta["sha256"]=="ff60b9f2c4ee6e2c7ff32064b012501bfbacc6ff2641e39ad2dcdc328e1c2f52")
        stamps = [q.split(",")[0] for q in rows]
        valid = {start+timedelta(minutes=15*i) for i in range(744*4)}
        valid.update(datetime(2022,6,1)+timedelta(hours=i) for i in range(2208))
        check(len(set(stamps))==len(stamps)==5184 and set(map(datetime.fromisoformat,stamps))==valid)
        meta.update(excluded="mixed_intervals",pairs=[0]*8,nonhour=2232)
        check(record[key]==meta)
        return {},[[] for i in range(8)]
    n = (end-start).days*24
    hist = [0]*n
    values = [None]*n
    for s in rows:
        stamp,v = s.split(",")
        t = datetime.strptime(stamp,"%Y-%m-%dT%H:%M:%S.%f")
        j = int((t-start)/timedelta(hours=1))
        check(0<=j<n and start+timedelta(hours=j)==t)
        hist[j] += 1
        if re.fullmatch(r"\d+(?:[.]0+)?",v):
            x = int(Fraction(v))
            if x<=1000000:
                values[j] = x
    data = {}
    parts = [[] for _ in range(8)]
    for j in range(n):
        if hist[j]!=1:
            values[j] = None
        if j<168 or values[j] is None or values[j-168] is None:
            continue
        t = start+timedelta(hours=j)
        s = t.strftime("%Y-%m-%dT%H")
        item = (s,values[j-168],values[j])
        g = int(t.isoweekday()>5)*4+(j%24)//6
        data[t] = (g,item)
        parts[g].append(item)
    meta.update(valid=n-values.count(None),invalid=sum(v is None and k==1 for v,k in zip(values,hist)),
                absent=hist.count(0),duplicates=sum(i for i in hist if i>1),pairs=list(map(len,parts)),
                canonical=digest(wire(parts)))
    check(record[key]==meta)
    return data,parts


def keys(data):
    by_date = {}
    for t,(_,item) in sorted(data.items()):
        s,x,y = item
        data0 = [[],[],[]]
        for j in range(1,29):
            prior = t-timedelta(days=j)
            if prior in data and (t.isoweekday()<=5)==(prior.isoweekday()<=5):
                d = abs(x-data[prior][1][1])
                data0[0].append(d)
                if j%7==0:
                    data0[1].append(d)
                if j<=14:
                    data0[2].append(d)
        rank = {"X":x}
        for method,idx in zip(ORDER[1:],(0,0,0,1,2),strict=True):
            a = int(method[1:])
            h = data0[idx]
            rank[method] = (1024*(4*sum(h)+a*(x+20)))//(len(h)+a)
        by_date.setdefault(t.date(),[]).append((s,rank,abs(y-x)))
    return list(by_date.values())


def assess(days,name,quota):
    read = []
    success = charges = 0
    for group,q in zip(days,quota,strict=True):
        check(0<=q<=len(group))
        ordered = sorted(group,key=lambda t:t[1][name],reverse=True)
        paid = sorted(v[0] for v in ordered[:q])
        read.extend(paid)
        for j,(stamp,key,d) in enumerate(ordered):
            action = j<q
            success += int(action==(d>20))
            charges += 20 if action else d
    check(read==sorted(set(read)))
    return [success,charges,len(read)],digest(wire(read))


def validate(book,batches,start,hours):
    result = book["search"][start]
    path = iter(result["call_order"])
    trace = []
    def next_batch(name,indices):
        key,order = next(path)
        check(name==key and sorted(order)==indices)
        raw = [batches[name][i][1] for i in order]
        trace.append([name,order,raw])
        return sum(raw)
    train = list(range(6))
    val = list(range(6,10))
    tried = {start}
    allow = [start]
    score = [next_batch(start,val)]
    for parent,child in result["moves"]:
        check(parent in allow and child not in tried)
        loss = next_batch(parent,train)
        sign = sum(batches[parent][i][1]*(-1)**i for i in train)
        i = ORDER.index(parent)
        step = 1 if sign>=0 else -1
        while ORDER[i] in tried:
            i = (i+step)%len(ORDER)
        check(ORDER[i]==child)
        tried.add(child)
        if next_batch(child,train)<loss:
            allow.append(child)
            score.append(next_batch(child,val))
    check(next(path,None) is None and tried==set(ORDER) and allow==result["accepted"])
    check(result["best"]==allow[score.index(min(score))] and digest(wire(trace))==result["trace"])
    full = [(name,i) for name,indices,_ in trace for i in indices]
    check(result["positions"]==sum(hours[i] for _,i in full))
    check(result["reads"]==sum(batches[name][i][2] for name,i in full))
    check(result["calls"]==len(full)==60+4*len(allow))
    return result["calls"],result["positions"],result["reads"]


def study(folder):
    record = recorded("hour_ab_source.json")
    count = Counter()
    reports = []
    all_ids = [s for block in range(6) for s in names(block)]
    check(set(record)=={s+p for s in all_ids for p in "AB"})
    check({q.name for q in folder.iterdir()}=={k+".csv" for k in record})
    for n in range(6):
        ref = recorded(f"hour_search{n}.json")
        check(set(ref["sites"])==set(names(n)) and ref["block"]==n)
        orders = {}
        for code in names(n):
            book = ref["sites"][code]
            _,a = grid(folder,record,code,"A")
            table,b = grid(folder,record,code,"B")
            reasons = [part for part,groups,k in (("A",a,3),("B",b,5)) if min(map(len,groups))<k]
            dates = {t.date() for t in table}
            if len(dates)<10:
                reasons.append("dates")
            if reasons:
                check(book=={"missing":reasons})
                orders[code] = {"missing":reasons}
                continue
            def votes(g,k):
                picks = [g[int(Fraction(j,2*k)*len(g))] for j in range(1,2*k,2)]
                return sum(abs(y-x)>20 for s,x,y in picks)
            flags = [int(votes(u,3)>1 and votes(v,5)>3) for u,v in zip(a,b,strict=True)]
            check(flags==book["flags"])
            days = keys(table)
            z = len(days)
            parts = [days[i*z//10:(i+1)*z//10] for i in range(10)]
            hours = [sum(map(len,batch)) for batch in parts]
            outcomes = {k:[assess(batch,k,[len(g)//4 for g in batch]) for batch in parts] for k in ORDER}
            check(digest(wire(outcomes))==book["check"] and hours==book["hours"])
            batches = {k:[v[0] for v in outcomes[k]] for k in ORDER}
            check(batches==book["batches"])
            calls = {}
            for start in ORDER[:2]:
                use = validate(book,batches,start,hours)
                count.update(dict(zip(("calls","positions","reads"),use,strict=True)))
                calls[start] = book["search"][start]["best"]
            orders[code] = dict(search=calls,flags=sum(flags))
            count["ready"] += 1
            count["hours"] += sum(hours)
        reports.append(orders)
    return dict(totals=count,panels=reports,rows=sum(v["rows"] for v in record.values()))


if __name__=="__main__":
    print(json.dumps(study(Path(sys.argv[1])),sort_keys=True,indent=2))
