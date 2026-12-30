"""HINDSIGHT ONLY. Test whether one shared gate can express a minimal profitable schedule.
Uses post-T settlements. Never enters a predictive archive or the extension.
"""
from oracle import *
def certificate_data(source='axis67_3',panels=ALL):
    W=weights(source);W['gate_0'].fill(1.);W['gate_1'].fill(0)
    allx=[];states={};selected=[]
    for k in panels:
        x=features(read(k),parent());y=payments(x);tab,a,p,b,d=evaluate(x,W)
        side=tab[:,1];r=y[x.ix]
        q=np.min(side[:,None]*r[:,:,0]-r[:,:,1]-.50,1)
        val=np.clip(q,-4,4)*G**x.j
        eligible=np.where((side!=0)&(q>0),val,-np.inf)
        picks=[]
        for day in np.unique(x.mark//DAY):
            u=np.where(x.mark//DAY==day,eligible,-np.inf)
            if u.max()>0:picks.append((u.max(),int(u.argmax())))
        if len(picks)<3:raise ValueError((k,len(picks)))
        chosen=sorted(picks,reverse=True)[:3];ids=np.array([i for _,i in chosen])
        target=np.zeros(len(y),'i1');target[x.ix[ids]]=side[ids]
        assert (abs(target).reshape(-1,4).sum(1)<=1).all()
        # The reached remaining rights are fixed by this exact target tape.
        used=abs(target).reshape(-1,4);rr=(1-used.cumsum(1)+used).ravel()[x.ix]
        hit=target[x.ix]!=0;rows=np.arange(x.n)
        feasible=(tab[rows,rr]!=0)
        assert feasible[hit].all()
        # At every candidate, Qmax(p) is linear in p. Qmax(0) = hole <=0.
        hole=np.zeros((x.n,2))
        for j in range(4):
            m=x.j==j;hole[m]=(W[f'{j}_hole_0']+x.E[m]@W[f'{j}_hole_1']).clip(-8.,0.)
        slope=(b+abs(d)-hole)/p[:,None]
        reach=slope[rows,rr];bad=hole[rows,rr]
        threshold=np.maximum(.9,-bad/np.maximum(reach,1e-12))
        assert np.all(threshold[feasible]<.999)
        allx.append((np.c_[np.ones(x.n),x.E][feasible],np.where(hit[feasible],1.,-1.),threshold[feasible]))
        states[k]=(x,y,target)
        selected.extend(dict(panel=k,row=int(i),day=int(x.mark[i]//DAY),side=int(side[i]),worst_ndu=float(v))for v,i in chosen)
    return [np.concatenate(z)for z in zip(*allx)],states,selected
def project(data,w0,support=None,margin=.001):
    X,sign,threshold=data
    if support is None:support=np.arange(X.shape[1])
    # Minimum absolute gate displacement, conditional on this target. Split into +/- columns.
    A=X[:,support]*sign[:,None];b=sign*(X@w0-threshold)-margin
    out=linprog(np.ones(2*len(support)),A_ub=np.c_[-A,A],b_ub=b,bounds=(0,None),method='highs',
                options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
    if not out.success:return None
    delta=np.zeros_like(w0);delta[support]=out.x[:len(support)]-out.x[len(support):]
    dual=-out.ineqlin.marginals;dual/=max(1.,abs(A.T@dual).max())
    lo=-b@dual;hi=abs(delta).sum()
    assert lo<=hi+1e-8 and hi-lo<1.e-7
    assert np.min(sign*(X@(w0+delta)-threshold))>=margin-1.e-8
    return dict(delta=delta,dual=dual,lo=lo,hi=hi,nonzero=np.count_nonzero(delta),support=support)
def verify(sol,data,states,w,mode):
    orig=np.r_[w['gate_0'],w['gate_1'][:,0]];coef=orig+sol['delta']
    ww={k:v.copy()for k,v in w.items()};ww['gate_0']=coef[:1];ww['gate_1']=coef[1:,None]
    rows=[]
    for dtype in ('f8','f4'):
        z={k:v.astype(dtype).astype(float)for k,v in ww.items()}
        for k,(x,y,target)in states.items():
            _,a,p,b,d=evaluate(x,z)
            assert np.array_equal(a,target) and valid(a[None],y).all()
            passes=0
            for fee in FEES:
                v=values(x,y,a[None],fee);floor,ok=drift(v,x);passes+=int(ok.sum())
                if fee==.1:nom=v[0,:,1].sum(0)
            rows.append(dict(mode=mode,dtype=dtype,panel=k,trades=abs(a).sum(),calls=(a==1).sum(),puts=(a==-1).sum(),
                             cash=nom[0],ndu=nom[1],floor_cash=floor[:,:,0].min(),floor_ndu=floor[:,:,1].min(),passed=passes))
            assert passes==12
    return rows
def main():
    s=sealed();w=weights(s['primary'])
    data,states,selected=certificate_data()
    w0=np.r_[w['gate_0'],w['gate_1'][:,0]]
    sol=project(data,w0);print('full',None if sol is None else (sol['nonzero'],sol['hi']),flush=True)
    if not sol:return
    rows=verify(sol,data,states,w,'full')
    docs={'full':sol}
    js('gate_witness.json',dict(schedules=selected,solutions=docs));save('gate_witness.csv',rows)
    for base in ('magnitude','reweighted'):
        if base=='magnitude':order=(-abs(sol['delta'])).argsort()
        else:
            X,sign,threshold=data
            s1=sol['delta']
            for i in range(6):
                h=np.maximum(1e-4,abs(s1));a=X*sign[:,None];b=sign*(X@w0-threshold)-.001
                r=linprog(np.r_[1/h,1/h],A_ub=np.c_[-a,a],b_ub=b,bounds=(0,None))
                if not r.success:break
                s1=r.x[:130]-r.x[130:]
            order=(-abs(s1)).argsort()
        lo=1;hi=len(order)
        while lo<hi:
            mid=(lo+hi)//2
            if project(data,w0,order[:mid])is not None:hi=mid
            else:lo=mid+1
        p=project(data,w0,order[:hi])
        rows.extend(verify(p,data,states,w,base));print(base,hi,p['nonzero'],p['hi'],flush=True);docs[base]=p
    js('gate_witness.json',dict(schedules=selected,solutions=docs));save('gate_witness.csv',rows)
if __name__=='__main__':main()
