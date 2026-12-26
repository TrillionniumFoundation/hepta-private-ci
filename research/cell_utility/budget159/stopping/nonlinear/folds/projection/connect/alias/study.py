"""Emit independently checkable integer proofs for the complete observed trial upper bounds."""
from pathlib import Path
import sys
from panel import HERE,fingerprint,panels,sha,write
from conflicts import graph,recheck,require
from exact import certificate,check


def make(row,constrained):
    mask,e,info = graph(*row,plurality=constrained)
    chosen,proof = certificate(mask,e)
    check(mask,e,chosen,proof)
    hits,full = recheck(*row,chosen,constrained)
    require(full==len(chosen))
    return dict(**info,full=full,attained=hits,kept=chosen,proof=proof)


def run(root,folder):
    names = ["PLAN.md","conflicts.py","panel.py","exact.py","study.py","../connect_eval.json"]
    out = dict(pins={f:sha(HERE/f) for f in names},cases=[])
    for d,h,i,row in panels(root,folder):
        a = make(row,False)
        b = make(row,True)
        require(a["full"]>=b["full"] and a["expected"]==b["attained"])
        out["cases"].append(dict(domain=d,depth=h,fold=i,inputs=list(map(fingerprint,row)),
                                 unrestricted=a,plurality=b))
        print(d,h,i,a["expected"],a["full"],b["full"],len(a["proof"]),len(b["proof"]),flush=True)
    write(root/"alias.json",out)


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
