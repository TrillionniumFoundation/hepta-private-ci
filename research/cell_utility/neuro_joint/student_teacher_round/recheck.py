"""Audit all proposed integer edits from the full independent pathway evaluator."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from . import audit as a

HERE,v,check=a.HERE,a.v,a.check


def apply(start,edits,size,pairs):
    check(len(edits)==int(pairs)+1 and len(set(i for i,k in edits))==len(edits))
    result=start[:]
    for idx,shift in edits:
        check(0<=idx<64 and isinstance(shift,int) and 0<abs(shift)<=size)
        result[idx]+=shift
        check(-4095<=result[idx]<=4095)
    return result


def run(raw,packet):
    tick=(HERE/"polish.json").read_bytes()
    record=json.loads(tick)
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==z for k,z in record["files"].items()))
    search=a.read("search")
    check(a.read("verified")["source"]==record["files"]["search.json"])
    check(record["unit"]==search["unit"] and record["floor"]==search["floor"])
    check(record["start"] in [x["solution"] for x in search["trials"] if "solution" in x])
    laws=v.joint_laws(raw,packet)
    tested=[a.acceptance(laws,record["start"])]
    source=record["start"]["model"]["score"]
    for entry in record["candidates"]:
        trial=entry["solution"]
        check(apply(source,entry["edits"],entry["size"],entry["pairs"])==trial["model"]["score"])
        tested.append(a.acceptance(laws,trial))
    chosen=record["chosen"]
    check(chosen==trial and tested[-1]["tested"][-1])
    check(all(not row["tested"][-1] for row in tested[:-1]))
    model=chosen["model"]
    body=bytes.fromhex(record["packet"])
    check(body[:14]==bytes.fromhex(a.a.read("fit")["packet"])[:14])
    check(list(struct.unpack("<64h",body[14:]))==model["score"])
    check(model["step"]==1024)
    rho=Q(record["floor"],record["unit"])
    verified=v.audit(model,laws,record["audit"],rho)
    check(verified["first"]==verified["necessary"]==1649)
    copied={int(n):a.repeat(laws,model["score"],int(n),row[0]) for n,row in record["audit"]["rows"].items()}
    check(copied[1649]["hidden_hidden"]>v.R//4)
    return dict(source=sha256(tick).hexdigest(),cases=tested,grid=v.R,verified=verified,copied=copied,
                money={n:a.money(n) for n in (1649,1650,1653)})


if __name__=="__main__":
    print(json.dumps(run(*(Path(z).read_bytes() for z in sys.argv[1:3])),indent=2,sort_keys=True))
