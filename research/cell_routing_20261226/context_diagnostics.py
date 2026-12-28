"""Finite held-out errors, extra-edge detection, and head score ties."""
from dataclasses import replace
from fractions import Fraction as F
import json
from math import comb

from context_reference import reference,scores
from context_tree import compile_tree,factors,generate,require


def diagnostic(v):
    errors={name:[] for name in ("group","permuted","rowwise")}
    missing=0
    missed={}
    for r in (1,64,256):
        missed[r]=dict(weak=0,wrong_covered=0,correct_uncovered=0,largest_abs=0.)
    for seed in range(24):
        pairs,tree,_,laws=generate(v,seed)
        held=[k for k in pairs if k not in tree]
        for name,law in laws.items():
            rows=tuple((*k,law[k]) for k in tree)
            a,b=factors(v,rows)
            errors[name].append(sum((a[i]^b[j])!=law[i,j] for i,j in held))
        law=laws["group"]
        rows=tuple((*k,law[k]) for k in tree)
        covered={x[-1] for x in rows}
        missing+=sum(law[k] not in covered for k in held)
        for steps,report in missed.items():
            f=replace(compile_tree(v,rows,False),lessons=rows*steps)
            code,state=reference(f,True)
            require(code==0,"fit")
            w,_=f.parse(state)
            for x in held:
                out=scores(w,v,v,*x)
                correct=max(range(v),key=out.__getitem__)==law[x]
                if law[x] in covered:
                    report["wrong_covered"]+=not correct
                else:
                    report["correct_uncovered"]+=correct
                    report["weak"]+=max(out)==min(out)
                    report["largest_abs"]=max(report["largest_abs"],max(map(abs,out)))
    n=(v-1)**2
    exact={}
    for name,counts in errors.items():
        detection={}
        for k in (1,2,4,8):
            hit=1-sum(F(comb(n-e,k),comb(n,k)) for e in counts)/len(counts)
            detection[k]=str(hit)
        exact[name]=dict(errors=counts,detect=detection)
    return dict(direct=exact,group_uncovered=missing,readout=missed)


if __name__=="__main__":
    print(json.dumps({v:diagnostic(v) for v in (4,8)},sort_keys=True,indent=2))
