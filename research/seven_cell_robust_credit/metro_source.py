"""NYC DOT archived 15-minute counter readings. Split by public calendar before retrieval."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date,datetime,timedelta
import io
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from deferred_check import wire
from hour_source import period
from scale_audit import check
from settle_split_check import digest


SITES = ("100009426","100009427","100009428","100010017","100010022")
YEARS = range(2016,2026)
ENDPOINT = "https://data.cityofnewyork.us/resource/uczf-rk3c.csv?"
LIMIT = 20000
CAP = 2**20


def url(site,year,phase):
    a,b = period(year,phase)
    check(site in SITES and year in YEARS)
    query = dict()
    query["$select"] = "id,date,counts,status"
    query["$where"] = f"id={site} AND date >= '{a}T00:00:00.000' AND date < '{b}T00:00:00.000'"
    query["$order"] = "date,countid"
    query["$limit"] = LIMIT
    return ENDPOINT+urlencode(query)


def parse(data,site,year,phase):
    check(0<len(data)<CAP)
    reader = csv.reader(io.StringIO(data.decode("ascii"),newline=""),strict=True)
    check(next(reader)==["id","date","counts","status"])
    start,end = period(year,phase)
    seq = defaultdict(list)
    status = Counter()
    total = 0
    for counter,stamp,value,flag in reader:
        t = datetime.fromisoformat(stamp)
        check(site==counter and start<=t.date()<end and not t.tzinfo and t.minute%15==0
              and t.second==t.microsecond==0 and flag in ("0","1","2","4","8","16"))
        status[flag] += 1
        valid = re.fullmatch("[0-9]+(?:[.]0+)?",value)
        number = int(value.split(".")[0]) if valid else None
        seq[t].append((number,flag))
        total += 1
    check(total<LIMIT)
    valid = {}
    raw = set()
    for t,rows in sorted(seq.items()):
        if len(rows)==1:
            value,flag = rows[0]
            if value is not None and flag not in ("1","2"):
                valid[t] = value
                if flag=="0":
                    raw.add(t)
    hours = {}
    direct = set()
    for t in valid:
        if t.minute:
            continue
        group = [t+timedelta(minutes=j) for j in (0,15,30,45)]
        if all(a in valid for a in group):
            value = sum(valid[a] for a in group)
            if value<=1000000:
                hours[t] = value
                if set(group)<=raw:
                    direct.add(t)
    tasks = [[] for _ in range(8)]
    original = []
    for t,y in hours.items():
        past = t-timedelta(days=7)
        if past in hours:
            row = (t.isoformat(timespec="hours"),hours[past],y)
            tasks[4*int(t.weekday()>=5)+t.hour//6].append(row)
            if t in direct and past in direct:
                original.append(row[0])
    stamp = dict(sha256=digest(data),size=len(data),rows=total,hours=len(hours),source=status,
                 duplicates=sum(len(q) for q in seq.values() if len(q)>1),
                 missing=(end-start).days*96-len(seq),valid_quarters=len(valid),
                 pairs=list(map(len,tasks)),raw_pairs=len(original),tasks=digest(wire(tasks)))
    return tasks,original,stamp


def one(root,site,year,phase):
    key = f"{site}_{year}{phase}"
    path = root/(key+".csv")
    if not path.exists():
        try:
            req = Request(url(site,year,phase),headers={"Accept":"text/csv"})
            with urlopen(req,timeout=65) as res:
                check(res.status==200 and res.geturl().startswith("https://data.cityofnewyork.us/"))
                data = res.read(CAP)
            parse(data,site,year,phase)
        except HTTPError as exc:
            return key,dict(failure="HTTP",code=exc.code)
        except (URLError,OSError,TimeoutError) as exc:
            return key,dict(failure=type(exc).__name__)
        except (ValueError,csv.Error) as exc:
            return key,dict(failure="schema",size=len(data),sha256=digest(data))
        with path.open("xb") as out:
            out.write(data)
    check(path.is_file() and not path.is_symlink())
    return key,parse(path.read_bytes(),site,year,phase)[-1]


def inspect(folder,phase):
    check(phase in ("AB","C") and not folder.is_symlink())
    folder.mkdir(mode=0o700,exist_ok=True)
    tasks = [(s,y,a) for y in YEARS for s in SITES for a in phase]
    allowed = {f"{s}_{y}{a}.csv" for s,y,a in tasks}
    check({p.name for p in folder.iterdir()}<=allowed)
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(pool.map(lambda x:one(folder,*x),tasks))


def test():
    s = SITES[0]
    start = datetime(2016,1,1)
    rows = []
    for j in range(9*96):
        d = start+timedelta(minutes=15*j)
        value = 18 if j%4==2 else 0
        if j==10:
            continue
        flag = {5:4,15:2,16:1,21:8,26:16}.get(j,0)
        line = f"{s},{d.isoformat()},{value},{flag}"
        rows.append(line)
        if j==29:
            rows.append(line)
    def pack(lines):
        return ("id,date,counts,status\n"+"\n".join(lines)+"\n").encode()
    pairs,plain,stats = parse(pack(rows),s,2016,"A")
    check(stats["rows"]==864 and stats["duplicates"]==2 and stats["missing"]==(121-9)*96+1)
    check(stats["hours"]==212 and sum(stats["pairs"])==44 and len(plain)==41)
    check(all(x==y==18 for items in pairs for _,x,y in items))
    for change in ("2016-01-01T00:14:00,1,0","2016-05-01T00:00:00,1,0",
                   "2016-01-01T00:00:00,1,3"):
        try:
            parse(pack([s+","+change]),s,2016,"A")
        except ValueError:
            continue
        raise ValueError("accepted invalid row")
    return stats


if __name__=="__main__":
    os.umask(0o077)
    result = test() if sys.argv[1:]==["test"] else inspect(Path(sys.argv[1]),sys.argv[2])
    sys.stdout.buffer.write(wire(result))
