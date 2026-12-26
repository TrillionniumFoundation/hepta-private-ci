"""View builder owned by the data custodian. The predictor never reads this archive."""
import csv
from datetime import datetime
from fractions import Fraction as F
import io
from pathlib import Path
import sys
import zipfile

from room_data import check,digest,encode
from site_data import grid,write

ARCHIVE = "2fccf354445d886e7917620b0195db1f3e3e34d5a067a93b844694a4c561255a"
CSV = "2820bf712ad0275cb18b85a05250926100d8e65ebb9f4d2d016ca91ea152a25d"
SENSORS = ["T1","RH_1","T2","RH_2","T3","RH_3"]
SPLITS = {"train":(0,512),"valid":(512,768),"test":(768,1160)}


def raw(path):
    buf = Path(path).read_bytes()
    check(digest(buf)==ARCHIVE,"archive")
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        data = z.read("energydata_complete.csv")
    check(len(data)==11979363 and digest(data)==CSV,"CSV")
    lines = csv.reader(io.StringIO(data.decode("utf-8-sig")))
    header = next(lines)
    check(header[:9]==["date","Appliances","lights",*SENSORS],"columns")
    rows = list(lines)
    check(len(rows)==19735 and all(len(r)==len(header) for r in rows),"rows")
    return rows


def outcome(data,k):
    check(0<=k<1160,"ordinal")
    return int(F(data[k*17+16][1])>=100)


def window(data,k):
    i = k*17
    x = [[grid((F(v)-a)/b) for v,a,b in zip(r[3:9],[20,50]*3,[10,50]*3,strict=True)]
         for r in data[i:i+16]]
    return dict(row=i+1,values=x)


def prepare(archive,path):
    rows = raw(archive)
    times = [datetime.fromisoformat(r[0]) for r in rows]
    gaps = [[i,int((b-a).total_seconds())] for i,(a,b) in enumerate(zip(times,times[1:]),1)
            if (b-a).total_seconds()!=600]
    path.mkdir(exist_ok=False)
    for name,(a,b) in SPLITS.items():
        write(path/(name+".json"),[window(rows,k) for k in range(a,b)])
        if name!="test":
            write(path/(name+"_y.json"),[outcome(rows,k) for k in range(a,b)])
    pins = {p.name:digest(p.read_bytes()) for p in sorted(path.iterdir())}
    return dict(pins=pins,rows=len(rows),first=str(times[0]),last=str(times[-1]),gaps=gaps,
                test_start=str(times[768*17]),unused=len(rows)-1160*17,
                channels=SENSORS,windows=SPLITS,archive=ARCHIVE,csv=CSV)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(prepare(sys.argv[1],Path(sys.argv[2]))))
