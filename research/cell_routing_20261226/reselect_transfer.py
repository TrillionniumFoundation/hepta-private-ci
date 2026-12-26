"""Use one local process per public training source, then a receiver without the row path."""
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
from fourth_eval import verify
from fourth_solve import choose
from prefix import ACTIONS, DOMAINS, HERE, require
from reselect_frame import COLS, project, unpack
from reselect_gate import packet, select, selector

PROGRAMS = ("RESELECT_PLAN.md","reselect.hepta","reselect_reference.cc","reselect_gate.py",
            "reselect_transfer.py","reselect_frame.py","fourth_eval.py","fourth_frame.py",
            "fourth_solve.py","construct.py","compact.py","prefix.py","sources.json")


def original(pairs,cols):
    return [tuple(sorted((cols[i],cols[j]))) for i,j in pairs]


def compare(d,records,fn,output):
    old = check()[d]
    base = verify()[d]
    m = len(ACTIONS[d])
    cols = old["columns"]
    marginal = [Counter({k:v for k,v in h.items() if len(k)<2}) for h in records]
    before = marginal[0]+marginal[1]
    require(select(fn,packet(before,Counter()))==cols, "encoder")
    total = Counter()
    for h in records:
        total.update(h)
    require(total[()]==old["rows"], "count")
    report,timing,stored = {},{},{}
    for t in range(3):
        start = clock()
        updated = select(fn,packet(before,marginal[t] if t<2 else Counter()))
        ranked = clock()
        remaining = total.copy()
        remaining.subtract(records[t])
        require(min(remaining.values())>=0, "negative count")
        remaining = +remaining
        removed = clock()
        frozen = project(remaining,cols)
        narrow = project(remaining,updated)
        # Check that projecting before summing the remaining sources is identical.
        require(narrow == sum((project(h,updated) for j,h in enumerate(records) if j!=t),Counter()),
                "projection")
        del remaining
        projected = clock()
        a,fixed = choose(frozen,m)
        require(digest(fixed)==base["ablation"][str(t)]["rebuild"], "old basis")
        refit = clock()
        b,new = choose(narrow,m)
        done = clock()
        for label,p in (("old",fixed),("new",new)):
            stored.update({f"{t}_{label}_{j}":v for j,v in enumerate(p)})
        stored[f"{t}_cols"] = np.asarray(updated,dtype=np.uint8)
        oldnames,newnames = original(a,cols),original(b,updated)
        report[t] = dict(rows=narrow[()], changed=len(set(updated)-set(cols)),
                         stationary=sum(i==j for i,j in zip(updated[44:],cols[44:],strict=True)),
                         kept=len(set(oldnames)&set(newnames)),
                         same_place=sum(u==v for u,v in zip(oldnames,newnames,strict=True)),
                         mapped=sha256(bytes(updated)).hexdigest(),old=digest(fixed),new=digest(new))
        timing[t] = dict(rank=ranked-start,remove=removed-ranked,project_check=projected-removed,
                         old_solve=refit-projected,new_solve=done-refit)
    np.savez(output/(d+".npz"),**stored)
    return report,timing


def receive(d,tmp,output,*paths):
    stamp = {}
    with selector(*paths,stamp) as (fn,_):
        token = bytes.fromhex(identity(d,COLS))
        start = clock()
        records = [unpack((tmp/f"{t}.bin").read_bytes(),token,t,len(ACTIONS[d])) for t in range(3)]
        read = clock()-start
        outcomes,times = compare(d,records,fn,output)
        total = clock()-start
    print(json.dumps(dict(build=stamp,remove=outcomes,ns=dict(read=read,total=total,parts=times))))


def main(root,output,*paths):
    output.mkdir(exist_ok=False)
    doc = dict(code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in PROGRAMS})
    for d in DOMAINS:
        with TemporaryDirectory() as t:
            tmp = Path(t)
            start = clock()
            workers = [subprocess.Popen([sys.executable,"-B",str(HERE/"reselect_frame.py"),
                       str(root),d,str(i),str(tmp/f"{i}.bin")],stdout=subprocess.PIPE)
                       for i in range(3)]
            raw = [p.communicate()[0] for p in workers]
            require(all(p.returncode==0 for p in workers),"producers")
            elapsed = clock()-start
            meta = [json.loads(b) for b in raw]
            require(all((tmp/f"{i}.bin").stat().st_size==v["frame"]
                        for i,v in enumerate(meta)), "transport")
            cmd = [sys.executable,"-B",str(HERE/"reselect_transfer.py"),
                   "receive",d,t,str(output),*map(str,paths)]
            row = json.loads(subprocess.check_output(cmd))
            row["ns"]["producers"] = elapsed
            doc[d] = dict(frames=meta,**row)
    print(json.dumps(doc,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    if sys.argv[1]=="receive":
        receive(sys.argv[2],*(Path(v).resolve() for v in sys.argv[3:]))
    else:
        main(*(Path(v).resolve() for v in sys.argv[1:]))
