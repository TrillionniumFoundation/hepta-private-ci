"""Independent projection by active sets and QR, plus direct checks of the matched comparison."""
from pathlib import Path
import json,sys
import numpy as np
from reg93_memory import rows,fit,encode,restore,score
from reg93_plan import EXTRA,ORIGINAL,plan
from lineage_source import check,digest,wire


def alternative(seed,material,parent,template):
    # Reconstruct initial B in catalog order and take a full QR of the transposed design.
    rng=np.random.default_rng(seed)
    rng.normal(size=parent.A.shape)
    x=encode([k for k,y,e in material],64)
    h=np.c_[np.tanh(x@parent.A+parent.a),np.ones(len(x))]
    q,r=np.linalg.qr(h.T,mode="reduced")
    check(np.allclose(q.T@q,np.eye(32),atol=1.e-12,rtol=0.))
    n=len(template.catalog)
    w=np.r_[rng.normal(0.,.03,(32,n)),np.zeros((1,n))]
    for j,label in enumerate(parent.catalog):
        other=template.catalog.index(label)
        w[:-1,other]=parent.B[:,j]
        w[-1,other]=parent.b[j]
    old=h@w
    want=old.copy()
    for i in range(24,32):
        y=template.catalog.index(material[i][1])
        offsets=sorted([old[i,j]+4 for j in range(n) if j!=y],reverse=True)
        # Each pooled mean competes with every prefix including the singleton.
        top=max((old[i,y]+sum(offsets[:k]))/(k+1) for k in range(n))
        for j in range(n):
            want[i,j]=top if j==y else min(old[i,j],top-4.)
        lam=old[i]-want[i]
        check(abs(sum(lam))<=1.e-11)
        for j in range(n):
            if j!=y:
                slack=want[i,y]-want[i,j]-4.
                check(lam[j]>=0 and slack>=-1.e-11 and abs(lam[j]*slack)<1.e-10)
    delta=q@np.linalg.solve(r.T,want-old)
    check(np.max(abs(h@delta-(want-old)))<1.e-8)
    check(np.max(abs((np.eye(33)-q@q.T)@delta))<1.e-8)
    weights=(w+delta).astype(np.float32)
    template.A=parent.A.copy()
    template.a=parent.a.copy()
    template.B=weights[:-1]
    template.b=weights[-1]
    check(float(np.max(abs(h@weights-want)))<=1.e-4)
    return template,float(np.linalg.norm(delta))


def main():
    run=json.loads(Path("reg93_run.json").read_bytes())
    audits=json.loads(Path("reg93_edits.json").read_bytes())
    check(run["plan"]==digest(plan()))
    check(run["methods"]==["recent","replay","thin","mix2","mix4","mix6","edit","exact"])
    hashes={}
    parts={}
    for key,seeds in (("original",ORIGINAL),("replication",EXTRA)):
        sample=run[key]
        results=sample["rows"]
        check([r["seed"] for r in results]==list(seeds))
        tally=np.array([r["values"] for r in results])
        check(tally.shape==(len(seeds),8,6))
        check(dict(zip(run["methods"],tally.sum(axis=0).tolist(),strict=True))==sample["profile"]["scores"])
        diff=tally[:,5,:2]-tally[:,0,:2]
        jack=[sum(x for i,x in enumerate(diff[:,0]) if i!=j) for j in range(len(seeds))]
        check(min(jack)==sample["profile"]["delete_one_min"] and min(diff[:,1])>=0)
        check(all(x>0 for x in jack) and sample["profile"]["passed"])
        for entry in results:
            seed=entry["seed"]
            data=rows(seed)[:32]
            group=sorted(data[:24])+sorted(data[24:])
            parent=restore(fit(group[:24],seed))
            ref=fit(sorted(group),seed,parent,steps=100)
            recent=fit(data[24:],seed,parent,ref.catalog)
            check(score(recent,group)==entry["values"][0])
            check(score(ref,group)==entry["values"][2])
            # Borrow the reference object's metadata for scoring only. Never publish this object.
            qr,change=alternative(seed,group,parent,ref)
            check(abs(change-audits[str(seed)]["change"])<=1.e-7)
            check(score(qr,group)==entry["values"][6])
            hashes[seed]=qr.parameters_digest()
        parts[key]=dict(min_gain=int(min(jack)),count=len(results),new=int(diff[:,1].min()))
    return dict(checks=parts,qr_parameters=digest(hashes),input=digest(run),reviewed=len(hashes))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
