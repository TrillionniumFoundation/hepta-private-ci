"""Prepare the two public corpora without inspecting later labels during fitting."""
import csv
from datetime import date,datetime,timedelta
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import zipfile

from cache_tasks import ARCHIVE,Task,encoded,require,sample,tasks
from scale_grid import KERNEL,fixed

SEOUL = "139e9908f0a3544bb222386855c9ce107e96467306bb8e4ce936aab59e7baac4"
PRICES = {"washington":20,"seoul":100}
BEGIN = date(2017,12,1)


def data(path,city,phase):
    if city=="washington":
        return tasks(path,phase)
    require(city=="seoul","unknown city")
    raw = path.read_bytes()
    require(sha256(raw).hexdigest()==SEOUL,"Seoul source identity")
    lo,hi = {"A":(0,91),"B":(91,182),"C":(182,365)}[phase]
    values = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z,z.open("SeoulBikeData.csv") as f:
        for row in csv.DictReader(io.TextIOWrapper(f,encoding="latin1",newline="")):
            day = datetime.strptime(row["Date"],"%d/%m/%Y").date()
            if not lo<=(day-BEGIN).days<hi:
                continue
            h,y = int(row["Hour"]),int(row["Rented Bike Count"])
            require(0<=h<24 and 0<=y<=10**6 and (day,h) not in values,"hourly record")
            values[day,h] = y
    bins = [[] for _ in range(8)]
    for (t,h),v in sorted(values.items()):
        prev = (t-timedelta(days=7),h)
        if prev in values:
            bins[int(t.weekday()>=5)*4+h//6].append(
                Task(f"{t.isoformat()}T{h:02}",values[prev],v))
    return bins,len(values)


def cut(rows,p):
    options = {-1}|{x for _,x,_ in rows}
    return min(options,key=lambda u:(sum(p if x>u else abs(x-y) for _,x,y in rows),-u))


def fit(rows,p):
    return dict(cut=cut(rows,p),state=fixed([(x,y) for _,x,y in rows],p))


def build(path,city):
    p = PRICES[city]
    a,x = data(path,city,"A")
    b,y = data(path,city,"B")
    slots = []
    training = []
    for a0,b0 in zip(a,b,strict=True):
        first = sample(a0,3)
        last = sample(b0,5)
        items = first+last
        training.extend(items)
        i,j = [sum(abs(t.y-t.x)>p for t in v) for v in (first,last)]
        d = fit(items,p)
        controls = dict(always=1,never=0,train=int(i>=2),validation=int(j>=3),
                        majority=int(i+j>4),loss=int(d["state"][0]>8*p),
                        selected=int(i>=2 and j>=4))
        slots.append(dict(**d,controls=controls))
    require(len({t.stamp for t in training})==len(training)==64,"training timestamps")
    return dict(price=p,hours=[x,y],eligible=[list(map(len,w)) for w in (a,b)],
                training=sha256(encoded(training)).hexdigest(),
                slots=slots,shared=fit(training,p))


def plan(dc,seoul):
    return dict(kernel=KERNEL,sources=[ARCHIVE,SEOUL],washington=build(dc,"washington"),
                seoul=build(seoul,"seoul"))


if __name__=="__main__":
    print(json.dumps(plan(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
