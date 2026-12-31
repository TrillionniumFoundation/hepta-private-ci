"""Retest the full endpoint vocabulary, with the earlier gate retained as a control."""
from pathlib import Path
import sys,json
from collections import Counter
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent)]
from scope_check import test,verify_or_empty
from hold import read
from tests import F,OPS,put,product,direct,sentence
from quantity_chain.scope import Complete,Scoped
from quantity_chain.page import need

def forms():
    for a,d in product([1,4],[-2,0,2]):
        prefix=f"等差数列第2项与第5项的和为{2*a+5*d}，"
        yield "first",prefix+f"公差为{d}，求首项",F(a)
        yield "difference",prefix+f"首项为{a}，求公差",F(d)
    for a,d in product([1,4],[-2,1,2]):
        yield "ratio",f"等比数列第1项与第2项之和为{a*(1+d)}，首项为{a}，求公比",F(d)

def run(work):
    old=Scoped(*read(work)[0])
    new=Complete(*read(work)[0])
    tally={}
    for name,key in (("ordinal_only",old),("all_terms",new)):
        per={}
        for group,q,x in forms():
            for op in OPS:
                text=sentence(q,[op])
                v,_,tree=key.prove(text)
                need(verify_or_empty(text,v,tree))
                put(per.setdefault(group,Counter()),v,direct(x,[op]))
        tally[name]=per
    return dict(extended=tally,regression=test(work,Complete))

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
