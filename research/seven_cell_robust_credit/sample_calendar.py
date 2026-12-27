"""Fixed public Seattle total-count panels for a test-only selected forecast."""
import csv
from datetime import datetime,timedelta
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parent
SITES=("4qej-qvrz","u38e-ybnc","t8i6-tipf","m2yw-err8")
START=("2026-09-01","2026-10-06","2026-11-03")
HOURS=(7,10,15,18)
META={m["id"]:m for m in json.loads((ROOT/"delay_sites.json").read_bytes())}


def check(ok):
    if not ok:
        raise ValueError("sample failed")


def wire(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")


def slots(ix):
    day=datetime.fromisoformat(START[ix])
    for site in SITES:
        for h in HOURS:
            times=[(day+timedelta(days=7*i,hours=h)).isoformat() for i in range(4)]
            key=sha256(wire(["read-weekly-v1",site,times,20])).hexdigest()
            yield key,site,times


def read(raw,site):
    check(len(raw)<=1048576 and META[site]["license"]=="Public Domain")
    src=csv.reader(raw.decode("ascii").splitlines())
    check(next(src)==["date",META[site]["column"]])
    groups={}
    count=0
    for ts,v in src:
        t=datetime.fromisoformat(ts)
        check(datetime(2026,9,1)<=t<datetime(2026,12,1))
        parent=t.replace(minute=0,second=0,microsecond=0)
        good=t==parent and bool(re.fullmatch("[0-9]+(?:[.]0+)?",v))
        value=int(Fraction(v)) if good else -1
        groups.setdefault(parent.isoformat(),[]).append(value)
        count+=1
    check(count<9000)
    kept={h:n[0] for h,n in groups.items() if len(n)==1 and 0<=n[0]<=10**6}
    return kept,dict(raw=count,valid=len(kept),bytes=len(raw),sha=sha256(raw).hexdigest())


def acquire(folder,limit=10000):
    check(limit in (10000,9000))
    folder.mkdir(exist_ok=True)
    check(not folder.is_symlink())
    for site in SITES:
        dst=folder/(site+".csv")
        check(not dst.is_symlink())
        if dst.exists():
            read(dst.read_bytes(),site)
            continue
        m=META[site]
        t=m["time"]
        label=t if t=="date" else t+" as date"
        query={"$select":label+","+m["column"],
               "$where":t+" >= '2026-09-01T00:00:00.000' AND "+t+" < '2026-12-01T00:00:00.000'",
               "$order":t,"$limit":str(limit)}
        url="https://data.seattle.gov/resource/"+site+".csv?"+urlencode(query)
        with urlopen(Request(url,headers={"User-Agent":"HeptaResearch/1.0"}),timeout=42) as r:
            raw=r.read(1048577)
        read(raw,site)
        with dst.open("xb") as f:
            f.write(raw)


def prepare(folder):
    check(not folder.is_symlink() and {p.name for p in folder.iterdir()}=={s+".csv" for s in SITES})
    values={}
    manifest={}
    for site in SITES:
        p=folder/(site+".csv")
        check(p.is_file() and not p.is_symlink())
        values[site],manifest[site]=read(p.read_bytes(),site)
    rows={}
    for i in range(3):
        for key,site,t in slots(i):
            x=[values[site].get(n) for n in t]
            labels=[int(abs(u-v)>20) if u is not None and v is not None else None
                    for u,v in zip(x,x[1:])]
            rows[key]=dict(i=i,site=site,times=t,x=x,y=labels)
    check(len(rows)==48)
    return dict(manifest=manifest,rows=rows)


def visible(panel):
    return [[(k,row["y"][0] if None not in row["y"] else None)
              for k,row in sorted(panel["rows"].items()) if row["i"]==i] for i in range(3)]


if __name__=="__main__":
    folder=Path(sys.argv[1])
    if len(sys.argv)==3:
        acquire(folder,int(sys.argv[2]))
    panel=prepare(folder)
    sys.stdout.buffer.write(wire(dict(manifest=panel["manifest"],assigned=visible(panel),
                                      record=sha256(wire(panel)).hexdigest())))
