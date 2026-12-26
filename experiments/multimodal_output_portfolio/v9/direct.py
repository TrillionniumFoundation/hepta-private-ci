"""Direct joint exponential-utility optimization over aligned output predictions."""
from media import np,json,Path,sys,ETA,FEE,PLANS
import media as m
import timing
from masks import restricted
from stack import fit
from unittest.mock import patch

AGE = np.array([[2 if k==b else 1 if k==a else 0 for k in range(1,5)] for a,b in PLANS])
FEES = np.array([FEE*sum(j>0 for j in r) for r in PLANS])
INDICES = 4*AGE+np.arange(4)


def objective(w,gram,prior):
    """Exact gradient on the convex hull before media rounding; joint loss is nonconvex."""
    gw = np.einsum("dnij,dj->dni",gram,w)
    e = np.einsum("dni,di->dn",gw,w)
    q = np.exp(-e[INDICES])  # plan, head, request
    joint = q.prod(axis=1)
    loss = 1-.15*q.sum(axis=1)-.4*joint+FEES[:,None]
    weighted = prior*np.exp(ETA*loss)
    z = weighted.sum()
    u = weighted[:,None,:]/z*(.15*q+.4*joint[:,None,:])
    pooled = np.zeros_like(e)
    np.add.at(pooled, INDICES, u)
    grad = 2*np.einsum("dn,dni->di",pooled,gw)
    return np.log(z)/ETA,grad


def project(x):
    ordered = -np.sort(-x,axis=1)
    bias = (ordered.cumsum(1)-1.)/np.arange(1,x.shape[1]+1)
    idx = (ordered>bias).sum(1)-1
    return np.maximum(0.,x-bias[np.arange(len(x)),idx,None])


def minimize(w,gram,prior,max_iter=120):
    f,g = objective(w,gram,prior)
    history = [float(f)]
    step = 8.
    for _ in range(max_iter):
        d = project(w-step*g)-w
        linear = (g*d).sum()
        if linear >= -1.e-13:
            break
        t = 1.
        while t>=1.e-10:
            new = w+t*d
            value,grad = objective(new,gram,prior)
            if value <= f+.001*t*linear:
                break
            t *= .5
        else:
            raise ArithmeticError("line search")
        dx = new-w
        step = float(np.clip((dx*dx).sum()/max(1.e-15,(dx*(grad-g)).sum()),.05,1.e4))
        w,f,g = new,value,grad
        history.append(float(f))
    assert np.allclose(w.sum(1),1.) and w.min()>=-1.e-12 and max(np.diff(history),default=0.)<=0
    gap = float(((w*g).sum(1)-g.min(1)).sum())
    return w,dict(start=history[0],end=history[-1],iterations=len(history)-1,
                  stationarity=gap,trace=history[::10])


def experiment(data,directory):
    directory.mkdir(mode=0o700,exist_ok=False)
    banks = []
    for event in (False,True):
        for mask in range(1,16):
            with patch.object(m,"encode",restricted(mask)):
                a,x,p,y,s = m.banks(data,event)
            banks.append([[z.astype(np.float32) for z in row] for row in p])
    train = np.flatnonzero(a<48)
    tensors,grams,seed = [],[],[]
    for t in range(3):
        for j in range(4):
            raw = np.stack([p[t][j] for p in banks])
            tensors.append(raw)
            residual = (raw[:,train].astype(float)-y[j][train]).transpose(1,0,2)
            grams.append((residual@residual.transpose(0,2,1))*(.5 if j==0 else 1/(s[j]*raw.shape[2])))
            seed.append(residual.transpose(1,0,2).reshape(len(banks),-1))
    grams = np.stack(grams)
    def read(w):
        pred=[[],[],[]]
        for d,raw in enumerate(tensors):
            z=np.einsum("i,ijk->jk",w[d],raw[:w.shape[1]],dtype=float)
            if d%4:
                z=np.rint(z*255)/255
            else:
                z/=z.sum(1,keepdims=True)
            pred[d//4].append(z)
        table,_,_=m.costs(pred,y,s)
        decisions,_,test,first,_=timing.policies(a,x,pred,table)
        # The training prior for the next update may use only fitting actors.
        # Refit for those actors with first=text; no dev-selected first action enters.
        group=[m.PLANS.index((1,k)) for k in range(1,5)]
        z=timing.design(x,pred,2,1)
        choice=np.zeros(len(train),int)
        for part in range(4):
            ev = np.flatnonzero(a[train]%4==part)
            tr = train[a[train]%4!=part]
            delta=table[:,group]-table[:,group[:1]]
            q=m.ridge(z,delta,tr,train[ev],.12)
            choice[ev]=np.asarray(group)[q.argmin(1)]
        def metric(ids):
            def ce(plan):
                rows=table[ids,plan[ids]]
                return float(np.log(np.mean([rows[a[ids]==i].mean() for i in np.unique(a[ids])]))/ETA)
            return {k:ce(decisions[k]) for k in ("fixed","initial","early","late")}
        ix,iy=np.split(test,[len(data[2][0])])
        return dict(reference=metric(ix),two_phrases=metric(iy),first=first),choice
    out={}
    for count in (15,30):
        weights=np.array([fit(e[:count])[0] for e in seed])
        gram=np.ascontiguousarray(grams[:,:,:count,:count])
        panel={}
        panel["least_squares"],_=read(weights)
        uniform=np.full((len(PLANS),len(train)),1./(len(PLANS)*len(train)))
        for index,name in enumerate(("uniform","policy1","policy2")):
            prior=uniform.copy()
            if index:
                prior*=.25
                prior[policy,np.arange(len(train))]+=.75/len(train)
            weights,report=minimize(weights,gram,prior)
            panel[name],policy=read(weights)
            report.pop("trace")
            report["event_mass"]=weights[:,15:].sum(1).tolist()
            panel[name]["train"]=report
            file=directory/f"weights_{count}_{name}.npy"
            np.save(file,weights,allow_pickle=False)
            panel[name]["sha256"]=m.sha(file.read_bytes())
        out[str(count)]=panel
    return out


if __name__=="__main__":
    base,extra=map(Path,sys.argv[1:])
    d,_=m.load_cache(base)
    e,_=m.load_cache(base,extra)
    print(json.dumps(experiment(d+[e[-1]],Path("weights")),allow_nan=False))
