"""Four disjoint clocks. Fetch A and B before locking the next-generation rules. C is separate."""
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

SITES={"65db-xm6k":"fremont_bridge","avwm-i8ym":"_2nd_ave_cycletrack","upms-nr8w":"spokane_st_bridge_total"}
GEN=range(1,5)
ORIGIN=datetime(2026,1,5)
WEEK=timedelta(days=7)


def check(value):
    if not value:
        raise ValueError("lineage protocol")


def wire(o):
    return (json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode()


def digest(obj):
    return sha256(wire(obj)).hexdigest()


def dates(g,part):
    check(g in GEN and part in ("AB","C"))
    first=ORIGIN+11*(g-1)*WEEK
    return (first,first+8*WEEK) if part=="AB" else (first+8*WEEK,first+11*WEEK)


def filename(site,g,part):
    check(site in SITES)
    dates(g,part)
    return f"{site}-{g}-{part}.csv"


def read(raw,site,g,part):
    first,last=dates(g,part)
    check(len(raw)<=1048576)
    rows=csv.reader(raw.decode("ascii").splitlines())
    check(next(rows)==["date",SITES[site]])
    groups={}
    total=0
    for key,text in rows:
        t=datetime.fromisoformat(key)
        check(first<=t<last)
        h=t.replace(minute=0,second=0,microsecond=0)
        v=int(Fraction(text)) if h==t and re.fullmatch("[0-9]+(?:[.]0+)?",text) else -1
        groups.setdefault(h,[]).append(v)
        total+=1
    check(total<9000)
    keep={h:n[0] for h,n in groups.items() if len(n)==1 and 0<=n[0]<=1000000}
    return keep,dict(sha256=sha256(raw).hexdigest(),size=len(raw),rows=total,hours=len(keep),
                     duplicates=sum(len(v)>1 for v in groups.values()),start=first.isoformat(),stop=last.isoformat())


def show(folder,part):
    index={}
    names={filename(s,g,part) for s in SITES for g in GEN}
    check(not folder.is_symlink() and {p.name for p in folder.iterdir()}==names)
    for site in SITES:
        for g in GEN:
            p=folder/filename(site,g,part)
            check(p.is_file() and not p.is_symlink())
            _,index[p.name]=read(p.read_bytes(),site,g,part)
    return index


def fetch(folder,part,limit):
    check(limit in (9000,10000))
    folder.mkdir(mode=0o700,exist_ok=True)
    check(not folder.is_symlink())
    for site,column in SITES.items():
        for g in GEN:
            start,end=dates(g,part)
            p=folder/filename(site,g,part)
            check(not p.is_symlink())
            if p.exists():
                read(p.read_bytes(),site,g,part)
                continue
            where=f"date >= '{start.isoformat()}.000' AND date < '{end.isoformat()}.000'"
            params={"$select":"date,"+column,"$where":where,"$order":"date","$limit":str(limit)}
            url="https://data.seattle.gov/resource/"+site+".csv?"+urlencode(params)
            with urlopen(Request(url,headers={"User-Agent":"HeptaResearch/1.0"}),timeout=36) as r:
                raw=r.read(1048577)
            read(raw,site,g,part)
            with p.open("xb") as f:
                f.write(raw)
    return show(folder,part)


def events(ab,site,g,c=None):
    def load(folder,part):
        return read((folder/filename(site,g,part)).read_bytes(),site,g,part)[0]
    data=load(ab,"AB")
    if c is not None:
        data.update(load(c,"C"))
    start=dates(g,"AB")[0]
    phases={"A":[],"B":[]}
    if c is not None:
        phases["C"]=[]
    for week in range(3,8 if c is None else 11):
        phase="A" if week<5 else "B" if week<8 else "C"
        for d in range(7):
            day=[]
            for h in range(24):
                end=start+week*WEEK+timedelta(days=d,hours=h)
                x=[data.get(end-j*WEEK) for j in (3,2,1,0)]
                if None in x:
                    continue
                a,b,y=[int(abs(u-v)>20) for u,v in zip(x,x[1:])]
                day.append((h,int(d>=5),a,b,y))
            phases[phase].append(day)
    return phases


if __name__=="__main__":
    folder,part=Path(sys.argv[1]),sys.argv[2]
    record=fetch(folder,part,int(sys.argv[3])) if len(sys.argv)==4 else show(folder,part)
    sys.stdout.buffer.write(wire(record))
