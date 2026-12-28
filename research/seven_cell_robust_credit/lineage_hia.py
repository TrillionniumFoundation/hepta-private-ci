"""Check the update maps and C residuals through two locked, stateless Q10 HIA kernels."""
from collections import Counter
from hashlib import sha256
import json
from itertools import product
from pathlib import Path
from random import Random
import sys

from artifact_set import sealed_load
from lineage_rule import BASE,D,EMPTY,S,blocks,choose,cost,fit,inputs,output,predict,ratio,table,update
from lineage_source import GEN,SITES,check,digest,events,wire

INVALID=(1<<64)-1
MAX=36*2016*S*S


def load(folder):
    text=(folder/"manifest.json").read_bytes()
    check(sha256(text).hexdigest()=="5fbf4abab53b7b9bb5d74ab471c35b1a2191c215481a88ebb99204ae71fff743")
    here=Path(__file__).resolve().parent
    check((here/"lineage_native.json").read_bytes()==text)
    handles=[]
    f={}
    for name,item in json.loads(text)["artifacts"].items():
        check(sha256((here/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        f.update(sealed_load(folder/(name+".so"),item,handles,{name:3}))
    return handles,f["linratio"],f["linloss"]


def boundary(rate,loss):
    summary=Counter()
    for n in range(337):
        for a in range(n+1):
            for p in (0,1,511,512,1023,S,S+1):
                check(rate(a,n,p)==ratio(a,n,p))
                summary["ratio"]+=1
    for args in [(1,0,1025),(337,337,1),(0,0,1026),(0,INVALID,0),(INVALID,1,1)]:
        check(rate(*args)==INVALID)
        summary["ratio_reject"]+=1
    rng=Random(812317)
    for i in range(8192):
        a=rng.randint(0,MAX)
        b=rng.randint(0,a)
        d=i%73
        for args in ((a,b,d),(MAX,MAX,d),(MAX,0,d),(0,0,d)):
            check(loss(*args)==cost(*args))
            summary["loss"]+=1
    for args in [(MAX+1,0,0),(0,1,0),(1,0,73),(INVALID,INVALID,0),(1,INVALID,1)]:
        check(loss(*args)==INVALID)
        summary["loss_reject"]+=1
    return summary


def run(ab,c,pin,scores,folder):
    keep,r,k=load(folder)
    probe=boundary(r,k)
    check(sha256(pin.read_bytes()).hexdigest()=="756e0bd0184ee733b1f732fd6a4ec7bdfb5a0ea9f68606299ad2267b7e9c10c5")
    check(sha256(scores.read_bytes()).hexdigest()=="7f30161341df3da02d95f0a4d8a2fd29a959c6af218ad03764b7263db669bd85")
    lock=json.loads(pin.read_bytes())
    ref=json.loads(scores.read_bytes())
    tally=Counter()
    def rate(*args):
        result=r(*args)
        check(result==ratio(*args))
        tally["ratio"]+=1
        return result
    def loss(*args):
        result=k(*args)
        check(result==cost(*args))
        tally["loss"]+=1
        return result
    sums=Counter()
    for site in SITES:
        state=EMPTY
        previous=BASE
        for g in GEN:
            z=lock["track"][site][g-1]
            phases=events(ab,site,g,c)
            model=fit(phases["A"])
            groups=blocks(inputs(model,phases["B"],rate))
            trace=z["gepa"]
            for name,indices,costs in trace["trace"]:
                j=lock["names"].index(name)
                for i,v in zip(indices,costs,strict=True):
                    check(sum((p[j]-S*y)**2 for p,y in groups[i])==v)
                    tally["blocks"]+=1
            train,valid=table(trace,groups,lock["names"])
            current=update(state,previous,train,valid,trace,lock["names"],loss)
            check(wire(current)==wire(z["selection"]))
            if g==1:
                initial=train,valid
            for name,v in (("new",current["center"]),("previous",previous)):
                check(wire(choose(*initial,v,loss))==wire(z["retention"]["arms"][name]))
            state=current["state"]
            previous=current["center"]
            mapping={x:output(predict(model,x,rate),*x[2:],current["used"])
                     for x in product(range(24),range(2),range(2),range(2))}
            check({key:digest([item[key] for item in mapping.values()])
                   for key in z["maps"]}==z["maps"])
            shown=[]
            for i,day in enumerate(phases["C"]):
                for h,w,a,b,y in day:
                    row=mapping[h,w,a,b]
                    shown.append([i,h,w,a,b,row])
                    tally["cases"]+=1
                    for label,q in row.items():
                        sums[label]+=(q-D*y)**2
            check(digest(shown)==ref["site"][site][str(g)]["forecast"])
    check(dict(sums)==ref["all"]["all"]["loss"])
    return dict(boundary=probe,calls=tally,total=sums,program=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
