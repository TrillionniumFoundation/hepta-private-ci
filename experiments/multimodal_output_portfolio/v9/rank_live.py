"""Single-request, incremental execution and budget-matched static policies."""
import rank as r
from rank import np,sys,Path,json,m,observe
from sparse import train_model,predict


def fit(data,event):
    if len(data)!=2:
        raise ValueError("supply train and development only")
    actor,d,full,banks=r.build(data,event)
    controllers={}
    for f,(t,z) in zip(r.FRACTIONS,banks,strict=True):
        table={}
        def save(i,obs,target):
            table[i]=train_model(obs,target,.12)
        r.schedule(actor,t,z,save)
        assert len(table)==20
        controllers[f]=table
    _,x,_,y,_=m.banks(data[:2],event)
    x=x[-1][:len(data[0][0])]
    im=x[:,4:104]
    offsets=(0.,0.,im,np.tile(im,(1,6)))
    text=train_model(x,y[0][:len(x)],.65)
    factors=[]
    for j in (1,2,3):
        center,scale,weight,bias=train_model(x,y[j][:len(x)]-offsets[j],.65)
        _,_,v=np.linalg.svd(((x-center)/scale)@weight,full_matrices=False)
        factors.append((weight@v.T,v,bias))
    return text,factors,controllers


def execute(model,x,frac):
    # All work charged here refers to dense linear MACs. No labels, futures or offline action table.
    if len(x)!=1:
        raise ValueError("single request only")
    text,factors,controllers=model
    ctr=controllers[frac]
    d=x.shape[1]
    rr,price,limit=r.menu(d,frac)
    z=(x-text[0])/text[1]
    q=predict(text,x)
    p=np.exp(3*(q-q.max()))
    p=p/p.sum()
    im=x[:,4:104]
    offsets=[0.,im,np.tile(im,(1,6))]
    current=[v[-1]+o for v,o in zip(factors,offsets,strict=True)]
    paid=d*4
    prior=np.zeros(3,int)
    node=0
    path=[]
    controls=0
    for iteration in range(5):
        path.append(node)
        for j,rank in enumerate(rr[node]):
            if rank==prior[j]:
                continue
            a,b,_=factors[j]
            begin=prior[j]
            assert begin<rank<=b.shape[0]
            charge=int((rank-begin)*(d+b.shape[1]))
            assert paid+charge<=limit
            current[j]=current[j]+(z@a[:,begin:rank])@b[begin:rank]
            paid+=charge
            prior[j]=rank
        assert paid==price[node]+controls
        outs=[p]+[np.rint(y.clip(0,1)*255)/255 for y in current]
        if iteration==4:
            break
        obs=observe(x,outs)
        size=ctr[node][2].size
        assert paid+size<=limit
        scores=predict(ctr[node],obs)[0]
        paid+=size
        controls+=size
        action=int(np.argmin(np.r_[0.,scores]))
        if action==0:
            break
        node=r.children(r.STATES[node])[action-1]
    return outs,node,paid,path


def optimal_pair(cost,mean,limit):
    """LP over request-blind rank assignments, at most two atoms are needed."""
    valid=np.flatnonzero(cost<=limit)
    if not len(valid):
        raise ValueError("infeasible")
    j=valid[mean[valid].argmin()]
    best=(float(mean[j]),int(j),int(j),0.)
    for lo in valid:
        for hi in np.flatnonzero(cost>limit):
            portion=(limit-cost[lo])/(cost[hi]-cost[lo])
            val=(1-portion)*mean[lo]+portion*mean[hi]
            if val<best[0]:
                best=float(val),int(lo),int(hi),float(portion)
    return best[1:]


def compare(actor,idx,cost,paid,moments,choices):
    dev=[np.flatnonzero(actor==j) for j in np.unique(actor[(actor>=48)&(actor<64)])]
    bydev=np.mean([moments[b].mean(0) for b in dev],0)
    blocks=[idx[actor[idx]==j] for j in np.unique(actor[idx])]
    bytest=np.array([moments[b].mean(0) for b in blocks])
    obs=np.array([moments[b,choices[b]].mean() for b in blocks])
    cap=float(paid[idx].mean())
    out=dict(budget=cap,after=float(np.log(obs.mean())/m.ETA))
    boot=np.random.default_rng(12243).integers(len(blocks),size=(9999,len(blocks)))
    for tag,curve in (("dev",bydev),("test_bound",bytest.mean(0))):
        i,j,p=optimal_pair(cost,curve,cap)
        alt=bytest[:,i]*(1-p)+bytest[:,j]*p
        used=float((1-p)*cost[i]+p*cost[j])
        assert used<=cap+1.e-8
        ce=float(np.log(alt.mean())/m.ETA)
        rec=dict(ce=ce,mac=used,policy=[i,j,p],delta=out["after"]-ce)
        if tag=="dev":
            diff=np.log(obs[boot].mean(1)/alt[boot].mean(1))/m.ETA
            rec["interval"]=np.quantile(diff,[.025,.975]).tolist()
        out[tag]=rec
    return out


def run(data,event=False):
    model=fit(data[:2],event)
    # No future/outcome or test actor IDs in the execution interface.
    observed=np.vstack([m.encode((q[1],q[3][:,:20],q[4][:,:5]),event)[-1] for q in data[2:]])
    live={}
    for f in r.FRACTIONS:
        outs=[execute(model,x[None,:],f) for x in observed]
        live[f]=([np.vstack([a[0][j] for a in outs]) for j in range(4)],
                 np.array([a[1] for a in outs]),np.array([a[2] for a in outs]),
                 m.sha(json.dumps([a[3] for a in outs]).encode()))
    # Score after every output has been obtained.
    actor,d,_,banks=r.build(data,event)
    _,_,_,y,w=m.banks(data,event)
    ix=np.flatnonzero(actor>=64)
    report={}
    for f,(tab,z) in zip(r.FRACTIONS,banks,strict=True):
        decoded,final,paid,digest=live[f]
        moment=m.costs([decoded]*3,[u[ix] for u in y],w)[0][:,0]
        choice=r.schedule(actor,tab,z)["feedback"]
        rr,cost,cap=r.menu(d,f)
        assert np.array_equal(choice[ix],final)
        assert np.all(paid<=cap)
        error=float(abs(moment-tab[ix,final]).max())
        assert error<1.e-10
        work=np.zeros(len(actor),int)
        work[ix]=paid
        groups=np.split(ix,[len(data[2][0])])
        report[str(f)]=dict(path_digest=digest,max_error=error,max_paid=int(paid.max()),cap=cap,
            matches=len(final),costs=[compare(actor,g,cost,work,tab,choice) for g in groups])
    return report


if __name__=="__main__":
    base,extra=map(Path,sys.argv[1:])
    data,_=m.load_cache(base)
    other,_=m.load_cache(base,extra)
    print(json.dumps({k:run(data+[other[2]],event) for k,event in [("ordinary",False),("event",True)]},
                     allow_nan=False))
