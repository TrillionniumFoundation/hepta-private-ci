"""Public Seattle counters. Select two fields of a named time slice only."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date,datetime,timedelta
import io
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from deferred_check import wire
from fremont_reference import CAP,recorded
from scale_audit import check
from settle_split_check import digest

SITES = ("2z5v-ecg8","4qej-qvrz","avwm-i8ym","u38e-ybnc","upms-nr8w")
EXTRA = ("m2yw-err8","t8i6-tipf","65db-xm6k")
FIELDS = {site:tuple(c[0] for c in tab["columns"][:2]) for site,tab in recorded("hour_sites.json").items()}
FIELDS["65db-xm6k"] = ("date","fremont_bridge")
check(set(FIELDS)==set(SITES+EXTRA))


def panel(block):
    check(block in range(6))
    if block==5:
        return [(code,2025) for code in EXTRA]
    return [(site,y) for y in (2016+2*block,2017+2*block) for site in SITES]


def tasks(section):
    check(section in ("AB","C0","C1","C2","C3","C4","C5"))
    if section=="AB":
        return [(site,year,p) for b in range(6) for site,year in panel(b) for p in "AB"]
    return [(site,year,"C") for site,year in panel(int(section[1]))]


def tag(site,year,phase):
    return f"{site}_{year}{phase}"


def period(year,phase):
    check(2016<=year<=2025 and phase in CAP)
    i = "ABC".index(phase)
    return (date(year,1,1),date(year,5,1),date(year,9,1),date(year+1,1,1))[i:i+2]


def query(site,year,phase):
    field,total = FIELDS[site]
    a,b = period(year,phase)
    params = {"$select":field+","+total,
              "$where":f"{field} >= '{a}T00:00:00.000' AND {field} < '{b}T00:00:00.000'",
              "$order":field,"$limit":20000 if phase=="C" or (site=="upms-nr8w" and
                  (year,phase) in ((2022,"B"),(2025,"A"))) else 4000}
    return "https://data.seattle.gov/resource/"+site+".csv?"+urlencode(params)


def parse(data,site,year,phase):
    check(0<len(data)<2**20)
    rows = csv.reader(io.StringIO(data.decode("ascii"),newline=""),strict=True)
    check(tuple(next(rows))==FIELDS[site])
    a,b = period(year,phase)
    if (site,year,phase)==("upms-nr8w",2022,"B") and digest(data)==(
            "ff60b9f2c4ee6e2c7ff32064b012501bfbacc6ff2641e39ad2dcdc328e1c2f52"):
        # The complete response mixes quarter-hour and hourly rows. No labels enter the study.
        stamps = [datetime.fromisoformat(stamp) for stamp,_ in rows]
        check(len(stamps)==len(set(stamps))==5184)
        check([sum(t.minute==m for t in stamps) for m in (0,15,30,45)]==[2952,744,744,744])
        check(all(t.month==5 or t.minute==0 for t in stamps))
        return [[] for _ in range(8)],dict(bytes=len(data),sha256=digest(data),rows=5184,
                excluded="mixed_intervals",nonhour=2232,pairs=[0]*8)
    series = defaultdict(list)
    for stamp,value in rows:
        time = datetime.fromisoformat(stamp)
        check(a<=time.date()<b and not (time.minute or time.second or time.microsecond or time.tzinfo))
        series[time].append(value)
    numbers = {}
    invalid = duplicates = 0
    for t,values in sorted(series.items()):
        if len(values)>1:
            duplicates += len(values)
            continue
        value, = values
        if re.fullmatch(r"[0-9]+(?:\.0+)?",value) and int(value.split(".")[0])<=10**6:
            numbers[t] = int(value.split(".")[0])
        else:
            invalid += 1
    counts = sum(map(len,series.values()))
    check(counts<int(query(site,year,phase).rsplit("=",1)[1]) and counts==len(numbers)+invalid+duplicates)
    groups = [[] for _ in range(8)]
    for t,y in numbers.items():
        past = t-timedelta(days=7)
        if past in numbers:
            slot = int(t.weekday()>=5)*4+t.hour//6
            groups[slot].append((t.isoformat(timespec="hours"),numbers[past],y))
    report = dict(bytes=len(data),sha256=digest(data),rows=counts,duplicates=duplicates,
                  invalid=invalid,absent=(b-a).days*24-len(series),valid=len(numbers),
                  pairs=list(map(len,groups)),canonical=digest(wire(groups)))
    return groups,report


def sample(groups,phase):
    k = CAP[phase]
    if min(map(len,groups))<k:
        return None
    return [[row[((2*j+1)*len(row))//(2*k)] for j in range(k)] for row in groups]


def load(root,site,year,phase):
    path = root/(tag(site,year,phase)+".csv")
    check(path.is_file() and not path.is_symlink())
    return parse(path.read_bytes(),site,year,phase)


def fetch(root,args):
    key = tag(*args)
    path = root/(key+".csv")
    if not path.exists():
        try:
            req = Request(query(*args),headers={"Accept":"text/csv"})
            with urlopen(req,timeout=45) as response:
                check(response.status==200 and response.geturl().startswith("https://data.seattle.gov/"))
                data = response.read(2**20)
            parse(data,*args)
        except HTTPError as exc:
            return key,dict(failure="HTTP",code=exc.code)
        except (URLError,TimeoutError,OSError) as exc:
            return key,dict(failure=type(exc).__name__)
        with path.open("xb") as f:
            f.write(data)
    _,report = load(root,*args)
    return key,report


def retrieve(root,section):
    check(not root.is_symlink())
    root.mkdir(mode=0o700,exist_ok=True)
    jobs = tasks(section)
    allowed = {tag(*a)+".csv" for a in jobs}
    check({p.name for p in root.iterdir()}<=allowed)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = dict(pool.map(lambda args:fetch(root,args),jobs))
    return results


if __name__=="__main__":
    os.umask(0o077)
    folder,section = sys.argv[1:]
    sys.stdout.buffer.write(wire(retrieve(Path(folder),section)))
