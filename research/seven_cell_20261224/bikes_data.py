"""UCI 275, one non-overlapping, chronological record horizon. Data owner only."""
import csv
from datetime import datetime,timedelta
from fractions import Fraction as F
import io
from pathlib import Path
import sys
import zipfile

from room_data import check,digest,encode
from site_data import grid,write

ZIP = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
CSV = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"


def raw(archive):
    buf = Path(archive).read_bytes()
    check(digest(buf)==ZIP,"archive")
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        b = z.read("hour.csv")
    check(digest(b)==CSV,"CSV")
    table = list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))))
    check(len(table)==17379 and all(int(r["instant"])==i for i,r in enumerate(table,1)),
          "chronology")
    return table


def timestamp(r):
    return datetime.fromisoformat(r["dteday"])+timedelta(hours=int(r["hr"]))


def sensor(r):
    return [grid(x) for x in [F(2*int(r["hr"])-23,23),F(2*int(r["workingday"])-1),
            2*F(r["temp"])-1,2*F(r["hum"])-1,2*F(r["windspeed"])-1,
            F(2*int(r["weathersit"])-5,3)]]


def bit(rows,i):
    return int(int(rows[17*i+16]["cnt"])>=200)


def build(archive,folder):
    data = raw(archive)
    t = list(map(timestamp,data))
    gaps = [[i,int((b-a).total_seconds()/3600)] for i,(a,b) in enumerate(zip(t,t[1:]),1)
            if b-a!=timedelta(hours=1)]
    folder.mkdir(exist_ok=False)
    spans = {}
    def section(name,lo,hi,labels=False):
        rows = [dict(row=17*i+1,values=list(map(sensor,data[17*i:17*i+16]))) for i in range(lo,hi)]
        write(folder/(name+".json"),rows)
        spans[name] = dict(start=str(t[17*lo]),end=str(t[17*hi-1]),windows=len(rows))
        if labels:
            y = [bit(data,i) for i in range(lo,hi)]
            write(folder/(name+"_labels.json"),y)
            spans[name]["positive"] = sum(y)
    for g,offset in ((1,0),(2,336)):
        section(f"train{g}",offset,offset+256,True)
        section(f"select{g}",offset+256,offset+320,True)
        section(f"use{g}",offset+320,offset+336)
    section("future",672,1022)
    return dict(archive=ZIP,csv=CSV,n=len(data),gaps=gaps,spans=spans,unused=len(data)-17*1022,
                forecast_gap_count=sum(int(i%17==16) for i,_ in gaps if i<17*1022),
                pins={p.name:digest(p.read_bytes()) for p in sorted(folder.iterdir())})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(build(sys.argv[1],Path(sys.argv[2]))))
