"""Read only the designated dated period and form timestamped cache questions."""
from collections import namedtuple
import csv
from datetime import date,timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

ARCHIVE = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
PERIODS = {
    "A": (date(2011,1,1),date(2011,7,1)),
    "B": (date(2011,7,1),date(2012,1,1)),
    "C": (date(2012,1,1),date(2013,1,1)),
}
PRICE = 20
HERE = Path(__file__).resolve().parent
Task = namedtuple("Task","stamp x y")


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def encoded(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()


def ref(t):
    return sha256(encoded(["hepta-cache-uci275-v1",ARCHIVE,t.stamp,t.x,PRICE])).hexdigest()


def target(t):
    return int(abs(t.y-t.x)>PRICE)


def tasks(path,phase):
    lo,hi = PERIODS[phase]
    raw = path.read_bytes()
    require(sha256(raw).hexdigest()==ARCHIVE,"archive identity")
    bins = [[] for _ in range(8)]
    values = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z, z.open("hour.csv") as src:
        for row in csv.DictReader(io.TextIOWrapper(src,encoding="ascii",newline="")):
            day = date.fromisoformat(row["dteday"])
            if not lo<=day<hi:
                continue
            hour = int(row["hr"])
            y = int(row["cnt"])
            key = (day,hour)
            require(0<=hour<24 and 0<=y<2**31 and key not in values,"hourly source")
            values[key] = y
    for (day,hour),y in sorted(values.items()):
        prev = (day-timedelta(days=7),hour)
        if prev in values:
            group = int(day.weekday()>=5)*4+hour//6
            stamp = f"{day.isoformat()}T{hour:02}"
            bins[group].append(Task(stamp,values[prev],y))
    return bins,len(values)


def sample(group,k):
    m = len(group)
    require(m>=k,"insufficient tasks")
    return [group[(2*i+1)*m//(2*k)] for i in range(k)]
