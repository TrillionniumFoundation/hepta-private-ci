"""Evaluation host only. Fetch the preregistered result objects and verify Git blob identity."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote
from urllib.request import Request,urlopen

from lineage_source import check,digest,wire

HERE=Path(__file__).resolve().parent
BASE="https://raw.githubusercontent.com/SWE-bench/experiments/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/"


def inventory():
    raw=(HERE/"reg84_inventory.json").read_bytes()
    check(sha256(raw).hexdigest()=="16562364384eab87db84a88fd44b87241b59ab75ec591390bb2b8bb1908013af")
    return json.loads(raw)


def verify(blob,h,n):
    check(sha1(f"blob {n}\0".encode()+blob).hexdigest()==h and len(blob)==n)
    return sha256(blob).hexdigest()


def fetch(dest):
    dest.mkdir(exist_ok=True)
    def get(row):
        path,h,n=row
        check(re.fullmatch(r"evaluation/test/[A-Za-z0-9_.+-]+/results/results\.json",path))
        check(re.fullmatch(r"[0-9a-f]{40}",h) and 0<n<256000)
        target=dest/h
        if target.exists():
            return verify(target.read_bytes(),h,n)
        try:
            with urlopen(Request(BASE+quote(path),headers={"User-Agent":"HeptaResearchData"}),timeout=50) as r:
                blob=r.read(n+1)
            pin=verify(blob,h,n)
            with target.open("xb") as f:
                f.write(blob)
            return pin
        except OSError:
            return None
    unique={x[1]:x for x in inventory()}
    with ThreadPoolExecutor(4) as pool:
        pins=list(pool.map(get,unique.values()))
    return dict(files=len(unique),source=digest(pins),
                failed=[k for k,v in zip(unique,pins,strict=True) if v is None])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(fetch(Path(sys.argv[1]))))
