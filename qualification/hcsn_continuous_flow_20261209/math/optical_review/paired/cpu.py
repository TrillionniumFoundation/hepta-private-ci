"""R22 independent CPU replay, rebuilt against the archived fingerprints."""
from shared import *
ARMS=['inverse','joint','warm','reverse','zero']
TAGS=['direct']+[a+str(i) for a in ARMS for i in (
    [5,20,50] if a in ('inverse','reverse') else [200] if a=='joint' else [10,50])]

def direction(x,t,state,via_grad):
    f,p,h,z,m,s,w=state
    n=len(x)
    gp,gw=gradients(x,p,h,z,s,w,t)
    scale=.01+np.sum(w*w,axis=1)
    requested=(t-z@w)@w.T/scale
    projected=requested-requested.mean(0)-z*np.mean(z*requested,axis=0)
    q=projected*s/h
    L=np.clip(np.arcsinh(q),-1.,1.)
    weights=h*h*np.divide(q,L,out=np.ones_like(q),where=L!=0.)
    mean=weights.mean(0)
    u=weights/mean
    shifted=x-x.mean(0)
    D=u.T@(shifted*shifted)-(u.T@shifted)**2/u.sum(axis=0)[:,None]+.01*n
    mcol=4*n*s*s/(mean*scale)
    rhs=(u*(L-np.sum(u*L,axis=0)/u.sum(axis=0))).T@shifted
    neg=rhs/mcol[:,None]
    diff=peak(gp+neg)
    assert diff<1.e-10 and np.min(D)>=.01*n-1.e-10
    if via_grad:
        neg=-gp
        step=(8*mcol[:,None]/D)*neg
    else:step=8*rhs/D
    v=np.clip(p+step,-1.,1.)-p
    slope=float((v*neg).sum())
    assert slope>=-1.e-14
    return v,slope,diff,peak(gw)

def validate(x,t,state):
    f,p,h,z,m,s,w=state
    out=[]
    for via_grad in (False,True):
        v,slope,err,_=direction(x,t,state,via_grad)
        a=1.e-4
        J=lambda b:evaluate(x,t,p+b*v)[0]
        ref=(J(-2*a)-8*J(-a)+8*J(a)-J(2*a))/(12*a)
        assert abs(ref+slope)<TOL
        out.append(dict(via_grad=via_grad,slope=slope,derivative=ref,err=abs(ref+slope)))
    return out

def line_search(x,t,state,via_grad):
    f,p,*_=state
    v,gain,diff,res=direction(x,t,state,via_grad)
    assert gain>1.e-16
    rejected=None
    for k in range(41):
        a=2.**(-k)
        trial=evaluate(x,t,p+a*v)
        slack=f-1.e-4*a*gain-trial[0]
        if slack>=0.:
            return trial,k,gain,diff,res,float(slack),rejected
        rejected=float(-slack)
    raise RuntimeError('failed backtracking')

def trial(X,Y,seed,ids):
    keep=np.delete(np.arange(len(Y)),ids)
    x,y=X[keep],Y[keep]
    signed=2*np.eye(10)[y]-1
    c=signed.mean(0)
    t=signed-c
    p0=centers(x,y,seed)
    state=evaluate(x,t,p0)
    w0=state[-1]
    records,saved={},{}
    row=dict(seed=seed,start=int(ids[0]),n=len(ids),center_sha=digest(p0),models=records,branches={})
    def checkpoint(tag,q):
        cost,p,h,z,m,s,w=q
        scores=(radial(X[ids],p)-m)/s@w+c
        pred=scores.argmax(axis=1).astype('u1')
        top=np.partition(-scores,1,axis=1)[:,:2]
        records[tag]=dict(loss=cost,correct=int(sum(pred==Y[ids])),sha=digest(pred),margin=float((top[:,1]-top[:,0]).min()))
        saved[tag]=pred
    checkpoint('direct',state)
    if seed==SEEDS[0] and ids[0]==SPLITS[0][0]:row['finite']=validate(x,t,state)
    both=[state,state]
    compare=dict(max_center=0.,max_weight=0.,max_loss=0.)
    row['inverse_reverse']=compare
    for name in ('inverse','reverse'):
        row['branches'][name]=dict(back=[],min_gain=np.inf,min_accept_slack=np.inf,
                                   min_reject_slack=np.inf,max_derivative_error=0.,max_readout_gradient=0.)
    for it in range(1,51):
        for j,name in enumerate(('inverse','reverse')):
            q,k,gain,err,gerr,accepted,rejected=line_search(x,t,both[j],bool(j))
            assert k>=0 and gain>1.e-16
            both[j]=q
            r=row['branches'][name]
            r['back'].append(k)
            r['max_derivative_error']=max(r['max_derivative_error'],err)
            r['max_readout_gradient']=max(r['max_readout_gradient'],gerr)
            r['min_gain']=min(r['min_gain'],gain)
            r['min_accept_slack']=min(r['min_accept_slack'],accepted)
            if rejected is not None:r['min_reject_slack']=min(r['min_reject_slack'],rejected)
            if it in (5,20,50):checkpoint(name+str(it),q)
        a,b=both
        for key,i in [('max_center',1),('max_weight',-1),('max_loss',0)]:
            compare[key]=max(compare[key],peak(a[i]-b[i]))
        assert row['branches']['inverse']['back']==row['branches']['reverse']['back']
    for name in ('inverse','reverse'):
        r=row['branches'][name]
        if r['min_reject_slack']==np.inf:r['min_reject_slack']=None
    for name in ('joint','warm','zero'):
        p=p0.copy()
        w=np.zeros_like(w0) if name=='joint' else w0.copy()
        a=Adam(p,.01)
        b=Adam(w,.002)
        for it in range(1,201 if name=='joint' else 51):
            h=radial(x,p)
            z,_,s=normalize(h)
            dp,dw=gradients(x,p,h,z,s,w,t)
            if it==1:
                r=row['branches'][name]=dict(max_head_gradient=peak(dw),max_center_gradient=peak(dp))
                if name=='zero':dw.fill(0.)
                if name=='joint': assert peak(dp)==0.
            a.move(p,dp,it)
            np.clip(p,-1.,1.,out=p)
            b.move(w,dw,it)
            if it==1:
                r['first_max_head_delta']=peak(w-(w0 if name!='joint' else 0.))
                r['first_max_center_delta']=peak(p-p0)
            if it in ((200,) if name=='joint' else (10,50)):
                checkpoint(name+str(it),evaluate(x,t,p,w))
    row['models']={k:records[k] for k in TAGS}
    for it in (5,20,50):assert np.array_equal(saved['inverse'+str(it)],saved['reverse'+str(it)])
    return row,np.column_stack([saved[k] for k in TAGS])

def main():
    X,Y=datasets()
    data=dict(input_sha=INPUT,order=TAGS,folds=[],loss_tolerance=TOL)
    predictions=[]
    for seed in SEEDS:
        for idx in SPLITS:
            row,pred=trial(X,Y,seed,idx)
            predictions.append(pred)
            data['folds'].append(row)
    mapped=np.concatenate(SPLITS)
    held=np.concatenate(predictions)
    assert held.shape==(5391,12)
    persist(HERE,data,labels=Y.astype('u1'),indices=mapped.astype('u2'),predictions=held)
if __name__=='__main__':main()
