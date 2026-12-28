"""Owner-side data decoding and time validation. UCI 501, 12 station files."""
import csv
from datetime import datetime,timedelta
from decimal import Decimal
import io
from pathlib import Path
import zipfile

from room_data import check,digest
from lag_native import NA

BEGIN=datetime(2013,3,1)
CUT=datetime(2016,1,1)
END=datetime(2017,3,1)
H=timedelta(hours=1)
TRAIN=(CUT-BEGIN)//H
SIZE=(END-BEGIN)//H


def unwrap(buf,layer=0):
    check(layer<=2,"nested archive")
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        for e in z.infolist():
            if e.is_dir() or "__MACOSX/" in e.filename:
                continue
            if e.filename.lower().endswith((".zip",".csv")):
                check(e.file_size<64*1024*1024,"file bound")
                raw=z.read(e)
                if e.filename.lower().endswith(".zip"):
                    yield from unwrap(raw,layer+1)
                else:
                    yield raw


def value(text):
    if text.strip() in ("NA","NaN",""):
        return NA
    x=Decimal(text)*1000
    check(x.is_finite() and x==int(x) and 0<=x<NA,"PM in milli-units")
    return int(x)


def stations(path):
    seen=set()
    for raw in unwrap(Path(path).read_bytes()):
        values=[]
        name=None
        for j,r in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))):
            t=datetime(*(int(r[k]) for k in ("year","month","day","hour")))
            if not j:
                name=r["station"]
            check(t==BEGIN+j*H and int(r["No"])==j+1 and r["station"]==name,"calendar")
            values.append(value(r["PM2.5"]))
        check(len(values)==SIZE and name and name.isalpha() and name not in seen,"coverage")
        seen.add(name)
        yield name,digest(raw),values
    check(len(seen)==12,"stations")


def month(j):
    return (BEGIN+j*H).strftime("%Y-%m")
