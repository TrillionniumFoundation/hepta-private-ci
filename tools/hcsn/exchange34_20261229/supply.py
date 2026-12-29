"""After protocol freeze, retain exactly the registered input columns. No model import."""
import argparse
import csv
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path

HERE = Path(__file__).resolve().parents[3]
SPEC = "58a32ada07a93941765a1de3fdb719d1f72ece1ea33bac1ddf8459b05c904518"


def require(v):
    if not v:
        raise ValueError("source mismatch")


def stamp(raw,key):
    s = raw.strip()
    if "/" in s and key=="tetuan":
        fmt = "%m/%d/%Y %H:%M:%S" if s.count(":")==2 else "%m/%d/%Y %H:%M"
        return datetime.strptime(s,fmt)
    return datetime.fromisoformat(s)


def select(src,dest,key,info):
    data = src.read_bytes()
    lines = data.decode("utf-8-sig","replace").splitlines()
    require(len(lines)==7932)
    records = csv.reader(lines,strict=True)
    columns = [x.strip() for x in next(records)]
    k = info["index"]
    require(len(columns)==info["columns"] and columns[0]==info["time"] and columns[k]==info["value"])
    clock = None
    out = bytearray(b"time,value\n")
    for i,row in enumerate(records):
        require(len(row)==len(columns))
        t = stamp(row[0],key)
        require(t.tzinfo is None and t.microsecond==0)
        require(clock is None or (t-clock).total_seconds()==600)
        clock = t
        value = row[k].strip()
        require(value.isascii() and isfinite(float(value)))
        out.extend((t.isoformat(" ")+","+value+"\n").encode("ascii"))
    require(i==7930)
    with dest.open("xb") as f:
        require(f.write(out)==len(out))
        f.flush()
        os.fsync(f.fileno())
    require(dest.read_bytes()==out)
    return dict(git_blob=info["sha"],lines=7932,rows=7931,decoded_excerpt_sha256=sha256(data).hexdigest(),
                projection_bytes=len(out),projection_sha256=sha256(out).hexdigest())


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--excerpt",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    args = cli.parse_args()
    os.umask(0o077)
    raw = (HERE/"research"/"hcsn_exchange34_20261229"/"SOURCES.json").read_bytes()
    require(sha256(raw).hexdigest()==SPEC)
    meta = json.loads(raw)
    args.out.mkdir(mode=0o700)
    report = {k:select(args.excerpt/(k+".csv"),args.out/(k+".csv"),k,v)
              for k,v in meta["tasks"].items()}
    print(json.dumps(dict(spec=SPEC,inputs=report),separators=(",",":"),sort_keys=True))


if __name__=="__main__":
    main()
