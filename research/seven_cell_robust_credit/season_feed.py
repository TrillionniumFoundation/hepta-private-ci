"""Acquire one already committed time segment. Expose only delayed covariates to the caller."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date,datetime
import io
import json
import os
from pathlib import Path
import re
import sys
from types import FunctionType
from urllib.request import Request,urlopen

from deferred_check import wire,HERE
from hour_source import FIELDS,query,parse
from scale_audit import check
from settle_split_check import digest

MONTHS = (1,3,5,7,9,12)


def period(year,i):
    check(year==2026 and i in range(5))
    return date(year,MONTHS[i],1),date(year,MONTHS[i+1],1)


def address(site,year,i):
    return FunctionType(query.__code__,dict(query.__globals__,period=period))(site,year,i)


def write(path,blob):
    check(not path.is_symlink())
    if path.exists():
        check(path.read_bytes()==blob)
    else:
        with path.open("xb") as fp:
            fp.write(blob)


def reconstruct(blob,site,i):
    reader = FunctionType(parse.__code__,dict(parse.__globals__,period=period,query=address))
    pieces,status = reader(blob,site,2026,i)
    calendar = defaultdict(list)
    for stamp,val in list(csv.reader(io.StringIO(blob.decode("ascii"))))[1:]:
        t = datetime.fromisoformat(stamp)
        calendar[24*t.toordinal()+t.hour].append((stamp[:13],val))
    valid = {}
    for key,rows in calendar.items():
        if len(rows)==1:
            (s,v), = rows
            if re.fullmatch(r"[0-9]+([.]0+)?",v):
                num = int(v.partition(".")[0])
                if num<=10**6:
                    valid[key] = s,num
    direct = sorted((s,valid[t-168][1],v) for t,(s,v) in valid.items() if t-168 in valid)
    check(direct==sorted(r for p in pieces for r in p))
    check(len(calendar)+status["absent"]==24*(period(2026,i)[1]-period(2026,i)[0]).days)
    return status,direct


def collect(home,i,site):
    path = home/(site+".csv")
    check(not path.is_symlink())
    if not path.exists():
        q = Request(address(site,2026,i),headers={"Accept":"text/csv"})
        with urlopen(q,timeout=55) as response:
            check(response.status==200 and response.geturl().startswith("https://data.seattle.gov/"))
            blob = response.read(2**20)
        reconstruct(blob,site,i)
        write(path,blob)
    return site,reconstruct(path.read_bytes(),site,i)


def fetch(root,i,plan):
    check(i in range(5) and not root.is_symlink())
    lock = json.loads(plan.read_bytes())
    check(lock["index"]==i and len(lock["previous"])==i)
    meta = json.loads((HERE/"season_sources.json").read_bytes())
    check(sorted(FIELDS)==[item[0] for item in meta])
    home = root/str(i)
    home.mkdir(mode=0o700,parents=True,exist_ok=True)
    check(not home.is_symlink())
    write(home/"plan",plan.read_bytes())
    with ThreadPoolExecutor(max_workers=2) as pool:
        source = dict(pool.map(lambda s:collect(home,i,s),sorted(FIELDS)))
    record = {k:status for k,(status,rows) in source.items()}
    visible = {k:[[s,x] for s,x,y in rows] for k,(status,rows) in source.items()}
    actual = {k:[abs(x-y) for s,x,y in rows] for k,(status,rows) in source.items()}
    write(home/"visible",wire(visible))
    write(home/"answers",wire(actual))
    return dict(index=i,plan=digest(plan.read_bytes()),sources=record,
                visible=digest(wire(visible)),answers=digest(wire(actual)))


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(fetch(Path(sys.argv[1]),int(sys.argv[2]),Path(sys.argv[3])),sort_keys=True,indent=2))
