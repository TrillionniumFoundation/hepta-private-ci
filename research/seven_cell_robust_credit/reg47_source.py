"""Disjoint NYC 2025 windows. Historical thresholds are computed before applying the old calendar."""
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

from lineage_source import GEN,WEEK,check,digest,wire
from nyc_clock import START,ROOT,POOL
import nyc_source as old

CLOCK=Path(__file__).with_name("nyc_clock.json").read_bytes()
check(sha256(CLOCK).hexdigest()=="ca173bdd2d67b22c8881832c8e047e768e2c5a25fb9006df9ff863661f445885")
SITES=dict(json.loads(CLOCK)["chosen"])
check(len(SITES)==6 and list(SITES.items())==[tuple(x) for x in POOL[:6]] and SITES.keys().isdisjoint(old.SITES))


def dates(g,part):
    check(g in GEN and part in ("AB","C"))
    first=START+11*(g-1)*WEEK
    return (first,first+8*WEEK) if part=="AB" else (first+8*WEEK,first+11*WEEK)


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


def records(ab,mask,s,g,c=None):
    start=dates(g,"AB")[0]
    prev=list(old.SITES)[list(SITES).index(s)]
    offset=start-old.dates(g,"AB")[0]
    data={}
    available=set()
    for part,folder in (("AB",ab),("C",c)):
        if folder is None:
            continue
        data.update(read(folder/name(s,g,part),s,g,part)[0])
        times=old.read(mask/part/old.name(prev,g,part),prev,g,part)[0]
        available.update(t+offset for t in times)
    diff=sorted(abs(v-data[t-WEEK]) for t,v in data.items() if t<start+3*WEEK and t-WEEK in data)
    check(0<len(diff)<=336)
    threshold=diff[(3*len(diff)-1)//4]
    return start,data,available,(len(diff),threshold)


def events(record,masked,fixed,test=False):
    start,data,available,(n,threshold)=record
    values={t:v for t,v in data.items() if not masked or t in available}
    q=20 if fixed else threshold
    out=defaultdict(list)
    keys=defaultdict(list)
    for i in range(21,77 if test else 56):
        rows=[]
        part="A" if i<35 else "B" if i<56 else "C"
        for h in range(24):
            t=start+timedelta(days=i,hours=h)
            seq=[values.get(t-k*WEEK) for k in (3,2,1,0)]
            if None not in seq:
                x,z,y=[int(abs(a-b)>q) for a,b in zip(seq,seq[1:])]
                rows.append((h,int(i%7>=5),x,z,y))
                keys[part].append(i*24+h)
        out[part].append(rows)
    return dict(out),dict(keys)


if __name__=="__main__":
    check(len(sys.argv) in (3,4))
    method=manifest
    if len(sys.argv)==4:
        check(sys.argv[3]=="fetch")
        method=fetch
    sys.stdout.buffer.write(wire(method(Path(sys.argv[1]),sys.argv[2])))
