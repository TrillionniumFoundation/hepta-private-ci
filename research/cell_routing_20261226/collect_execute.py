"""Replay all eighteen applied sets of decisions, without local or aggregate teacher access."""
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


async def run(plans,report):
    require(digest(plans)==report["decisions"] and len(plans)==18,"applied plans")
    train,held = streams()
    f = import_fixture()
    records = {}
    for name,seq in sorted(plans.items()):
        j,k = name.split("_",1)
        note = report["results"][j][k]
        require(len(seq)==512 and note["plan"]==digest(seq) and measure(seq,held)==note["counts"],
                "public scores")
        row = await verify_plans(f,train+held,seq,N)
        require(row==note["counts"][:3],"SDK")
        records[name] = row
        print(name,row,flush=True)
    return dict(observations=records,plans=digest(plans),report=digest(report))


if __name__=="__main__":
    docs = [json.loads(Path(v).read_bytes()) for v in sys.argv[1:3]]
    out = body(asyncio.run(run(*docs)))+b"\n"
    with Path(sys.argv[3]).open("xb") as f:
        f.write(out)
    print(len(out),sha256(out).hexdigest(),flush=True)
