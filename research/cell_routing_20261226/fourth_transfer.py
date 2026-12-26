"""Produce and reopen three local frames. Hold scoring until the receiver has exited."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

import numpy as np

from compact import identity
from construct_eval import check
from construct_fit import digest
from fourth_frame import decode
from fourth_solve import choose, frozen_readout
from prefix import ACTIONS, DOMAINS, HERE, require

PROGRAMS = ("OMITFEATURE_PLAN.md","fourth_transfer.py","fourth_frame.py","fourth_solve.py",
            "construct_lock.json","construct.py","compact.py","prefix.py","sources.json")


def receive(d,tmp,output):
    old = check()[d]
    m = len(ACTIONS[d])
    token = bytes.fromhex(identity(d,old["columns"]))
    t0 = clock()
    records = []
    for who in range(3):
        records.append(decode((tmp/f"{who}.bin").read_bytes(),token,who,m))
    total = sum(records,Counter())
    require(total[()] == old["rows"], "customer rows")
    opened = clock()-t0
    start = clock()
    full,params = choose(total,m)
    require(digest(params)==old["arms"]["greedy"]["digest"]["64"], "central 64")
    merged = clock()-start
    report = {}
    stored = {f"all_{j}":v for j,v in enumerate(params)}
    times = []
    for t in range(3):
        start = clock()
        other = total.copy()
        other.subtract(records[t])
        require(min(other.values()) >= 0, "negative subtraction")
        other = +other
        require(other == sum([r for i,r in enumerate(records) if i!=t],Counter()), "missing term")
        deduct = clock()-start
        start = clock()
        retained = frozen_readout(other,full,m)
        quick = clock()-start
        start = clock()
        now,params = choose(other,m)
        exact = clock()-start
        times.append(dict(subtract=deduct, fixed=quick, rebuild=exact))
        for kind,p in (("fixed",retained),("rebuild",params)):
            stored.update({f"{t}_{kind}_{j}":v for j,v in enumerate(p)})
        report[t] = dict(rows=other[()], retained=len(set(full)&set(now)),
                         same_place=sum(x==y for x,y in zip(full,now,strict=True)),
                         rebuild=digest(params),fixed=digest(retained))
    np.savez(output/(d+".npz"),**stored)
    print(json.dumps(dict(ablation=report,ns=dict(open_sum=opened,merge_fit=merged,remove=times))))


def main(root,output):
    output.mkdir(exist_ok=False)
    doc = dict(code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in PROGRAMS})
    for d in DOMAINS:
        with TemporaryDirectory() as t:
            tmp = Path(t)
            begin = clock()
            workers = [subprocess.Popen([sys.executable,"-B",str(HERE/"fourth_frame.py"),
                       str(root),d,str(i),str(tmp/f"{i}.bin")],stdout=subprocess.PIPE)
                       for i in range(3)]
            outputs = [p.communicate()[0] for p in workers]
            require(all(p.returncode==0 for p in workers),"producer")
            elapsed = clock()-begin
            meta = [json.loads(b) for b in outputs]
            require(all((tmp/f"{i}.bin").stat().st_size == v["frame"]
                        for i,v in enumerate(meta)), "transport")
            raw = subprocess.check_output([sys.executable,"-B",str(HERE/"fourth_transfer.py"),
                                           "receive",d,t,str(output)])
            row = json.loads(raw)
            row["ns"]["producers"] = elapsed
            doc[d] = dict(frames=meta,**row)
    print(json.dumps(doc,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    if sys.argv[1]=="receive":
        receive(sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4]))
    else:
        main(Path(sys.argv[1]),Path(sys.argv[2]))
