"""Use a fresh synthetic book for each request under each selected plan."""
import asyncio
from hashlib import sha256
from pathlib import Path
import sys

from ballot_audit import verify_plans
from open_decoder import body,require
from open_teacher import import_fixture
from three_learn import LABELS,MODES,N,main


async def execute(src,dest):
    items,plans,doc = main(src)
    f = import_fixture()
    receipts = {}
    for key in LABELS:
        v = plans[key]
        target = doc["methods"][key]
        p = await verify_plans(f,items,v["early"],0)
        require(p==target["training"][:3],"prequential")
        obj = dict(early=p)
        for k in MODES:
            r = await verify_plans(f,items,v[k],N)
            require(r==target[k]["overall"][:3],"execution")
            obj[k] = r
        receipts[key] = obj
        print(key,obj,flush=True)
    out = dict(plans=doc["plans"],source=doc["source"],records=receipts)
    data = body(out)+b"\n"
    with Path(dest).open("xb") as f:
        f.write(data)
    print(len(data),sha256(data).hexdigest(),flush=True)


if __name__=="__main__":
    asyncio.run(execute(*sys.argv[1:]))
