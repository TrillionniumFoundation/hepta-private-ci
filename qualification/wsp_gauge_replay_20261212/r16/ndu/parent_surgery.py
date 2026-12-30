"""Hindsight-only intervention on the unmodified R14 control head. Never use for forecasts."""
from gate_witness import *
from itertools import combinations
def day_witness():
    w=parent();w['gate_0'].fill(1.);w['gate_1'].fill(0.)
    x=features(read('D'),w);y=payments(x);tab,a,p,b,d=evaluate(x,w)
    assert (x.h==20796).sum()==1 and x.h[0]==20796 and np.array_equal(x.ix[:4],np.arange(4))
    legal,U=unlocked(x,y);winners=np.flatnonzero(legal[0]&(U[0].min(1)>0))
    assert np.all(b[:4]<0)
    # Each trade imposes a strict scalar inequality because Q has negative even part.
    rows=[]
    for j in range(60):
        for i in winners:
            low=-np.inf;high=np.inf;r=2
            for slot,s in enumerate(PAT[i]):
                if s==0:continue
                rhs=-b[slot,r-1]-s*d[slot,r-1];coeff=p[slot]*s*x.base[slot,j]
                if coeff>0:low=max(low,rhs/coeff)
                elif coeff<0:high=min(high,rhs/coeff)
                elif rhs>=0:high=-np.inf
                r-=1
            if low>=high:continue
            distance=max(0.,low,-high)
            rows.append(dict(coord=j,index=int(i),lower=low,upper=high,distance=distance))
    rows.sort(key=lambda z:z['distance']);assert rows[0]['distance']>0
    save('parent_interval.csv',rows)
    return rows[0],len(winners),len(rows)

def scalar_bound(panels=ALL,both=True):
    # With exactly three executions per panel, each is a first right in its episode.
    # A trade survives on its own after deleting the two other active dates.
    # Therefore each one needs strictly positive cash at each lag, highest fee.
    w=parent();w['gate_0'].fill(1.);w['gate_1'].fill(0.)
    assets=[]
    for k in panels:
        x=features(read(k),parent());y=payments(x)[x.ix]
        _,_,p,b,d=evaluate(x,w);allg=y[:,:,0];c=y[:,:,1]
        side=np.where((allg-c-.5>0).all(1),1,np.where((-allg-c-.5>0).all(1),-1,0))
        hit=side!=0
        rhs=np.maximum(0,-b[:,1])-side*d[:,1];a=x.base*(side*p)[:,None]
        assets.append((k,x.mark[hit]//DAY,side[hit],rhs[hit],a[hit]))
    order=[]
    for j,polarity in product(range(60),(-1,1)):
        roots=[0.];cases=[]
        for k,day,side,rhs,a in assets:
            coeff=polarity*a[:,j];nz=coeff!=0
            q=rhs[nz]/coeff[nz];roots.extend(q[q>0]);cases.append((day,side,rhs,coeff))
        bounds=np.unique(roots);test=(bounds+np.r_[bounds[1:],bounds[-1]+1])/2
        # Necessary support includes every panel and both signs where requested.
        valid=np.ones(len(test),bool)
        for day,side,rhs,coeff in cases:
            accepted=test[:,None]*coeff[None,:]>rhs[None,:]
            dates=accepted.astype(int)@(day[:,None]==np.unique(day))
            valid&=(dates>0).sum(1)>=3
            if both:valid&=accepted[:,side>0].any(1)&accepted[:,side<0].any(1)
        if valid.any():
            idx=np.flatnonzero(valid)[0];end=bounds[idx+1]if idx+1<len(bounds)else np.inf
            depth=bounds[idx];size=min(.0001,(end-depth)/2)
            order.append(dict(coord=j,polarity=polarity,distance=depth,until=end,applied=polarity*(depth+size)))
    order.sort(key=lambda z:z['distance']);return order

def pred(w,extra_D=False):
    full={k:v.copy()for k,v in w.items()};full['gate_0'].fill(1.);full['gate_1'].fill(0.)
    parts={}
    for k in ALL:
        x=features(read(k),parent());y=payments(x);r=y[x.ix]
        t,a,p,b,d=evaluate(x,full)
        side=t[:,1];q=np.min(side[:,None]*r[:,:,0]-r[:,:,1]-.50,axis=1)
        valid=(side!=0)&(q>0)
        hole=np.zeros_like(b)
        for j in range(4):
            m=x.j==j;hole[m]=(full[f'{j}_hole_0']+x.E[m]@full[f'{j}_hole_1']).clip(-8.,0.)
        slope=(b+abs(d)-hole)/p[:,None];theta=np.maximum(.90,-hole/np.maximum(slope,1e-12))
        assert np.all((theta<.999)==(t!=0))
        signal=np.c_[np.ones(x.n),x.E];mu=signal@np.r_[w['gate_0'],w['gate_1'][:,0]]
        value=np.minimum(q,4)*G**x.j
        ids=np.flatnonzero(valid);assert (extra_D and k=='D')or len(np.unique(x.mark[ids]//DAY))>=3,k
        triples=np.array([c for c in combinations(ids,3)if len({x.mark[i]//DAY for i in c})==3 and len({side[i]for i in c})==2])
        print(k,int(valid.sum()),len(triples),flush=True);assert (extra_D and k=='D')or len(triples)>0,k
        parts[k]=B(x=x,y=y,theta=theta,t=t,side=side,q=q,value=value,mu=mu,triples=triples,signal=signal)
    return parts
def design(parts,mode='return',coef=None):
    allx=[];states={};selected=[]
    for k,v in parts.items():
        x=v.x;y=v.y;t=v.t;triples=v.triples
        if mode=='return':score=v.value
        elif mode=='gate':score=v.mu-v.theta[:,1]
        elif mode=='blend':score=v.value+3*(v.mu-v.theta[:,1])
        elif mode=='pivot':score=v.signal@coef-v.theta[:,1]
        elif mode=='novel':score=np.linalg.norm(v.signal,axis=1)
        else:raise ValueError(mode)
        evals=score[triples]
        ids=triples[(evals.min(1)+.3*evals.mean(1)).argmax()]
        target=np.zeros(len(y),'i1');target[x.ix[ids]]=v.side[ids]
        used=abs(target).reshape(-1,4);rr=(1-used.cumsum(1)+used).ravel()[x.ix];row=np.arange(x.n)
        trigger=t[row,rr]!=0;hit=target[x.ix]!=0
        assert trigger[hit].all()
        threshold=v.theta[row,rr]
        allx.append((v.signal[trigger],np.where(hit[trigger],1.,-1.),threshold[trigger]))
        states[k]=(x,y,target)
        selected.extend(dict(panel=k,row=int(i),day=int(x.mark[i]//DAY),side=int(v.side[i]),worst_ndu=float(v.value[i]))for i in ids)
    return [np.concatenate(u)for u in zip(*allx)],states,selected
def sparsify(data,g,sol,margin=.001):
    X,sign,theta=data
    a=X*sign[:,None];b=sign*(X@g-theta)-margin
    out=sol;order=abs(sol['delta'])
    for epsilon in (1.e-3,1.e-4,1.e-5):
        z=sol['delta']
        for j in range(4):
            c=1./np.maximum(epsilon,abs(z))
            r=linprog(np.r_[c,c],A_ub=np.c_[-a,a],b_ub=b,bounds=(0,None))
            if not r.success:break
            z=r.x[:130]-r.x[130:]
        order=np.argsort(-abs(z));lo=1;hi=len(order)
        while lo<hi:
            mid=(lo+hi)//2
            if project(data,g,order[:mid],margin=margin)is not None:hi=mid
            else:lo=mid+1
        p=project(data,g,order[:hi],margin=margin)
        if p['nonzero']<out['nonzero']:out=p
    return out
def main():
    sealed();row,n,m=day_witness()
    print(row,n,m,flush=True)
    bounds={}
    for name,panels,both in [('six',TEST,False),('all',ALL,False),('six_both',TEST,True),('all_both',ALL,True)]:
        order=scalar_bound(panels,both);save('scalar_'+name+'.csv',order)
        print(name,order[0],flush=True);bounds[name]=float(order[0]['distance'])
    witness=order[0];w=parent();delta=witness['applied']
    w['odd_1'][witness['coord'],0]+=delta
    parts=pred(w);g=np.r_[w['gate_0'],w['gate_1'][:,0]]
    docs={};records=[]
    for mode in ('return','gate','blend','novel'):
        data,states,sel=design(parts,mode);sol=project(data,g)
        if sol is None:print('infeasible',mode,flush=True);continue
        compressed=sparsify(data,g,sol)
        for tag,coeff in [('full',sol),('sparse',compressed)]:
            rr=verify(coeff,data,states,w,mode+'_'+tag)
            print(mode,tag,coeff['nonzero'],coeff['hi'],min(min(z['floor_cash'],z['floor_ndu']) for z in rr),flush=True)
            records.extend(rr);docs[mode+'_'+tag]=dict(selected=sel,solution=coeff)
    assert docs
    js('parent_surgery.json',dict(coord=witness['coord'],distance=witness['distance'],applied=delta,day_bound=row['distance'],bounds=bounds,
        winning_paths=n,intervals=m,models=docs))
    save('parent_surgery.csv',records)
if __name__=='__main__':main()
