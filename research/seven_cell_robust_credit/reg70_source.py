"""Fixed, public submission inventory. Download results only. Do not import repository code."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote
from urllib.request import Request,urlopen
from lineage_source import check,digest,wire

ROOT=Path(__file__).resolve().parent
REV="40f164d5b8f1d249bf95a6df8b74b577fd8e519d"
PINS="b0d174fb325f5a21ac275f96efa9958c4adbd20e4f0d0265263150c8e01c35fc"
FRAME="04eb9a757bd98ffe1d7ee4166fe58b012b490e1e76166394c1fc846eee5750d0"


def inputs():
    a=(ROOT/"reg70_inventory.json").read_bytes()
    b=(ROOT/"reg70_frame.json").read_bytes()
    check(a.endswith(b"\n") and sha256(a[:-1]).hexdigest()==PINS)
    check(sha256(b).hexdigest()==FRAME)
    rows=json.loads(a)
    frame=json.loads(b)
    check(len(set(frame))==len(frame)==500)
    check(len(set(x for x,h,n in rows))==len(rows)==135 and rows==sorted(rows))
    for path,h,n in rows:
        check(re.fullmatch(r"evaluation/verified/[A-Za-z0-9_.+-]+/results/results\.json",path))
        check(0<n<=50093 and len(h)==40)
    return rows,frame


def verify(raw,h,n):
    check(len(raw)==n)
    check(sha1(f"blob {n}\0".encode()+raw).hexdigest()==h)
    return sha256(raw).hexdigest()


def fetch(folder,workers):
    inventory,_=inputs()
    folder.mkdir(exist_ok=True)
    def get(row):
        path,h,n=row
        place=folder/h
        if place.exists():
            return verify(place.read_bytes(),h,n)
        url="https://raw.githubusercontent.com/SWE-bench/experiments/"+REV+"/"+quote(path)
        try:
            req=Request(url,headers={"User-Agent":"HeptaVerifiedForecast/1.0"})
            with urlopen(req,timeout=45) as r:
                raw=r.read(n+1)
            verify(raw,h,n)
            with place.open("xb") as f:
                f.write(raw)
            return verify(raw,h,n)
        except OSError:
            return None
    # Multiple paths can refer to the same immutable blob.
    unique=list({h:row for row in inventory for h in [row[1]]}.values())
    check(1<=workers<=6)
    with ThreadPoolExecutor(workers) as pool:
        hashes=list(pool.map(get,unique))
    return dict(total=len(unique),failed=[x[1] for x,v in zip(unique,hashes,strict=True) if v is None],
                digest=digest(hashes))


def records(folder):
    rows,frame=inputs()
    streams=[]
    skipped=[]
    sources=[]
    for index,(path,h,n) in enumerate(rows):
        raw=(folder/h).read_bytes()
        sources.append(verify(raw,h,n))
        item=json.loads(raw)
        y=item.get("resolved") if isinstance(item,dict) else None
        if type(y) is not list:
            skipped.append([index,"no_id_list"])
            continue
        if not all(type(v) is str for v in y) or len(y)!=len(set(y)) or set(y)-set(frame):
            skipped.append([index,"inconsistent_ids"])
            continue
        yes=set(y)
        streams.append((index,[int(v in yes) for v in frame]))
    check(streams and len(skipped)+len(streams)==135)
    return streams,dict(source=digest(sources),bits=digest(streams),skipped=skipped)


if __name__=="__main__":
    folder=Path(sys.argv[2])
    if sys.argv[1]=="fetch":
        result=fetch(folder,int(sys.argv[3]))
    else:
        check(sys.argv[1]=="validate")
        data,meta=records(folder)
        result=dict(meta=meta,count=len(data),distinct=len(set(tuple(b) for i,b in data)))
    sys.stdout.buffer.write(wire(result))
