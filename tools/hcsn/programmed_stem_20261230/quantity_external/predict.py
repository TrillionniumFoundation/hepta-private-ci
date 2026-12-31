"""Text-only blind inference. Does not import the assessor or open source data."""
from collections import Counter
from pathlib import Path
from fractions import Fraction
import json,sys,os
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent)]
from protocol import lock,paths,sha,need,pack,display,ARMS,PRIMARY,put,BITS,verified
from rules import convert
from quantity_symbolic import Solver,SIZE


def run(work,task,questions):
    version=lock(work,task)
    need(type(questions) is list and all(type(q) is str for q in questions))
    sys.path[:0]=[str(work/"np"),str(D.parent/"quantity_fusion")]
    import fusion_exec as legacy
    bits=verified(work/"binding/symbolic.bin",BITS)
    solver=Solver(bits)
    direct=Solver()
    zero=Solver(bytes(SIZE))
    base=legacy.predict(work,questions)["answers"]
    out={arm:[] for arm in ARMS}
    old=base["entity_protected"]
    human=base["direct"]
    for q,p,b in zip(questions,old,human,strict=True):
        a=solver.answer(q)
        f=direct.answer(q)
        z=zero.answer(q)
        tx=solver.answer(convert(q))
        def add(first,last):return first if first is not None else last
        replies=(add(p,a),p,add(b,f),add(p,f),add(p,z),a,f,z,tx)
        for arm,item in zip(ARMS,replies,strict=True):
            need(item is None or (type(item) is str and str(Fraction(item))==item),"response")
            out[arm].append(item)
    need(all(len(x)==len(questions) for x in out.values()))
    meta=dict(task=task,plan=version,primary=PRIMARY,items=len(questions),
              field=sha(bits),questions=sha(pack(questions)),
              runs={arm:dict(digest=sha(pack(v)),issued=sum(x is not None for x in v)) for arm,v in out.items()})
    return out,meta


def batch(work,task,expected):
    _,area=paths(work,task)
    data=verified(area/"heldout.json",expected)
    qs=json.loads(data)
    need(data==pack(qs))
    dest=area/"first"
    need(not dest.exists())
    values,meta=run(work,task,qs)
    dest.mkdir(mode=0o700)
    for name,x in values.items():put(dest/(name+".json"),pack(x))
    put(dest/"SEALED.json",display(meta))
    return meta


if __name__=="__main__":
    _,w,task,expected=sys.argv
    print(display(batch(Path(w).resolve(),task,expected)).decode(),end="")
