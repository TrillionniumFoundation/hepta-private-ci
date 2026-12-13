"""Repeated participant splits, a fixed clip eligibility rule, and stronger calibration controls."""
import panel,pilot
from pilot import np,hl,sys,Path,json,ETA,FEE
from scipy.special import softmax
from scipy.optimize import minimize
import hashlib


def partitions(root,count=24):
    ledger=[]
    names,total,base,audit=panel.responses(root,dedup=True,local_ledger=ledger)
    keys=sorted(set(r[0] for r in ledger))
    idx={k:i for i,k in enumerate(keys)}
    ix=np.array([idx[r[0]] for r in ledger])
    # Equivalently flatten a [clip,3,6] array with 18 entries per clip.
    coor=np.array([18*r[1]+6*r[2]+r[3] for r in ledger])
    yield names,base,audit
    for s in range(1,count):
        salt=("hepta-v10-panel-recheck-%d:"%s).encode()
        assignment=np.array([hashlib.sha256(salt+k.encode()).digest()[0]&1 for k in keys])
        code=assignment[ix]*total.size+coor
        z=np.bincount(code,minlength=2*total.size).reshape((2,*total.shape))
        assert np.array_equal(z.sum(0),total)
        yield names,z,audit


def scalar(test,score,eta):
    a=test[0]
    return float(hl.ce(np.mean([score[a==s].mean() for s in np.unique(a)]),eta))


def affine(dev,joint,tree):
    """Tune the target offset as well as the inverse temperature on dev data."""
    src,dst,_=tree
    label=np.arange(6)
    dst_6=dst[label,src]
    pilot_col=np.arange(6)[None,:]
    mass=pilot.aggregate(dev)[label[:,None],src[:,None],pilot_col,dst_6]
    p=pilot.posterior(joint)
    logs=np.log(p[label[:,None],src[:,None],pilot_col,dst_6])
    wrong=np.arange(6)[None,None,:]!=label[:,None,None]
    base=.5*wrong+FEE*(dst_6==2)[:,:,None]
    def objective(v):
        q=softmax(v[0]*logs+v[1]*wrong,axis=-1)
        loss=base+.5*hl.brier(q)
        return float(np.sum(mass*np.expm1(ETA*loss))/ETA)
    candidates=[minimize(objective,point,method="L-BFGS-B",bounds=((0.,4.),(-2.,2.)),
                         options={"ftol":1.e-13,"gtol":1.e-8}) for point in ([1.,0.],[.6,.5],[.3,-1.])]
    fit=min(candidates,key=lambda sol:sol.fun)
    beta,shift=fit.x
    bad=np.arange(6)[None,None,None,None,:]!=label[:,None,None,None,None]
    q=softmax(beta*np.log(p)+shift*bad,axis=-1)
    loss=.5*hl.brier(q)+.5*bad+np.array([0.,0.,FEE])[None,None,None,:,None]
    return (src,dst,loss),dict(beta=float(beta),shift=float(shift),dev_ce=float(hl.ce(fit.fun,ETA)))


def stress(groups):
    train,dev,test=groups
    j,prior,info=pilot.estimate(train,dev)
    neutral=pilot.policy(j,0.)
    risk=pilot.policy(j,ETA)
    no=pilot.policy(prior,ETA)
    temp,_=pilot.conditional_temperature(j,risk,dev,grid_size=513)
    aff,b=affine(dev,j,risk)
    hidden=(np.zeros(6,int),np.broadcast_to(no[1][:,:,0:1],no[1].shape),no[2])
    plans=dict(neutral=(neutral,None),ndu=(risk,None),only_report=(risk,neutral),
               hidden=(hidden,None),temperature=(temp,None),affine=(aff,None))
    out={}
    for tag,mask in (("all",np.ones(len(test[1]),bool)),("novel",np.isin(test[1],pilot.NEW))):
        data=tuple(x[mask] for x in test)
        table={name:pilot.payoff(plan,data,ETA,keep)[0] for name,(plan,keep) in plans.items()}
        nd={name:scalar(data,x,ETA) for name,x in table.items()}
        out[tag]={k:nd["ndu"]-nd[k] for k in nd if k!="ndu"}
        pair=hl.paired({"ndu":table["ndu"],"affine":table["affine"]},data[0],ETA,[("ndu","affine")])
        out[tag]["affine_delta"]=pair["pairs"]["ndu-affine"]
        out[tag]["n"]=len(data[0])
    return out,b


def run(root):
    records=[]
    for packed in partitions(root):
        data,coverage,audit=pilot.requests(root,preloaded=packed)
        row,b=stress(data)
        if not records:
            primary=dict(affine=b,all=row["all"]["affine_delta"],novel=row["novel"]["affine_delta"])
        records.append(row)
    out=dict(primary=primary,partitions=len(records))
    for pop in ("all","novel"):
        n=[r[pop]["n"] for r in records]
        out[pop]=dict(coverage=[min(n),max(n)])
        for k in ("neutral","only_report","hidden","temperature","affine"):
            x=np.asarray([r[pop][k] for r in records])
            out[pop][k]=dict(q=np.quantile(x,[0.,.25,.50,.75,1.]).tolist(),
                             wins=int((x<0).sum()),deltas=x.tolist())
    return out


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),allow_nan=False))
