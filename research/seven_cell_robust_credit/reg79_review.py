"""Recompute all finite risks and compare exact native decisions in the Lite transcript."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from lineage_arithmetic import sealed_load
from lineage_source import check,digest,wire
from reg78_review import tasks

Q=1<<32
P=Q*3//4
BAD=2**64-1
HERE=Path(__file__).resolve().parent
PIN="be15598f68b6a0b02c74e260b88c584fc06de4184ebc975b0071db9ce4967d21"


def load(folder,handles):
    raw=(folder/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN and raw==(HERE/"reg79_native.json").read_bytes())
    functions={}
    for name,rec in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/rec["source"]).read_bytes()).hexdigest()==rec["source_sha256"])
        functions.update(sealed_load(folder/(name+".so"),rec,handles,{name:3}))
    return functions


def by_a(f,name,case):
    if name=="lappanel":
        r,v,w,z=(858993459,1717986918,2576980378,3435973837)
        ref=[[v,r,P],[w,v,z]]
    else:
        label=207 if name=="finitepanel" else None
        r,v,w,z=next(row["q32"] for row in case["cases"] if row["n"]==label)
        ref=[[r,v,P],[v,w,z]]
    for p,a,i in product((0,P-1,P,P+1,Q,BAD),(0,1,2,BAD),(0,1,2,3,BAD)):
        target=ref[a][i] if p==P and a<2 and i<3 else BAD
        check(f[name](p,a,i)==target)
    return ref


def choices(f,ref):
    chosen=[]
    for a,b,d in product((0,1),repeat=3):
        best=P
        def loss(x):
            return (x-Q*b)**2+(x-Q*d)**2
        for item in ref[a]:
            now=f["panelpick"](best,item,b+d)
            check(now==(item if loss(item)<loss(best) else best))
            best=now
        check(best==min([P,*ref[a]],key=loss))
        check(best==P or loss(best)<loss(P))
        chosen.append(best)
    return chosen


def risk(n,values):
    # Oracle knows K. Compute squared excess on all ordered A,B1,B2 strings.
    m=n-3
    den=n*(n-1)*(n-2)*m**2*Q**2
    nums=[]
    for k in range(n+1):
        v=0
        for i,bits in enumerate(product((0,1),repeat=3)):
            total=[n-k,k]
            paths=1
            for y in bits:
                paths*=total[y]
                total[y]-=1
            v+=paths*(values[i]*m-Q*total[1])**2
        nums.append(v)
    return [F(min(nums),den),F(max(nums),den)]


def certify(proof):
    tests=[]
    for sample in proof["cases"]:
        n=sample["n"]
        if n is None:
            continue
        r,v,w,z=sample["q32"]
        low,high=risk(n,[r,v,v,P,v,w,w,z])
        bot,top=map(F,sample["risk"])
        check(top-1/F(Q)<=low<=high<=bot+1/F(Q))
        tests.append([n,str(low),str(high)])
    return tests


def scores(rows,choices):
    scores={}
    for name,predict in choices.items():
        losses=[]
        kept=0
        for a,b,d,c in rows:
            p=predict[4*a+2*b+d]
            loss=(F(p,Q)-c)**2
            losses.append(loss)
            kept+=p==P
        by_batch=[sum(losses[i:i+8]) for i in range(0,len(losses),8)]
        scores[name]=dict(mean=str(sum(losses)/len(losses)),kept=kept,
                          omit=[str((sum(losses)-x)/40) for x in by_batch],
                          finite207=list(map(str,risk(207,predict))))
    return scores


def run(native):
    handles=[]
    f=load(native,handles)
    proof=json.loads((HERE/"reg79_finite.json").read_bytes())
    values={name:choices(f,by_a(f,name,proof)) for name in ("panelhead","finitepanel","lappanel")}
    values["laplace"]=[round(Q*F(1+a+b+d,5)) for a,b,d in product((0,1),repeat=3)]
    values["jeffreys"]=[Q*(1+2*(a+b+d))//8 for a,b,d in product((0,1),repeat=3)]
    values["laplace2"]=[Q*(1+a+b)//4 for a,b,d in product((0,1),repeat=3)]
    values["actual"]=[a*Q if a==b else P for a,b,d in product((0,1),repeat=3)]
    values["single"]=[Q//4 if b==0 else P for a,b,d in product((0,1),repeat=3)]
    check([i for i in range(8) if values["lappanel"][i]!=values["laplace"][i]]==[3])
    rows=list(tasks())
    check(digest(rows)=="5f1fbf24594344e37e50e2fb15161b18cd28bea8fe81827814bf739205833959")
    check(all(4*a+2*b+d!=3 for a,b,d,c in rows))
    result=scores(rows,values)
    check(result["lappanel"]["mean"]==result["laplace"]["mean"])
    return dict(cases=certify(proof),program=PIN,table=values,scores=result,proof=digest(proof),outcomes=digest(rows))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
