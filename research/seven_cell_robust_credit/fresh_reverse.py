"""Cross-check primary arms by conditional backward recursion on the retained new tape."""
from collections import Counter
from fractions import Fraction as F
from functools import cache
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
import sys

from fresh_splice import COHORTS,LAWS,PAIRS,S,pin,proposal,protocol,setup,wire
from scale_audit import check


def solve(public,arm,law,independent,info):
    interface,_,actors,legal,argmax,gate,_,_,_ = info
    ctx = interface.ctx
    parent = actors["E6"]
    model = actors["Q46" if arm=="interval" else "E6"]
    table = independent if law=="independent" else interface.planning["OwnTableLaw"](parent,ctx)
    oracle = ctx.Oracle(public,table,parent.artifact["confusion"])
    audit = Counter()
    @cache
    def visit(blob):
        state = json.loads(blob)
        selected = model.predict(public,state)
        mask = legal(public,state)
        check(mask==ctx.legal(public,state))
        old = a = argmax(selected,mask)
        audit["full"] += 1
        if arm=="interval":
            n,d = float(selected["bank"][7]).as_integer_ratio()
            v,rem = divmod(n*S,d)
            a = gate(old,max(0,v-3),min(S,v+int(bool(rem))+3))
            audit["hia"] += 1
        check(0<=a<=5 and mask[a] and (old==a or old+a==9))
        if a==0:
            return {(F(),1):F(1)}
        out = Counter()
        if a>=4:
            p = F(float(oracle.posterior(state)))
            correct = p if a==5 else 1-p
            audit["submit"] += 1
            audit["edits"] += int(old!=a)
            audit["harmful"] += int(old!=a and correct<F(1,2))
            out[F(1),1] = correct
            out[F(-1),1] = 1-correct
        else:
            options = [(F(float(p)),c) for p,c in ctx.outcomes(public,state,a,oracle)]
            total = sum(p for p,_ in options)
            check(total>0 and abs(total-1)<F(1,10**9))
            for w,event in options:
                if not w:
                    continue
                after = ctx.successor(public,state,a,event)
                fee = F(float(after["charges"]-state["charges"]))
                check(after["tick"]==state["tick"]+1<=6)
                for (r,n),mass in visit(wire(after)).items():
                    out[r-fee,n+1] += mass*w/total
        check(sum(out.values())==1 and min(out.values())>=0)
        return {key:mass for key,mass in out.items() if mass}
    obj = visit(wire(ctx.initial(public)))
    visit.cache_clear()
    return obj,audit


def run(gen,root,lib,eval_root,dest,resources):
    info = setup(gen,root,lib,resources)
    seal,tape = (dest/"seal").read_bytes(),(dest/"entropy").read_bytes()
    receipt = json.loads((dest/"complete").read_bytes())
    check(seal==wire(protocol()) and pin(tape)==receipt["entropy"] and len(tape)==32*PAIRS)
    other = info[-3](eval_root,seal)
    totals = Counter()
    h = sha256()
    checked = 0
    for i in reversed(range(PAIRS)):
        rows = json.loads(gzip.decompress((dest/f"{i:04d}.gz").read_bytes()))
        for split,x in zip(COHORTS,rows,strict=True):
            task,sig = proposal(info[0],tape,split,i)
            check(x["public"]==pin(wire(task)) and x["signature"]==sig)
            for law in reversed(LAWS):
                for label in ("interval","E6"):
                    law_new,tally = solve(task,label,law,other,info)
                    law_old = {(F(r),k):F(p) for r,k,p in x["laws"][law][label]}
                    check(law_new==law_old)
                    if label=="interval":
                        previous = x["coverage"][law+"/interval"]
                        for field in ("submit","edits","harmful"):
                            check(tally[field]==previous.get(field,0))
                    totals.update(tally)
                    h.update(wire([i,split,law,label,[[str(r),n,str(p)] for (r,n),p in sorted(law_new.items())]]))
                    checked += 1
    info[-1]()
    return dict(checked=checked,actions=totals,trace=h.hexdigest(),seal=pin(seal),
                tape=pin(tape),source=pin(Path(__file__).read_bytes()))


if __name__=="__main__":
    files = []
    try:
        print(json.dumps(run(*map(Path,sys.argv[1:]),files),sort_keys=True,indent=2))
    finally:
        while files:
            os.close(files.pop())
