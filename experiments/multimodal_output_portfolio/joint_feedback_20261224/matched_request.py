"""Cross the same 84 cases with six posted tariffs, with actual HIA but no Agentd."""
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import math
import numpy as np
import torch

from request_compile import model,prepare,sample,apply,read,digest,check,check_sources,FEES
from request_run import start,simulate
from request_score import text_mass,CAP,UNIT
from tree_policy import dump
from origin_surface import Market,U,V
from optional_motion import Price


def lottery(x):
    return float(V(np.mean(U(np.asarray(x),.45)),.45))


@torch.no_grad()
def run(folder,lib):
    receipt=read("request-evaluation.json")
    check_sources(receipt)
    old=folder/"live"/"private.json"
    check(digest(old)==receipt["live"]["simulation"]["prediction_hash"],"rotation")
    rotated=read(old)
    p,net,s=model(prepare(),sample())
    rows=read("origin-plans.json")
    rules,_=apply(rows,s,"plans")
    expected=[]
    for blind in (True,False):
        net.blind=blind
        q,z,phys=net.deliver(p,True,"on")
        y,_,c,qty=net.price(p,True,"on")
        h=net.path(p,qty,phys)
        expected.append((z[1],qty[1].numpy(),h[1].numpy(),c[1].numpy(),y[1].numpy()))
    w=np.full(84,1./84)
    r=Market(p.features[p.tree.groups[-1]].numpy(),w)
    y=np.stack([a[-1] for a in expected])
    price=Price(s,y[:,None],w,"recursive")
    data=[]
    error=dict(root=0.,quality=0.,levels=0.,terms=0.,cash=0.,book=0.,direct=0.)
    def note(k,d):
        error[k]=max(error[k],float(np.max(np.abs(d))))
    for j,f in enumerate(FEES):
        buy,send=rules[j]["optional"]
        pay,release=buy[5,s.g[2]],send[5,s.r[2]]
        used=pay&release
        val=np.empty((84,4))
        with ExitStack() as stack:
            host=start(stack,folder,lib,read("sense-build.json")["shared"])
            # Replace the posted fee calendar, never the six-price book.
            with patch("request_host.FEES",(f,)*6):
                log=simulate(host)
        check(sum(log["bought"])==int(pay.sum()) and sum(log["sent"])==int(used.sum()),"policy")
        for i,row in enumerate(host.results):
            check(row["fee"]==f and row["buy"]==pay[i] and row["sent"]==used[i],"exercise")
            if j==i%6:
                check(row==rotated[i],"original reply")
            z,q,h,cost,v=expected[int(used[i])]
            ix=p.tree.raw[-1][i]
            for t,k in enumerate(row["rows"]):
                m,delta,_=text_mass(k,p.command[ix,t].numpy().astype(float),
                                    p.labels[i].numpy().astype(float),z[ix,:t+1])
                note("terms",delta)
                note("book",k["units"]-q[i,t]*CAP)
                note("levels",k["levels"]-h[i,t])
                fee=(1.-k["remaining"]/UNIT+[0.,.25,.5,1.][t])/256.
                note("cash",fee-cost[i,t])
                loss=np.r_[-math.log(m),(k["levels"]-p.y[i].double().numpy())**2]/p.scale.numpy()
                val[i,t]=1.-loss.sum()/8.-max(loss)/2.-fee
                note("quality",val[i,t]-v[i,t])
        netvalue=val.copy()
        netvalue[pay,2:]-=f/256.
        forced=y[0]
        before=r.scalar(forced)
        disclosed=r.scalar(forced,pay)
        content=r.scalar(np.where(used[:,None],y[1],forced),pay)
        direct=r.scalar(netvalue,pay)
        def branch(k,amount=f,hide=False):
            b,u=rules[j][k]
            yes=b[5:6]
            active=np.zeros_like(u[5:6]) if hide else u[5:6]
            return float(price.reprice("gate",yes,active,price.choices(amount/256.))[0])
        after=branch("optional")
        note("root",np.array([before-branch("decline"),disclosed-branch("optional",0,True),
                             content-branch("optional",0)]))
        note("direct",direct-after)
        change=np.where(used[:,None],y[1],forced)-forced
        change[pay,2:]-=f/256.
        diff=change.mean(1)
        data.append(dict(fee=f,purchased=int(pay.sum()),released=int(used.sum()),
                         balance=log["retained"],forecast=log["prediction_hash"],
                         before=before,disclosed=disclosed,content=content,after=after,
                         static=branch("static"),always=branch("send"),realized=float(diff.mean()),
                         improved=int((diff>1.e-12).sum()),lost=int((diff< -1.e-12).sum())))
    check(error["cash"]==error["book"]==0. and max(error.values())<1.e-6 and
          error["root"]<1.e-11 and error["levels"]<1.e-12,"references")
    def aggregate(items):
        return {k:lottery([r[k]for r in items]) for k in
                ("before","disclosed","content","after","static","always")}
    files=("MATCHED_REQUEST.md","matched_request.py","request-evaluation.json","request_book.py",
           "request_host.py","request_score.py","origin_surface.py","optional_motion.py","late_eval.py")
    dest=Path("matched-request.json")
    check(not dest.exists(),"new proof")
    out=dict(sources={k:digest(k)for k in files},used_dev=True,simulator=True,records=84,
             full=aggregate(data),positive=aggregate(data[1:]),by_fee=data,errors=error)
    dump(dest,out)
    print(error)
    for item in data:
        print(item["fee"],item["purchased"],item["released"],item["after"]-item["before"])
    print(out["full"],out["positive"])


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]),sys.argv[2])
