"""Re-run every distinct certified policy in the frozen SDK fixture."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys

from ballot_audit import verify_plans
from ballot_learn import measure
from open_decoder import body,require
from open_teacher import import_fixture
from three_panel import N,digest,streams


def entries(plans,report,held):
    require(digest({k:[v,v] for k,v in plans.items()})==report["plans"],"plan matrix")
    groups = {}
    for k,p in sorted(plans.items()):
        if k.startswith("kernel_"):
            note = report["results"][k]
        else:
            view,bits,phase = k.split("_",2)
            note = report["results"][view+"_"+bits][phase]
        require(len(p)==len(held)==512 and set(p)<=set("0123456789abcdef"),"bits")
        actions = ["".join(c for j,c in enumerate("ABCD") if int(u,16)>>j&1) for u in p]
        scores = measure(actions,held)
        require(scores==note["regular"]==note["strict"] and
                digest([actions,actions])==note["plans"],"independent total")
        entry = groups.setdefault(p,dict(actions=actions,ids=[],counts=scores))
        entry["ids"].append(k)
    require(len(groups)==31 and len(plans)==75,"distinct policies")
    return list(groups.values())


async def run(plans,report):
    train,held = streams()
    peer = import_fixture()
    records = {}
    for i,entry in enumerate(entries(plans,report,held)):
        seq = entry["actions"]
        out = await verify_plans(peer,train+held,seq,N)
        require(out==entry["counts"][:3],"SDK")
        records[digest(seq)] = dict(ids=entry["ids"],executed=out)
        print(i,entry["ids"][0],out,flush=True)
    return dict(entries=records,plans=report["plans"],audit=digest(report))


if __name__=="__main__":
    values = [json.loads(Path(k).read_bytes()) for k in sys.argv[1:3]]
    raw = body(asyncio.run(run(*values)))+b"\n"
    with Path(sys.argv[3]).open("xb") as f:
        f.write(raw)
    print(len(raw),sha256(raw).hexdigest(),flush=True)
