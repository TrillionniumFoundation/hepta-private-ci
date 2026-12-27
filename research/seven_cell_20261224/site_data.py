"""Pinned public data and a label-free chronological view for each consumer."""
from bisect import bisect_right
import csv
from datetime import datetime
from fractions import Fraction as F
import io
import json
from pathlib import Path
import sys
import zipfile

from room_data import check,digest,encode

HERE = Path(__file__).resolve().parent
ARCHIVE = "a0db79ee96ea297c22458ac77a28fba20d41246e75d24b2655ca3ab624cc08fd"
DATA = "c090ee5c94b61762bfec9d22767864490b51030f98cca030f02822468db25d9c"
FRONTIER = 6528
N = 10129


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path,data):
    with Path(path).open("xb") as f:
        f.write(encode(data))


def raw(path):
    buf = Path(path).read_bytes()
    check(digest(buf)==ARCHIVE,"archive")
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        data = z.read("Occupancy_Estimation.csv")
        check(digest(data)==DATA,"CSV")
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        check(len(rows)==N,"size")
        return rows


def label(row):
    count = int(row["Room_Occupancy_Count"])
    check(0<=count,"count")
    return int(count>0)


def stamp(row):
    return datetime.strptime(row["Date"]+" "+row["Time"],"%Y/%m/%d %H:%M:%S")


def sensor(row):
    t = stamp(row)
    x = 4*int(8<=t.hour<18)+bisect_right((500,650,900),F(row["S5_CO2"]))
    light = max(F(row[f"S{i}_Light"]) for i in range(1,5))
    return [x,int(light>=50)]


def grid(v):
    return 2*round(min(F(1),max(-F(1),v))*174762)


def sequence(data,start):
    history = None
    readings = []
    for r in data[start:start+16]:
        co = F(r["S5_CO2"])
        temps = [(F(r[f"S{i}_Temp"])-24)/8 for i in range(1,5)]
        diff = (co-history)/100 if history is not None else F(0)
        readings.append(list(map(grid,[*temps,(co-700)/700,diff])))
        history = co
    check(len(readings)==16,"causal sequence")
    return dict(row=start+1,values=readings)


def prepare(archive,out):
    data = raw(archive)
    times = list(map(stamp,data))
    gaps = [[i,int((b-a).total_seconds())] for i,(a,b) in enumerate(zip(times,times[1:]),1)
            if not 0<(b-a).total_seconds()<=90]
    out.mkdir(exist_ok=False)
    pre,post = out/"prefix",out/"test_features"
    pre.mkdir()
    post.mkdir()
    write(pre/"pairs.json",[[*sensor(row),label(row)] for row in data[:FRONTIER]])
    write(post/"pairs.json",[sensor(row) for row in data[FRONTIER:]])
    phases = {"a1":(0,128),"b1":(128,192),"a2":(192,320),"b2":(320,384)}
    for k,(i,j) in phases.items():
        write(pre/(k+".json"),[sequence(data,17*u) for u in range(i,j)])
        write(pre/(k+"_outcomes.json"),[label(data[17*u+16]) for u in range(i,j)])
    test = list(range(FRONTIER,N-16,17))
    write(post/"c.json",[sequence(data,i) for i in test])
    return dict(archive=ARCHIVE,rows=N,frontier=FRONTIER,first=str(times[0]),last=str(times[-1]),
                test_start=str(times[FRONTIER]),gaps=gaps,excluded=(N-FRONTIER)%17,
                windows=len(test),pins={p.relative_to(out).as_posix():digest(p.read_bytes())
                            for p in sorted(out.rglob("*.json"))})


if __name__=="__main__":
    print(json.dumps(prepare(sys.argv[1],Path(sys.argv[2])),indent=2,sort_keys=True))
