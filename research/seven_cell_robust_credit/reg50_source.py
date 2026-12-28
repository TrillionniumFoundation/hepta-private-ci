"""Disjoint 2025 count windows for the second set of stations, checked against the clock ledger."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from lineage_source import GEN,WEEK,check,digest,wire
from nyc_clock import START,ROOT,POOL
from nyc_source import hours,parse

CLOCK=Path(__file__).with_name("reg50_clock.json").read_bytes()
check(sha256(CLOCK).hexdigest()=="29bbd4d3017c64594b818ea3c636f8b6f9a17f9d3c21d56b6e3c9e2cf26b420e")
CLOCK_INFO=json.loads(CLOCK)
trials=CLOCK_INFO["trials"]
SITES=dict(CLOCK_INFO["chosen"])
check([[t["sensor"],t["flow"]] for t in trials]==POOL[6:6+len(trials)])
check([[t["sensor"],t["flow"]] for t in trials if t["ok"]]==CLOCK_INFO["chosen"])
check(len(SITES)==6 and trials[-1]["ok"])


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


def sample(ab,s,g,c=None):
    start=dates(g,"AB")[0]
    data=read(ab/name(s,g,"AB"),s,g,"AB")[0]
    diff=sorted(abs(v-data[t-WEEK]) for t,v in data.items() if t<start+3*WEEK and t-WEEK in data)
    check(0<len(diff)<=336)
    threshold=diff[(3*len(diff)-1)//4]
    if c is not None:
        data.update(read(c/name(s,g,"C"),s,g,"C")[0])
    out=defaultdict(list)
    for i in range(21,77 if c is not None else 56):
        rows=[]
        for h in range(24):
            t=start+timedelta(days=i,hours=h)
            seq=[data.get(t-k*WEEK) for k in (3,2,1,0)]
            if None not in seq:
                x,z,y=[int(abs(a-b)>threshold) for a,b in zip(seq,seq[1:])]
                rows.append((h,int(i%7>=5),x,z,y))
        out["A" if i<35 else "B" if i<56 else "C"].append(rows)
    return dict(out),[len(diff),threshold]


if __name__=="__main__":
    check(len(sys.argv) in (3,4))
    method=manifest
    if len(sys.argv)==4:
        check(sys.argv[3]=="fetch")
        method=fetch
    sys.stdout.buffer.write(wire(method(Path(sys.argv[1]),sys.argv[2])))
