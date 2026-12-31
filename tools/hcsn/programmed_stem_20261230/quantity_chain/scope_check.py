"""Post-diagnostic repair. The original scope failure in HOLD.json remains immutable."""
from pathlib import Path
from collections import Counter
from itertools import product
import json,sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent)]
from hold import read,bare,MAIN,verified,sha,PANELS,pack,SEALED
from tests import OPS,cores,direct,sentence,put,F,boundaries
from quantity_chain import Chain
from quantity_chain.scope import Scoped,certify
from quantity_chain.page import need

def test(work,variant=Scoped):
    b,_=read(work)
    old,new=Chain(*b),variant(*b)
    record=json.loads(verified(D.parent/"quantity_bridge/SEALED.json",SEALED))
    baseline=json.loads(verified(D/"HOLD.json","0492a57b084804a939362b635bc898ca18ea088fd81732bdc2c1796584ddec76"))
    outcomes={}
    for group in PANELS:
        source=record["panels"][group]["runs"][MAIN]["digest"]
        before=json.loads(verified(work/"quantity_bridge"/group/(MAIN+".json"),source))
        queries,_=bare(work,group)
        vectors=[[],[]]
        for q,v in zip(queries,before,strict=True):
            for j,c in enumerate((old,new)):
                vectors[j].append(c.apply(q,v))
        need(sha(pack(vectors[0]))==baseline["panels"][group]["after"])
        outcomes[group]=dict(n=len(before),after=sha(pack(vectors[1])),
            changed_from_original_gate=sum(a!=b for a,b in zip(*vectors)),
            changed_from_pre_chain=sum(a!=b for a,b in zip(before,vectors[1])))
    stats=Counter()
    grouped=Counter()
    for k,s,x in cores():
        for acts in product(OPS,repeat=2):
            q=sentence(s,acts)
            correct=direct(x,acts)
            v,why,tree=new.prove(q)
            need(verify_or_empty(q,v,tree))
            put(stats,v,correct)
    for op,s,a in boundaries.probes():
        for suffix,v in [("的相反数",-a),("的两倍",2*a),("的倒数",1/a)]:
            need(new.answer(s+suffix)==str(v))
    first=Counter()
    for a,d in product(range(1,5),range(-2,3)):
        # Two known terms sum to 2a+5d. Unknown first term. Compare sequential follow-ups.
        total=2*a+5*d
        target=F(a+7*d)
        s=f"等差数列第2项与第5项的和为{total}，公差为{d}，求第8项"
        need(new.apply(s,str(target))==str(target))
        need(new.apply(s+"再除以0",str(target)) is None)
        need(new.apply(s+"的2倍的未知运算",str(target)) is None)
        for op in OPS:
            q=sentence(s,[op])
            answer=direct(target,[op])
            v,why,tree=new.prove(q)
            need(verify_or_empty(q,v,tree))
            put(first,old.answer(q),answer)
            put(grouped,v,answer)
    bypass="多项式 f(x)=x^2+7 除以 x-5，求余式随后变号"
    prior=new.cell.answer(bypass)
    need(prior=="32" and new.answer(bypass) is None and new.apply(bypass,prior)==prior)
    return dict(post_diagnostic=True,preexisting=outcomes,pairs=stats,development_repaired=60,
                original_gate_series=first,new_gate_series=grouped,plain_preserved=20,
                malformed_blocked=40,unknown_marker_passthrough_counterexample=True)

def verify_or_empty(q,v,tree):
    return (tree is None and v is None) or (v is not None and certify(q,tree)==v)

if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
