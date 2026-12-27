"""Custodian of the retrospective hourly lookup. Runner receives individual files only."""
from bisect import bisect_right
import csv
from datetime import datetime,timedelta
from fractions import Fraction as F
import io
from pathlib import Path
import struct
import sys

from room_data import check,digest,encode
from site_data import write

CSV="670a47f8c76eb5de5936354a4c5de70ce5d5da76e2483c9df3884030aded8016"
Q=1<<24
CUTS=(25,50,75,100,150)
EMPTY=(1<<32)-1


def decode(file):
    raw=Path(file).read_bytes()
    check(digest(raw)==CSV,"UCI 381")
    source=csv.DictReader(io.StringIO(raw.decode("ascii")))
    series={}
    for index,row in enumerate(source):
        ts=datetime(*(int(row[k]) for k in ("year","month","day","hour")))
        check(index+1==int(row["No"]) and ts==datetime(2010,1,1)+timedelta(hours=index),"chronology")
        value=row["pm2.5"]
        if value=="NaN":
            series[ts]=None
        else:
            z=F(value)
            check(z.denominator==1 and 0<=z<EMPTY,"integer reading")
            series[ts]=int(z)
    check(len(series)==43824,"timesteps")
    return series


def key(x):
    return 6 if x is None else bisect_right(CUTS,x)


def number(t):
    return int(t.strftime("%Y%m%d%H"))


def side_record(q,value,high):
    n=EMPTY if value is None or (value>=75)!=high else value
    return struct.pack(">4sQI",b"PMR1" if high else b"PMR0",q,n)


def fit(series):
    counts=[[0,0] for _ in range(7)]
    until=datetime(2013,1,1)
    hour=timedelta(hours=1)
    for t,x in series.items():
        if t+hour>=until:
            break
        y=series[t+hour]
        if y is not None:
            item=counts[key(x)]
            item[0]+=1
            item[1]+=int(y>=75)
    table=[round(F((2*s+1)*Q,2*n+2)) for n,s in counts]
    return dict(counts=counts,table=table,pairs=sum(n for n,_ in counts))


def panel(series):
    tr=fit(series)
    months=[]
    for year in (2013,2014):
        for month in range(1,13):
            items=[]
            for h in range(8,18):
                start=datetime(year,month,15,h)
                end=start+timedelta(hours=1)
                x,y=series[start],series[end]
                f=2 if x is None else (3 if x>=75 else 1)
                items.append((number(end),f,tr["table"][key(x)],y))
            months.append(items)
    return tr,months


def prepare(file,root):
    root=Path(root)
    root.mkdir()
    training,months=panel(decode(file))
    files={}
    def put(path,data):
        with path.open("xb") as f:
            f.write(data)
        files[path.relative_to(root).as_posix()]=digest(data)
    for idx,items in enumerate(months):
        path=root/f"b{idx:02}"
        path.mkdir()
        for i,(q,f,w,y) in enumerate(items):
            put(path/f"{i}.input",struct.pack(">QBi",q,f,w))
            for side in (0,1):
                put(path/f"{i}.{side}",side_record(q,y,side))
    record=dict(csv=CSV,training=training,blocks=len(months),files=len(files),
                manifest=digest(encode(files)))
    write(root/"MANIFEST.json",files)
    write(root/"TRAINING.json",record)
    return record


if __name__=="__main__":
    sys.stdout.buffer.write(encode(prepare(*sys.argv[1:])))
