"""Predict from the two matrix fields and frozen bare questions, prior outputs only."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import sys,json,os
D=Path(__file__).resolve().parent
E=D.parent
sys.path.insert(0,str(E))
from quantity_math import Machine,image,edit,verify
from quantity_math.physical import read,sha,need
from quantity_math.field import OFFSET,ROUTE,TAGS

OLD_Q="09432b7f3d2305bd89393726b461ab7a693859ebedf54bc846bb9317ec0642f5"
OLD_P="85b4c0d54a0c425241a81edfe465ee4e5958541fa93ab98dddc1c3094edf0010"
OLD_SEAL="17d1565bcdd5a2dbace0a00c3f55e8404203339e1730c6e6d920b3937508c56c"
OLD_MAP="f59ee3a084a84f27a3b9b3ff40168329cf2f70f41729d547e9d0b90842da9ac2"
ARMS=("old","protected","math","parent","direct","expr","disabled","unchecked",
      "sign_open","sign_checked","priority_open","priority_checked")
MAIN="protected"

def pack(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
def display(v):return (json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
def checked(p,pin):
    need(p.is_file() and not p.is_symlink(),"path")
    body=p.read_bytes()
    need(sha(body)==pin,"digest")
    return body
def save(p,b):
    with p.open("xb") as f:
        os.fchmod(f.fileno(),0o400)
        f.write(b)
    need(p.read_bytes()==b,"write")

def lock():
    need(__debug__)
    b=(D/"PLAN.sha256").read_bytes()
    for line in b.decode().splitlines():
        h,k=line.split()
        checked(D/k,h)
    for line in (D/"DEPENDENCIES.sha256").read_text().splitlines():
        h,k=line.split()
        checked(D/k,h)
    return sha(b)

def mask(seed,keep):
    b=bytearray(seed)
    for j,tag in enumerate(TAGS):
        if tag not in keep:b[OFFSET+(j+1)*ROUTE.size-1]=0
    return bytes(b)

def one(qs,old,weights,out):
    need(len(qs)==len(old))
    p=weights["linked"]
    subject=Machine(p)
    earlier=Machine(weights["parent"])
    simple=Machine(None)
    disabled=Machine(mask(p,()))
    restricted=Machine(mask(p,("expr",)))
    badsign=Machine(edit(p,"-",8,1))
    badorder=Machine(edit(p,"*",1,10))
    states=Counter();programs=Counter();actions=Counter()
    results={c:[] for c in ARMS}
    for q,prev in zip(qs,old,strict=True):
        v,s,proof=subject.prove(q)
        if proof is not None:
            need(verify(q,proof)==v)
            programs[proof["frame"]]+=1
            if "extension" in proof["detail"]:actions[proof["detail"]["extension"]]+=1
            if proof["detail"].get("pivots"):actions["elimination"]+=1
        states[s]+=1
        row=(prev,prev if prev is not None else v,v,earlier.answer(q),simple.answer(q),
            restricted.answer(q),disabled.answer(q),subject.prove(q,False)[0],badsign.prove(q,False)[0],
            badsign.answer(q),badorder.prove(q,False)[0],badorder.answer(q))
        for k,r in zip(ARMS,row,strict=True):
            need(r is None or (type(r) is str and str(F(r))==r))
            results[k].append(r)
    need(results["parent"]==results["math"] and not any(results["disabled"]),"counterpart")
    out.mkdir(mode=0o700)
    hashes={}
    for k,v in results.items():
        b=pack(v);save(out/(k+".json"),b)
        hashes[k]=dict(digest=sha(b),issued=sum(a is not None for a in v),
                       difference_to_math=sum(r!=s for r,s in zip(results["math"],v)))
    return dict(n=len(qs),runs=hashes,status=states,route=programs,actions=actions)

def predict(w,holdout,out):
    plan=lock()
    metadata=json.loads(checked(D/"HOLDOUT.json",holdout))
    need(metadata["plan"]==plan)
    fields,identity=read(w)
    need(display(identity)==(D/"PHYSICAL.json").read_bytes())
    oldroot=w/"quantity_tal/panel"
    old=json.loads(checked(oldroot/"first/complete.json",OLD_P))
    queries=json.loads(checked(oldroot/"heldout.json",OLD_Q))
    generated=json.loads(checked(w/"quantity_math/private/queries.json",metadata["questions"]))
    need(len(generated)==metadata["n"] and len(queries)==1756)
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    reports=dict(plan=plan,holdout=holdout,prior=OLD_P,questions=OLD_Q,main=MAIN,
              synthetic=one(generated,[None]*len(generated),fields,out/"synthetic"),
              seen=one(queries,old,fields,out/"seen"))
    b=display(reports)
    save(out/"SEALED.json",b)
    return b

if __name__=="__main__":
    _,root,hold,out=sys.argv
    sys.stdout.buffer.write(predict(Path(root).resolve(),hold,Path(out).resolve()))
