"""Stage-disjoint task calendar for a two-probe, external signed test. Never read results here."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_source import check,wire,digest

HERE=Path(__file__).resolve().parent
SALT="hepta-swe-72-zero-overlap-v1"
SUBMISSIONS="3b5e3135653d534791edc5746474e5a4c8a8492880e57f9104794da8821bd933"
QUESTIONS="3395bf1e0fdb001a6a1148663baac7f6b62e208881b3673d510b4de7fc2a5e23"


def source(name,pin):
    raw=(HERE/name).read_bytes()
    check(sha256(raw).hexdigest()==pin)
    return json.loads(raw)


def make():
    lite=source("reg72_frame.json",QUESTIONS)
    old=source("reg70_frame.json","04eb9a757bd98ffe1d7ee4166fe58b012b490e1e76166394c1fc846eee5750d0")
    def index(n,h):
        b=(HERE/n).read_bytes()
        check(b.endswith(b"\n") and sha256(b[:-1]).hexdigest()==h)
        return json.loads(b)
    previous=index("reg70_inventory.json","b0d174fb325f5a21ac275f96efa9958c4adbd20e4f0d0265263150c8e01c35fc")
    rows=index("reg72_inventory.json",SUBMISSIONS)
    check(len(rows)==84 and len(lite)==300)
    ids=set(lite)-set(old)
    names={p.split("/")[2] for p,h,n in previous}
    eligible=[i for i,(p,h,n) in enumerate(rows) if p.split("/")[2] not in names]
    check(len(ids)==207 and len(eligible)==59)
    ordered=sorted(ids,key=lambda v:(digest([SALT,"issue",v]),v))
    ranked=sorted(eligible,key=lambda i:(digest([SALT,"directory",rows[i][0]]),i))
    windows=[]
    for j,i in enumerate(ranked[:48]):
        questions=ordered[4*j:4*j+4]
        ticket=digest([SALT,j,rows[i][0],questions])
        windows.append(dict(batch=j//8,submission=i,questions=questions,ticket=ticket))
    check(len({v["ticket"] for v in windows})==len({rows[v["submission"]][1] for v in windows})==48)
    check(len({q for v in windows for q in v["questions"]})==192)
    return dict(issues=len(ids),directories=len(eligible),windows=windows)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(make()))
