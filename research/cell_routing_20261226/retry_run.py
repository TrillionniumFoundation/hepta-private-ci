"""Recompute the 35-step source combination from the same public features, in each scenario."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np
from threadpoolctl import threadpool_info

from certify_math import Q,columns,combine,integers,remap
from certify_run import PINS,certify
from dialogue_data import load
from dialogue_fit import inputs,digest
from prefix import HERE,require
from quadratic import N,RIDGE
from retry_wire import TRIALS,launch,staged
from vector_review import checked
from vector_solver import prepare

ENTROPY = "aeb172bec0ca5ac581adb025d4915f3925ea9786ac5f95a77a0b7fab97458c05"
LOCK = ("retry_wire.py","retry_run.py","NATIVE_RETRY_PLAN.md")


def trajectory(op,old,prior):
    require(op.base==121086 and op.maximum(64)==819812 and op.maximum(16)==206032,"budget")
    s = columns(op)
    pre = prepare(op.counts[0],"gaussian")
    transform = remap(s)
    r = op.counts[1].copy()
    w = np.zeros_like(r)
    p = pre(r)
    rho = r@p
    directions,products = [],[]
    for step in range(1,36):
        q,aq = op.product(p,16,False)
        directions.append(q)
        products.append(aq)
        top,bot = q@r,q@aq
        require(min(top,bot,rho)>0,"step")
        alpha = top/bot
        w = w+alpha*q
        r = r-alpha*aq
        z = pre(r)
        new = r@z
        p = z+(new/rho)*q
        rho = new
        if step==29:
            require(digest([w])[0]==old["digest"],"29 steps")
    require(op.usage==prior["streams"]["raw"]["charges"][:35],"35 numerical rounds")
    wt = combine(np.column_stack(directions),np.column_stack(products),op.counts[1],transform)
    wi = np.rint(wt*Q)
    require((int(op.counts[0,N])+RIDGE)*sum(map(abs,integers(wi)))<2**53,"exact terminal")
    row = dict(wi=wi)
    certify(op,[row],s)
    require(op.step==36 and op.total()==6540889,"terminal")
    row.pop("wi")
    row["integer_product"] = sha256(row.pop("product").astype("<i8").tobytes()).hexdigest()
    target = next(v for v in prior["methods"] if (v["return_type"],v["step"],v["mode"])==("raw",35,"source"))
    for k,v in row.items():
        if k!="integer_product":
            require(v==target[k],"earlier endpoint "+k)
    return row


def main(folder):
    require(all(q["num_threads"]==1 for q in threadpool_info()),"single thread")
    prior = checked("entropy1.json",ENTROPY)
    for name,h in prior["code"].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==h,"baseline source")
    tr = load(folder,"train",inputs()["train"])
    old = checked("quant1.json",PINS[0])["methods"]["16_raw_0"]
    out = dict(code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in LOCK},base=ENTROPY,
               cases=[],ns=[])
    with staged(tr) as (root,binary,sizes):
        out.update(binary=binary)
        require(binary==prior["binary"],"rebuild")
        for a,b in TRIALS:
            start = clock()
            case = launch(root,sizes,(a,b),lambda op:trajectory(op,old,prior))
            allowed = a+4*b<=11
            require(allowed==(case["candidate"] is not None),"decision")
            if allowed:
                if not out["cases"]:
                    out["reference"] = case["candidate"]
                require(out["reference"]==case["candidate"] and case["committed"]==962,"different weights")
            else:
                require(case["committed"]<962 and not case["events"][-1][-1],"abort")
            case["exact_match"] = True if case.pop("candidate") else None
            out["cases"].append(case)
            out["ns"].append(clock()-start)
            print(a,b,case["total"],case["extra"],case["exact_match"],file=sys.stderr,flush=True)
    print(json.dumps(out,indent=2,sort_keys=True))


if __name__=="__main__":
    main(Path(sys.argv[1]))
