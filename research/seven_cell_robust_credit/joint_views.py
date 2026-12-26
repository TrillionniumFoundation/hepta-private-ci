"""Prepare immutable public views. Output partitions are opened by the custodian."""
from bisect import bisect_right
from collections import defaultdict
import csv
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import struct
import sys

from share_core import W, digest, encode, require, save

SOURCE = "670a47f8c76eb5de5936354a4c5de70ce5d5da76e2483c9df3884030aded8016"
EMPTY = (1<<32)-1
QUESTION = struct.Struct(">QBI")
PART = struct.Struct(">4sQI")


def bucket(x):
    return 6 if x is None else bisect_right((25, 50, 75, 100, 150), x)


def fit(history):
    table = [[0,0] for _ in range(7)]
    counts = defaultdict(lambda: [0,0])
    for j in range(len(history)-1):
        target = history[j+1]
        if target is None:
            continue
        k = bucket(history[j])
        update = [table[k]]
        if j:
            update.append(counts[bucket(history[j-1]),k])
        for r in update:
            r[0] += 1
            r[1] += int(target >= 75)
    rates = [round(Fraction((2*s+1)*W,2*n+2)) for n,s in table]
    require(len(set(rates)) == 7, "invertible bin code")
    rows = []
    for prev in range(7):
        row = []
        for j, rate in enumerate(rates):
            n, s = counts[prev,j]
            row.append(round(Fraction(s*W+32*rate,n+32)))
        rows.append(row)
    return dict(rates=rates, conditioned=rows, pairs=sum(n for n,_ in table))


def build(source, out):
    require(digest(source) == SOURCE, "public csv")
    start = datetime(2010,1,1)
    cut = (datetime(2013,1,1)-start).days*24
    data = []
    with source.open(encoding="ascii",newline="") as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            now = datetime(*(int(row[k]) for k in ("year","month","day","hour")))
            require(now == start+timedelta(hours=i) and int(row["No"]) == i+1, "timestamp")
            x = None if row["pm2.5"] == "NaN" else int(row["pm2.5"])
            require(x is None or 0 <= x < EMPTY, "PM2.5")
            data.append(x)
    require(len(data) == 43824, "calendar")
    table = fit(data[:cut])
    out.mkdir()
    save(out/"public.json", encode(table))
    index = []
    old = {}
    batch = 0
    for d in range(730):
        day = (datetime(2013,1,1)+timedelta(days=d)).strftime("%Y%m%d")
        folder = out/day
        folder.mkdir()
        for i in range(10):
            j = cut+24*d+8+i
            x, y = data[j:j+2]
            key = int(day)*100+9+i
            code = 2 if x is None else 1+2*int(x>=75)
            views = {"input":QUESTION.pack(key,code,table["rates"][bucket(x)])}
            for a in (0,1):
                value = y if y is not None and (y>=75) == a else EMPTY
                views[str(a)] = PART.pack(b"PMR1" if a else b"PMR0",key,value)
            for suffix, buf in views.items():
                name = f"{i}.{suffix}"
                path = folder/name
                save(path,buf)
                path.chmod(0o400)
                record = sha256(buf).hexdigest()
                index.append([day,name,record])
                if day.endswith("15"):
                    old[f"b{batch:02}/{name}"] = record
        batch += int(day.endswith("15"))
    require(batch == 24 and len(old) == 720 and sha256(encode(old)).hexdigest()
            == "a262acf21b8d507a089b265a49873be8850d9143ecd821ef811e1a0387804f46", "prior panel")
    return dict(source=SOURCE, inputs=len(index), table=digest(out/"public.json"), training=table["pairs"],
                partitions_sha256=sha256(encode(index)).hexdigest(), panel_sha256=sha256(encode(old)).hexdigest())


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(build(*map(Path,sys.argv[1:]))))
