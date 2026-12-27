"""Independently execute the online predictions, then the frozen plans on both held panels."""
from hashlib import sha256
from pathlib import Path
import asyncio
import json
import sys

from ballot_audit import verify_plans
from ballot_inputs import digest
from ballot_learn import METHODS,RULES,start
from open_decoder import body,require
from open_teacher import import_fixture


async def verify(a,b,doc,out):
    items,plans,data = start(a,b,doc)
    f = import_fixture()
    all_runs = {}
    for rule in RULES:
        row = data["sources"][rule]
        group = plans[rule]
        pre = await verify_plans(f,items,group["prefix"],0)
        require(pre==row["prefix"][:3],"online")
        runs = dict(prefix=pre)
        for arm in METHODS:
            primary = group[arm]
            observed = [await verify_plans(f,items,primary[:78],64),
                        await verify_plans(f,items,primary[78:],142)]
            require(observed==[row["arms"][arm][k][:3] for k in ("probe","held")],"final")
            runs[arm] = observed
        print(rule,runs,flush=True)
        all_runs[rule] = runs
    receipt = body(dict(plans=digest(plans),records=all_runs,upstream=data["upstream"]))+b"\n"
    with Path(out).open("xb") as f:
        f.write(receipt)
    print(len(receipt),sha256(receipt).hexdigest(),flush=True)


if __name__=="__main__":
    asyncio.run(verify(*sys.argv[1:]))
