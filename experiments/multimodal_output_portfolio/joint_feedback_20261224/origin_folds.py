"""Locked folds, nonlinear initial values and exact finite search under both criteria."""
from pathlib import Path
import numpy as np
import time

from origin_population import population,take,join,sample,require,PRICES,weights,read
from origin_surface import Calibration,Market,GRID,surface,net_quality,increment,U,V
from tree_policy import dump,digest

FILES=("CONDITIONAL_ORIGIN.md","origin_folds.py","origin_population.py","origin_surface.py",
       "origin_plans.py","origin-plans.json","origin-training.json","origin-source.json",
       "origin_eval.py","origin-first_lists.json","origin-dev.json","origin-dev_more.json",
       "lombard-lock.json","lombard-blind.json","lombard-trial.json")
LABELS=("first","linear","ridge","local","nearest","raw","paid","hold","full","mse","recursive","option","off")


def fit(a,w,b,part,fit_ids):
    members,sw=sample(part,fit_ids)
    batch=join(a,take(b,members))
    w=.5*np.r_[w,sw]
    data=batch.rows
    m=a.rows.x.mean(0)
    s=a.rows.x.std(0)
    enc=Calibration(data.x,data.y,w,m,s)
    state=enc.predict(data.x)
    price=Market(data.features,w)
    result=[surface(price,x[0],state,batch.scale,data.y) for x in batch.book]
    return enc, result


def forecasts(enc,cal,panel):
    raw=panel.rows
    s=panel.scale
    h=enc.predict(raw.x)
    m,b,x,r=(v.astype(np.float32) for v in (panel.start,panel.ols,raw.x,panel.mu))
    u=[x,(m+b*(x-r)).clip(0.,1.),enc.predict(raw.x,False),h,
       enc.nearest(raw.x)]
    # Preserve the original float32 reference subtraction before squaring in double.
    errors=[(z-raw.y.astype(np.float32)).astype(float) if j<2 else z-raw.y for j,z in enumerate(u)]
    control=[net_quality(raw.prior,(err**2/s)[:,None,:],raw.elapsed) for err in errors]
    rows=[]
    for j,(orig,bought) in enumerate(panel.book):
        def arm(a,par,off=False):
            order=a.off_order if off else a.order
            delta=increment(h,order,a.offset)
            x=h[:,None]+delta*par
            require(x.min()>=-1.e-12 and x.max()<=1.+1.e-12,"convex delivery")
            return net_quality(a.off_text if off else a.text,((x-raw.y[:,None])**2)/s,a.fee)
        opt=GRID[cal[j]["recursive"]]
        main=arm(orig,opt)
        fixed=np.stack([arm(orig,0.),arm(orig,1.),arm(orig,GRID[cal[j]["mse"]]),main,arm(orig,opt,True)])
        rows.append((orig.raw,bought.raw,fixed,arm(bought,opt),orig.pay,orig.send))
    return np.stack(control),rows


def evaluate(d,pred,ids,mass):
    market=Market(d.rows.features[ids],mass)
    control,terms=pred
    passive=list(market.value(control[:,ids]))
    def option(a,b,pay,send):
        receipts=[]
        for j,fee in enumerate(PRICES):
            yes=pay[ids,j]
            y=np.where(send[ids,j,None],b[ids],a[ids])
            y[:,2:]-=yes[:,None]*(fee/256.)
            receipts.append(market.scalar(y,yes))
        return float(V(np.mean(U(np.array(receipts),.45)),.45))
    rows=[]
    for raw,bought,active,extra,pay,send in terms:
        base,h,f,m,r,o=market.value(np.concatenate([raw[None,ids],active[:,ids]]))
        a=option(raw,bought,pay,send)
        v=option(active[3],extra,pay,send)
        rows.append(passive+[base,a,h,f,m,r,v,o])
    return np.array(rows)


def run():
    start=time.monotonic()
    dest=Path("conditional-origin.json")
    require(not dest.exists(),"fresh")
    sources={k:digest(k) for k in FILES}
    a,w,b,part,dev=population()
    groups=[None]*26
    fits=[]
    for k in range(6):
        members=[j for j in range(26) if j%5!=k]
        tests=[j for j in range(26) if j%5==k]
        enc,rec=fit(a,w,b,part,members)
        fits.append(dict(fold=k,train=len(members),validation=len(tests),models=rec))
        if k<5:
            idx,_=sample(part,tests)
            rank=np.full(len(b.rows.x),-1)
            rank[idx]=np.arange(len(idx))
            have=take(b,idx)
            pred=forecasts(enc,rec,have)
            for t in tests:
                panel=[]
                for speaker in part[t]:
                    q=[]
                    for block in speaker:
                        ids=rank[block]
                        require(ids.min()>=0 and groups[t] is None,"fold")
                        q.append(evaluate(have,pred,ids,np.full(len(ids),1./len(ids))))
                    panel.append(q)
                groups[t]=np.mean(panel,axis=0)
        print(k,[(x["recursive"],x["mse"])for x in rec],round(time.monotonic()-start,1),flush=True)
    cells=np.stack(groups)
    require(cells.shape==(26,4,3,13) and np.isfinite(cells).all(),"all groups")
    old=read("origin-first_lists.json")
    rows=cells.mean((0,1))
    gaps=[]
    def parity(z,ref):
        for j in range(3):
            m=5+8*j
            for u,v in ((0,ref["passive"][1]),(1,ref["passive"][2]),(5,ref["decline"][m]),(6,ref["optional"][m])):
                gaps.append(float(abs(z[j,u]-v)))
                if gaps[-1]>2.e-10:
                    print("component residual",j,u,gaps[-1],flush=True)
    parity(rows,old["prices"])
    pooled=cells.mean((1,2))
    change=pooled[:,10,None]-pooled
    shifts=dict(average=change.mean(0).tolist(),worst=change.min(0).tolist(),best=change.max(0).tolist(),
                wins=(change>1.e-12).sum(0).tolist(),losses=(change< -1.e-12).sum(0).tolist())
    panels={"lists":rows.tolist()}
    for key,(panel,ids) in dev.items():
        pred=forecasts(enc,rec,panel)
        z=evaluate(panel,pred,np.arange(len(ids)),weights(ids)[0])
        parity(z,read("origin-"+key+".json")["prices"])
        panels[key]=z.tolist()
    print("historical discrepancy",max(gaps),flush=True)
    require(max(gaps)<2.e-7 and all(digest(k)==v for k,v in sources.items()),"unchanged")
    dump(dest,dict(sources=sources,exploratory=True,groups=26,folds=fits,labels=LABELS,prices=panels,
              changes=shifts,views=cells.mean((0,2)).tolist(),max_error=max(gaps),
              seconds=time.monotonic()-start))
    for k,rows in panels.items():
        print(k,np.round(np.mean(rows,axis=0),5),flush=True)


if __name__=="__main__":
    run()
