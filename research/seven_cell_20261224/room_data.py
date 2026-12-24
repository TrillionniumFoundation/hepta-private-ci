"""Read the pinned UCI 357 archive. Do not write outcomes into feature views."""
from bisect import bisect_right
import csv
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import zipfile

Q = 1 << 22
PRICES = (Q//32, Q//128, Q//8)
ARCHIVE = "4ae3f46aa98eedff564a9f6924d1635173e2fd2c816004342a9be93076d3a81a"
TRAIN = "datatraining"
TEST = ("datatest", "datatest2")
SIZES = {TRAIN:8143, TEST[0]:2665, TEST[1]:9752}
HERE = Path(__file__).resolve().parent


def check(ok, name):
    if not ok:
        raise ValueError(name)


def encode(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"


def digest(data):
    return sha256(data).hexdigest()


def items(path,name):
    buf = Path(path).read_bytes()
    check(digest(buf)==ARCHIVE and name in SIZES,"archive")
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        lines = csv.reader(io.StringIO(z.read(name+".txt").decode()))
        check(next(lines)==["date","Temperature","Humidity","Light","CO2",
                             "HumidityRatio","Occupancy"],"header")
        previous = None
        n = 0
        for n,line in enumerate(lines,1):
            check(len(line)==8,"columns")
            stamp = datetime.fromisoformat(line[1])
            check(previous is None or 45<=(stamp-previous).total_seconds()<=75,"clock")
            previous = stamp
            x = 4*int(8<=stamp.hour<18)+bisect_right((500,650,900),float(line[5]))
            yield x,int(float(line[4])>=200),line
        check(n==SIZES[name],"rows")


def training(path):
    for x,z,line in items(path,TRAIN):
        y = int(line[-1])
        check(y in (0,1),"label")
        yield x,z,y


if __name__=="__main__":
    directory = Path(sys.argv[2])
    directory.mkdir(exist_ok=False)
    for key in TEST:
        features = [[x,z] for x,z,_ in items(sys.argv[1],key)]
        (directory/(key+".json")).write_bytes(encode(features))
        print(key,len(features),digest(encode(features)))
