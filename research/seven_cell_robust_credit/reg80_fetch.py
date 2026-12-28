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
    raw=(HERE/"reg80_frame.json").read_bytes()
    check(sha256(raw).hexdigest()=="461b7cbe6846a6783c20bc555c64c5d0032923e6b87781e627c516dc1e82beb3")
    return json.loads(raw)


def verify(blob,h,n):
    check(sha1(f"blob {n}\0".encode()+blob).hexdigest()==h and len(blob)==n)
    return sha256(blob).hexdigest()


def fetch(dest):
    dest.mkdir(exist_ok=True)
    def get(row):
        path,h,n=row
        check(re.fullmatch(r"evaluation/(multilingual|multimodal)/[A-Za-z0-9_.+-]+/(per_instance_details|results/results)\.json",path))
        check(re.fullmatch(r"[0-9a-f]{40}",h) and 0<n<40000)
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
    unique={x[1]:x for sub in inventory().values() for x in sub["submissions"]}
    with ThreadPoolExecutor(4) as pool:
        pins=list(pool.map(get,unique.values()))
    return dict(files=len(unique),source=digest(pins),
                failed=[k for k,v in zip(unique,pins,strict=True) if v is None])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(fetch(Path(sys.argv[1]))))
