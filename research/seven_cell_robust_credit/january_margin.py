"""Frozen January 2026 temporal extension, input from the same public NYC DOT counters."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date,datetime,timedelta
import io
import json
import os
from pathlib import Path
import re
import sys
from types import FunctionType
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from deferred_check import wire
from hour_numeric import Kernel
from margin_confirm import features,grade,decision
from margin_cpu import OPTIONS,PIN
from margin_pairs import contrasts
from metro_source import parse,CAP,ENDPOINT
from quarter_bare import mapped
from scale_audit import check
from settle_split_check import digest

SITES = {
    "100009426": 2595,
    "100009427": 2610,
    "100009428": 2409,
    "100010017": 2506,
    "100010018": 2602,
    "100010019": 2603,
    "100010022": 2594,
    "100057316": 2596,
    "100057319": 2611,
    "100057320": 2421,
    "300020241": 2597,
    "300024007": 2606,
    "300027723": 2603,
    "300029647": 0
}
ARMS = {"left":60889,"right":79796,"both":94203,"east":99354,"cache":75631}
START,END = date(2026,1,1),date(2026,1,29)
LAST = datetime(2026,1,28,4,30)


def one(arg):
    root,site = arg
    params = {"$select":"id,date,counts,status",
              "$where":f"id={site} AND date >= '2026-01-01T00:00:00.000' AND date <= '2026-01-28T04:30:00.000'",
              "$order":"date,countid","$limit":5000}
    url = ENDPOINT+urlencode(params)
    path = root/(site+".csv")
    if not path.exists():
        with urlopen(Request(url,headers={"Accept":"text/csv"}),timeout=70) as r:
            check(r.status==200 and r.geturl().startswith("https://data.cityofnewyork.us/"))
            blob = r.read(CAP+1)
        check(0<len(blob)<CAP)
        with path.open("xb") as f:
            f.write(blob)
    check(not path.is_symlink())
    blob = path.read_bytes()
    # Bind only this invocation to the registered partial month. Leave old year checks intact.
    parser = FunctionType(parse.__code__,dict(parse.__globals__,period=lambda y,p:(START,END)))
    cells,_,info = parser(blob,site,2026,"January")
    check(info["rows"]==SITES[site])
    stop = LAST.date().isoformat()
    expected = sorted(z for a in cells for z in a if z[0][:10]<stop)
    seq = defaultdict(list)
    for record in list(csv.reader(io.StringIO(blob.decode("ascii"))))[1:]:
        name,t,y,flag = record
        u = datetime.fromisoformat(t)
        check(name==site and u<=LAST)
        if u.date()<LAST.date():
            val = int(y.partition(".")[0]) if re.fullmatch(r"[0-9]+(?:[.]0+)?",y) and flag not in ("1","2") else None
            seq[u.toordinal()*96+4*u.hour+u.minute//15].append(val)
    hourly = {}
    for start in sorted({k-k%4 for k in seq}):
        available = [seq.get(start+i,[]) for i in range(4)]
        if all(len(x)==1 and x[0] is not None for x in available):
            value = sum(x[0] for x in available)
            if value<=10**6:
                hourly[start//4] = value
    rebuilt = []
    for t,y in hourly.items():
        if t-168 in hourly:
            stamp = date.fromordinal(t//24).isoformat()+f"T{t%24:02d}"
            rebuilt.append((stamp,hourly[t-168],y))
    check(expected==rebuilt)
    return site,(info["sha256"],rebuilt)


def vector(fn,active,rows):
    visible = [[s,x] for s,x,y in rows]
    base,steps,ties = features(visible,active)
    other,proposals = contrasts(visible,active)
    check((base,steps)==(other,proposals))
    actions = {k:decision(fn,base,steps,OPTIONS[idx]) for k,idx in ARMS.items()}
    actions["M8"] = base
    pin = digest(wire({k:sorted(ids) for k,ids in actions.items()}))
    truth = [abs(x-y) for s,x,y in rows]
    # All arms use integer half-units for comparison.
    scores = {k:[2*x for x in grade(mask,truth)] for k,mask in actions.items()}
    scores["mixed"] = [(a+b)//2 for a,b in zip(scores["left"],scores["right"],strict=True)]
    check(len({v[2] for v in scores.values()})==1)
    for k in ARMS:
        check(len(actions[k])==len(base))
    return dict(hours=len(rows),days=len(steps),ties=ties,action=pin,scores=scores)


def run(home,hour,margin):
    home.mkdir(mode=0o700,exist_ok=True)
    check(not home.is_symlink() and {p.name for p in home.iterdir()}<={k+".csv" for k in SITES})
    with ThreadPoolExecutor(max_workers=2) as pool:
        panel = dict(pool.map(one,[(home,k) for k in SITES]))
    check(set(panel)==set(SITES))
    files = []
    active = Kernel(hour)
    entries = {}
    try:
        fn = mapped(margin,PIN,"margin",files)
        for key,(stamp,rows) in sorted(panel.items()):
            entry = vector(fn,active,rows) if rows else dict(hours=0,days=0)
            entries[key] = dict(**entry,raw=stamp)
    finally:
        active.close()
        while files:
            os.close(files.pop())
    used = [e for e in entries.values() if e["days"]>=10]
    check(len(used)>0)
    totals = {k:[sum(row["scores"][k][i] for row in used) for i in range(3)]
              for k in (*ARMS,"M8","mixed")}
    compare = {}
    for k in (*ARMS,"M8"):
        plus = sum(row["scores"]["mixed"][1]<row["scores"][k][1] for row in used)
        saved = totals[k][1]-totals["mixed"][1]
        hit = totals["mixed"][0]-totals[k][0]
        compare[k] = dict(savings=saved,hits=hit,strict_sites=plus,passes=saved>0 and hit>=0 and plus>=9)
    return dict(entries=entries,unit=2,totals=totals,compare=compare,used=len(used),sites=len(SITES),
                hours=sum(e["hours"] for e in used),sufficient=len(used)>=12,
                passes=len(used)>=12 and all(compare[k]["passes"] for k in ("M8","both","east","cache")),
                task="202601-nyc-margin",all_data_seen_after_freeze=True)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
