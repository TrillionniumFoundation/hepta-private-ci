"""Reproducible time slices of one NYC bike flow per sensor. B and C never share requests."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from lineage_source import GEN,WEEK,check,dates,digest,wire

ROOT="https://data.cityofnewyork.us/resource/ct66-47at.json"
SITES={"100009425":"101009425","100009427":"101009427","100010017":"101010017",
       "100010018":"101010018","100010019":"101010019","100010022":"101010022"}


def url(site,a,b):
    expr=(f"sensor_id='{site}' AND flowid='{SITES[site]}' AND travelmode='bike' "
          f"AND granularity='PT15M' AND status='raw' AND timestamp >= '{a.isoformat()}' "
          f"AND timestamp < '{b.isoformat()}'")
    return ROOT+"?"+urlencode({"$select":"timestamp,counts","$where":expr,
                               "$order":"timestamp","$limit":"8000"})


def name(s,g,part):
    check(s in SITES)
    dates(g,part)
    return f"{s}-{g}-{part}.json"


def parse(raw,a,b):
    rows=json.loads(raw)
    check(isinstance(rows,list) and len(rows)<8000)
    out=[]
    for row in rows:
        check("timestamp" in row and set(row)<={"timestamp","counts"})
        t=datetime.fromisoformat(row["timestamp"])
        check(a<=t<b)
        v=str(row.get("counts",""))
        x=int(v.split(".")[0]) if re.fullmatch("[0-9]{1,12}(?:[.]0+)?",v) else -1
        out.append((t,x))
    return out


def hours(rows):
    groups=defaultdict(list)
    for t,x in rows:
        groups[t.replace(minute=0,second=0,microsecond=0)].append((t,x))
    data={}
    for h,r in groups.items():
        if len(r)!=4:
            continue
        r.sort()
        if [t for t,x in r]!=[h+timedelta(minutes=j) for j in (0,15,30,45)]:
            continue
        total=sum(x for t,x in r)
        if min(x for t,x in r)>=0 and total<=1000000:
            data[h]=total
    return data


def read(p,s,g,part):
    check(p.name==name(s,g,part) and not p.is_symlink() and p.is_file())
    pages=json.loads(p.read_bytes())
    first,stop=dates(g,part)
    start=first
    rows=[]
    trace=[]
    for page in pages:
        end=datetime.fromisoformat(page["end"])
        check(start<end<=stop and url(s,start,end)==page["query"])
        raw=page["body"].encode()
        check(sha256(raw).hexdigest()==page["sha256"])
        rows.extend(parse(raw,start,end))
        trace.append({k:v for k,v in page.items() if k!="body"})
        start=end
    check(start==stop)
    keep=hours(rows)
    return keep,dict(records=len(rows),hours=len(keep),source=digest(trace),
                     normalized=digest([(x.isoformat(),v) for x,v in sorted(rows)]),
                     pages=len(pages))


def collect(s,a,b):
    u=url(s,a,b)
    req=Request(u,headers={"User-Agent":"HeptaResearch/1.0"})
    try:
        with urlopen(req,timeout=70) as stream:
            raw=stream.read(1048577)
    except (TimeoutError,OSError):
        check((b-a).days>=14)
        mid=a+timedelta(days=(b-a).days//2)
        return collect(s,a,mid)+collect(s,mid,b)
    check(len(raw)<=1048576)
    parse(raw,a,b)
    return [dict(query=u,sha256=sha256(raw).hexdigest(),end=b.isoformat(),body=raw.decode())]


def manifest(folder,part):
    targets={name(s,g,part) for s in SITES for g in GEN}
    check(not folder.is_symlink() and {p.name for p in folder.iterdir()}==targets)
    return {name(s,g,part):read(folder/name(s,g,part),s,g,part)[1] for s in SITES for g in GEN}


def fetch(folder,part):
    folder.mkdir(mode=0o700,exist_ok=True)
    check(not folder.is_symlink())
    def task(pair):
        s,g=pair
        p=folder/name(s,g,part)
        if not p.exists():
            pages=collect(s,*dates(g,part))
            with p.open("xb") as f:
                f.write(wire(pages))
        return read(p,s,g,part)[1]
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(task,[(s,g) for s in SITES for g in GEN]))
    return manifest(folder,part)


def events(ab,s,g,c=None):
    values=read(ab/name(s,g,"AB"),s,g,"AB")[0]
    if c is not None:
        values.update(read(c/name(s,g,"C"),s,g,"C")[0])
    start=dates(g,"AB")[0]
    out=defaultdict(list)
    for i in range(21,56 if c is None else 77):
        rows=[]
        for h in range(24):
            t=start+timedelta(days=i,hours=h)
            seq=[values.get(t-k*WEEK) for k in (3,2,1,0)]
            if None not in seq:
                x,z,y=[int(abs(a-b)>20) for a,b in zip(seq,seq[1:])]
                rows.append((h,int(i%7>=5),x,z,y))
        out["A" if i<35 else "B" if i<56 else "C"].append(rows)
    return dict(out)


if __name__=="__main__":
    check(len(sys.argv) in (3,4))
    method=manifest
    if len(sys.argv)==4:
        check(sys.argv[3]=="fetch")
        method=fetch
    sys.stdout.buffer.write(wire(method(Path(sys.argv[1]),sys.argv[2])))
