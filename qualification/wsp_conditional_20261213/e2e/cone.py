"""Exact transfer limits for nonnegative combinations of seven fixed readout matrices.
All scalar products involving the stored binary features and F32 heads are exact.
Only optional proposals use floating point LP. No private rows are serialized.
"""
from panels import LOCAL,np,panels,design,targets,D,csvout,dump
from timing import groups
from fractions import Fraction as F
from scipy.optimize import linprog

def integers(a):
    words=[float(v).as_integer_ratio() for v in a.flat]
    unit=max(d for n,d in words)
    return np.array([n*(unit//d) for n,d in words],object).reshape(a.shape),unit

def scatter(P,get,k,w):
    """Return the exact datewise inner products G=<dy,dz> and h=||dz||^2."""
    W,wunit=integers(np.stack(w));d={}
    for tag,b in P.items():
        x=get(b);Y=targets(b)[k]
        X,xunit=integers(x)
        Z=X@W;unit=xunit*wunit
        y,yunit=integers(np.nan_to_num(Y))
        for h,q in groups(b,Y):
            v=Z[:,q];t=y[q];n=len(q)
            g=n*(v*t).sum((1,2))-(v.sum(1)*t.sum(0)).sum(1)
            p=n*(v*v).sum((1,2))-(v.sum(1)**2).sum(1)
            add=lambda a,u:[F(int(v),int(u*n*(n-1)))for v in a]
            row=np.array([add(g,unit*yunit),add(p,unit*unit)],object)
            assert min(row[1])>=0
            d.setdefault(h,[]).append(row)
    dates={}
    for h,v in d.items():
        dates.setdefault(h//24,[]).append(sum(v)/len(v))
    a=np.stack([sum(v)/len(v)for _,v in sorted(dates.items())])
    return a[:,0],a[:,1]

def quantize(z,amount):
    scale=1<<28
    a=np.clip(np.asarray(z),0,1)*scale
    y=np.floor(a).astype(int)
    take=amount*scale-sum(y)
    assert 0<=take<=len(z)
    y[np.argsort(y-a)[:take]]+=1
    r=np.array([F(int(x),scale) for x in y],object)
    assert sum(r)==amount and 0<=min(r)<=max(r)<=1
    return r

def threshold(G):
    n,m=G.shape;scale=1.e5;g=G.astype(float)*scale
    for retained in range(n,0,-1):
        # Linear program on the capped simplex of retained date masses.
        res=linprog(np.r_[np.zeros(n),1.],np.c_[g.T,-np.ones(m)],np.zeros(m),
                    np.array([[1.]*n+[0.]]),np.array([retained]),bounds=[(0,1)]*n+[(None,None)])
        if not res.success:raise RuntimeError(res.message)
        if res.fun>0:
            a=quantize(-res.ineqlin.marginals,1)
            assert sum(sorted(G@a)[:retained])>0
            prev=a
        else:
            c=quantize(res.x[:-1],retained)
            assert max(c@G)<0
            return n-retained,prev if retained<n else None,c
    raise ValueError('no excluding deletion found')

def mean_worst(v,r):
    return sum(sorted(v)[:len(v)-r])/(len(v)-r)

def main():
    T,P=panels();get,masks,_=design(T)
    u=np.load(LOCAL/'timing_weights.npz',allow_pickle=False)
    detail={};rows=[];models={}
    for k in targets(T):
        w=np.stack([u[k+'__'+q] for q in masks])
        G,H=scatter(P,get,k,w)
        r,a,c=threshold(G);v=c@G/sum(c)
        proof=dict(first_impossible_deletions=r,retained_date_masses=list(map(str,c)),
                   upper_slopes_by_head=list(map(str,v)))
        row=dict(target=k,first_excluded=r,upper_common_slope=float(max(v)),max_feasible=r-1 if r else '',
                 proved_gain='',f32_gain='',direct_f32_gain='',merge_support='')
        if a is not None:
            g=G@a;h=H@a
            m=mean_worst(g,r-1);step=m/max(h)
            # Jensen upper bound on squared norm. This also covers smaller deletions.
            lo=mean_worst(2*step*g-step**2*h,r-1)
            assert min(m,step,lo)>0
            img=(step.__float__()*np.tensordot(a.astype(float),w,axes=1)).astype('<f4')
            Gi,Hi=scatter(P,get,k,[img])
            gain=mean_worst((2*Gi-Hi).ravel(),r-1)
            assert gain>0
            models[k]=img
            proof.update(mass_by_head=list(map(str,a)),step=str(step),guaranteed_gain=str(lo),
                         measured_rational_gain_f32_weights=str(gain))
            row.update(proved_gain=float(lo),f32_gain=float(gain),direct_f32_gain=float((2*Gi-Hi).mean()),
                       merge_support='|'.join(q for q,coef in zip(masks,a) if coef))
        detail[k]=proof
        print(k,r,row['f32_gain'],row['merge_support'])
        rows.append(row)
    dump('cone_bounds.json',dict(heads=list(masks),date_order='ascending observed UTC dates',cases=detail))
    csvout('cone.csv',rows)
    np.savez_compressed(LOCAL/'diagnostic_only.npz',**models)
if __name__=='__main__':main()
