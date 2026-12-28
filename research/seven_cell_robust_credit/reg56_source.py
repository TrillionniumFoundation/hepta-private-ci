"""Same station pool. Four nonoverlapping blocks. Each binary event uses a separate pair of weeks."""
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

SITES=dict(POOL[12:])
check(len(SITES)==7 and len(dict(POOL))==len(POOL))
WEEKS={"A":(0,5),"B":(5,9),"C":(9,11)}


def dates(g,part):
    check(g in GEN and part in WEEKS)
    first=START+11*(g-1)*WEEK
    a,b=WEEKS[part]
    return first+a*WEEK,first+b*WEEK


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


def values(folder,s,g,part):
    data,_=read(folder/name(s,g,part),s,g,part)
    start=dates(g,part)[0]
    return [data.get(start+timedelta(hours=i)) for i in range(168*(WEEKS[part][1]-WEEKS[part][0]))]


def calibration(row):
    check(len(row)==5*168)
    dif=sorted(abs(x-y) for x,y in zip(row[:336],row[168:504],strict=True) if None not in (x,y))
    if not dif:
        return [0,None]
    return [len(dif),dif[(3*len(dif)-1)//4]]


def item(row,start,t):
    a=row[start]
    b=row[start+168]
    return None if None in (a,b,t) else int(abs(b-a)>t)


if __name__=="__main__":
    check(len(sys.argv) in (3,4))
    method=manifest
    if len(sys.argv)==4:
        check(sys.argv[3]=="fetch")
        method=fetch
    sys.stdout.buffer.write(wire(method(Path(sys.argv[1]),sys.argv[2])))
