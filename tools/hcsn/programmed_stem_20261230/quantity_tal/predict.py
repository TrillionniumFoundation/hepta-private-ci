"""Run the ten predeclared arms on the bare text sequence only. No importing the source reader."""
from fractions import Fraction as F
from pathlib import Path
from collections import Counter
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import (E,MAIN,ARMS,LAYER,PAGE,BRIDGE,BITS,sha,need,lock,fields,
                   paths,pack,display,put,verified)
from quantity_symbolic import Solver
from quantity_bridge import Cell
from quantity_chain import Chain
from quantity_chain.scope import Complete,certify
from quantity_chain.tests import direct_text

def add(first,second):return second if first is None else first

def quantify(w,qs):
    sys.path[:0]=[str(w/"np"),str(E/"quantity_fusion")]
    import fusion_exec
    sym,b,p=fields(w)
    old,plain=Solver(sym),Solver()
    model,direct=Cell(sym,b),Cell(None,None)
    base=Chain(sym,b,p)
    updated=Complete(sym,b,p)
    mute=Complete(sym,b,bytes(len(p)))
    counters=Counter()
    failures=Counter()
    answers={key:[] for key in ARMS}
    def inherited(batch):
        if not batch:return []
        try:
            return fusion_exec.predict(w,batch)["answers"]["entity_protected"]
        except (ArithmeticError,ValueError,TypeError,IndexError,RecursionError,KeyError) as issue:
            if str(issue) in ("reference","combined image","algebra image","physical digit plane","unequal direct policy"):raise
            if len(batch)==1:
                failures["legacy"]+=1
                need(failures["legacy"]<=8,"persistent runtime failure")
                return [None]
            half=len(batch)//2
            return inherited(batch[:half])+inherited(batch[half:])
    if qs:
        prior=inherited(qs)
        for q,v in zip(qs,prior,strict=True):
            try:u,f=old.answer(q),plain.answer(q)
            except (ArithmeticError,ValueError,TypeError,IndexError,RecursionError,KeyError):
                failures["symbolic"]+=1
                u=f=None
            guard,rule=model.answer(q),direct.answer(q)
            s=add(v,u)
            parent=add(s,guard)
            formula=add(add(v,f),rule)
            need(formula==parent and guard==rule,"formula mismatch")
            value,status,proof=updated.prove(q)
            counters[status]+=1
            if value is not None:need(certify(q,proof)==value)
            combined=updated.apply(q,parent)
            need(combined==(parent if status=="outside" else value))
            # Independent simple postfix formula, original grammar only.
            control=direct_text(q)
            reference=parent if base.prove(q)[1]=="outside" else control
            need(reference==base.apply(q,parent),"initial/direct mismatch")
            item=(combined,v,s,parent,guard,value,base.apply(q,parent),
                  mute.apply(q,parent),reference,formula)
            for k,z in zip(ARMS,item,strict=True):
                need(z is None or (type(z) is str and str(F(z))==z))
                answers[k].append(z)
    return answers,counters,failures

def predict(w,digest):
    version=lock(w)
    _,area=paths(w)
    doc=verified(area/"heldout.json",digest)
    qs=json.loads(doc)
    need(pack(qs)==doc and type(qs) is list and all(type(q) is str for q in qs))
    out=area/"first"
    need(not out.exists())
    predictions,status,failures=quantify(w,qs)
    out.mkdir(mode=0o700)
    d=dict(plan=version,questions=digest,n=len(qs),primary=MAIN,readout=LAYER,
           pages=[BITS,BRIDGE,PAGE],status=status,exceptions=failures,runs={})
    for arm,seq in predictions.items():
        need(len(seq)==len(qs))
        b=pack(seq)
        d["runs"][arm]=dict(issued=sum(x is not None for x in seq),digest=sha(b))
        put(out/(arm+".json"),b)
    put(out/"SEALED.json",display(d))
    return d

if __name__=="__main__":
    _,work,digest=sys.argv
    sys.stdout.buffer.write(display(predict(Path(work).resolve(),digest)))
