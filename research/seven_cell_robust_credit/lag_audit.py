"""Retrospective zero-leakage accounting for a change in the reported level."""
import base64
from fractions import Fraction as F
import json
from pathlib import Path
import struct
import sys
import zlib
from hashlib import sha256

from event_data import fixed,Q
from event_fit import Targets,ident
from lag_control import Kernels,Delay,tracks,all_costs
from lag_fit import counts,init,pins
from lag_score import compare
from lag_theory import check
from lag_grid_tensor import pin,solve
from offspring_core import data
from replay import read,same,HERE,digest


def shift(row,amount):
    return [v+amount for v in row]


def corrected(api,pred,calls,truth,b,n,scale,gate,offset):
    v=F(gate["v"])
    learner=Delay(v,scale)
    tracks={k:[shift(p,z) for p,z in zip(seq,offset,strict=True)] for k,seq in pred.items()}
    d,e=tracks["direct"],tracks["event"]
    constant,adaptive,half,seq=[],[],[],[]
    for i in range(b,n):
        w=learner.observe(truth[i])
        if i<n-4:
            seq.append(w)
            for result,coef in ((adaptive,w),(constant,v),(half,F(1,2))):
                result.append(shift(api.mix(pred["direct"][i],pred["event"][i],coef),offset[i]))
            learner.issue(d[i],e[i])
    same(learner.paid,n-b-4,"terminal")
    proof=check(d[b:],e[b:],truth[b:],v,scale,seq,adaptive)
    counts=dict(calls)
    cost=[u+v+2 for u,v in zip(counts["direct"],counts["event"],strict=True)]
    for k,r in [("adaptive",adaptive),("static",constant),("half",half)]:
        tracks[k]=[[0,0]]*b+r
        counts[k]=cost
    prices=all_costs(Targets(truth),scale,b,n,tracks,counts)
    same(prices["adaptive"]["loss"],proof["mean"],"exact level")
    prices["endpoint"]=prices[gate["endpoint"]]
    prices["gated"]=prices["adaptive" if gate["admitted"] else "endpoint"]
    return prices,proof,ident(list(map(str,seq)))


def grid_inputs(d,e,offset,y,b,n):
    target=Targets(y)
    pred,other,add,base=[],[],[],[]
    for t in range(b,n-4):
        for j,h in enumerate((1,4)):
            x=d[t][j]
            pred.append(x)
            other.append(e[t][j])
            add.append(offset[t])
            base.append(target.d*x-target.v[t+h])
    return [pred,other,target.d,base,add]


def exact_scalar(api,tensor):
    # Use the HIA export for every forecast, then exact Python scalar products.
    direct,memory,den,base,adds=tensor
    columns=list(zip(direct,memory,base,adds,strict=True))
    first,second=[],[]
    h=sha256()
    packed=struct.Struct("<"+"q"*len(columns))
    for u in range(4097):
        pred=[]
        delta=bias=0
        for x,y,e,a in columns:
            p=api.scalar(x,y,u)
            pred.append(p)
            q=p-x
            delta+=q*(den*q+2*e)
            bias+=q*a
        first.append(delta)
        second.append(delta+2*den*bias)
        h.update(packed.pack(*pred))
    return h.hexdigest(),first,second


def oracle(amounts,tensor,scale,scores,ref):
    d=tensor[2]
    n=len(tensor[0])//2
    calls=scores["adaptive"]["calls"]
    weight=amounts.index(min(amounts))
    loss=F(scores["direct"]["loss"])+F(d*amounts[weight],4*n*(d*Q)**2)/scale
    bill=loss+F(calls,200*n)
    if loss<0 or bill>F(scores["static"]["bill"]):
        raise ValueError("selection")
    same(F(scores["event"]["loss"])-F(scores["direct"]["loss"]),
         F(d*amounts[-1],4*n*(d*Q)**2)/scale,"event reconstruction")
    return dict(grid=weight,free=str(loss),paid=str(bill),
                beats_free=loss<F(scores["endpoint"]["loss"]),
                beats_paid=bill<F(scores["endpoint"]["bill"]),
                beats_with_charge=bill+F(1,100)<F(ref["endpoint"]["bill"]))


def research(image,extension,root,work):
    init()
    lock=read("lag_lock.json")
    prior=read("lag_score.json")
    same(lock["code"],pins(),"unchanged programs")
    same(prior["lock"],digest(HERE/"lag_lock.json"),"held-out")
    api=Kernels(image,extension)
    records=[]
    sources={}
    for name,r in lock["inputs"].items():
        p=work/(name+".json")
        same(digest(p),r["base"],"parameters")
        base=json.loads(p.read_bytes())
        x,y,info=data(root,name,"test")
        scale=F(base["scale"])
        pred,calls=tracks(api,x,info,base)
        b,n=info["b"],info["n"]
        offset=[fixed(v.numerator*Q,v.denominator)-u for v,u in zip(y,x,strict=True)]
        same(sum(a!=0 for a in offset),info["clipped"],"signed shifts")
        scores,proof,trajectory=corrected(api,pred,calls,y,b,n,scale,r["gate"],offset)
        orig=prior["sources"][name]
        if not any(offset):
            same(orig["scores"],scores,"untouched source")
            same(orig["trajectory"],trajectory,"untouched weights")
        tensor=grid_inputs(pred["direct"],pred["event"],offset,y,b,n)
        records.append(tensor)
        sources[name]=dict(scores=scores,proof=proof,scale=str(scale),trajectory=trajectory,
                         active=sum(z!=0 for z in offset[b:n-4]),maximum=max(map(abs,offset)),
                         delta=str(F(scores["adaptive"]["bill"])-F(orig["scores"]["adaptive"]["bill"])))
    return api,records,sources,prior


def make_script(records,path):
    packed=base64.b64encode(zlib.compress(json.dumps(records,separators=(",",":")).encode(),9)).decode()
    script="import base64,json,zlib\nDATA=json.loads(zlib.decompress(base64.b64decode('"+packed+"')))\n"
    script+=(HERE/"lag_grid_tensor.py").read_text()
    if len(script.encode())>256*1024:
        raise ValueError("size")
    with path.open("x") as f:
        f.write(script)
    return digest(path)


def run(script,image,extension,root,work):
    api,records,sources,prior=research(image,extension,root,work)
    code=make_script(records,script)
    print("prepared",len(records),script.stat().st_size,code,flush=True,file=sys.stderr)
    checks=[]
    for (name,s),row in zip(sources.items(),records,strict=True):
        h,u,w=solve(row,False)
        same(exact_scalar(api,row),(h,u,w),"complete HIA grid")
        checks.append([h,pin([u,w]),u.index(min(u)),w.index(min(w))])
        before=prior["sources"][name]["scores"]
        s["original"]=oracle(u,row,F(s["scale"]),before,before)
        s["shifted"]=oracle(w,row,F(s["scale"]),s["scores"],before)
        print(name,flush=True,file=sys.stderr)
    results=dict(checks=checks,forecasts=4097*sum(len(x[0]) for x in records),costs=2*4097*len(records))
    return dict(code={k:digest(HERE/k) for k in ("LAG_AUDIT_PLAN.md","lag_audit.py","lag_grid_tensor.py",
                "lag_lock.json","lag_score.json")},calls=counts(api),result=results,source=code,
                sources=sources,paid=compare(sources,"adaptive","bill"),
                gated=compare(sources,"gated","bill"))


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).resolve() for v in sys.argv[1:])),indent=2,sort_keys=True))
