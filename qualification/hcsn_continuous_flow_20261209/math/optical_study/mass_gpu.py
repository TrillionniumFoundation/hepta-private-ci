"""Independent CUDA implementation of the conditional mass edit."""
def solve_all(z,q,label):
    def grad(t):
        return (q*(torch.sigmoid(z+t*q)-label)).sum(1,keepdim=True)
    def loss(t):
        a=z+t*q
        return (torch.logaddexp(a,torch.zeros_like(a))-a*label).sum(1,keepdim=True)
    left,mid,right=grad(0.),grad(.5),grad(1.)
    step=torch.where(left>=0.,0.,1.)
    if bool(((left<0.)&(right>0.)).any()):
        lo=torch.zeros_like(step);hi=lo+1.
        for _ in range(48):
            t=(lo+hi)/2.
            above=grad(t)>0.
            lo=torch.where(above,lo,t);hi=torch.where(above,t,hi)
        step=torch.where((left<0.)&(right>0.),(lo+hi)/2.,step)
    record=torch.cat([step,loss(0.)-loss(step),left,mid,right],dim=1)
    assert (record[:,1]>=-1e-10).all()
    return step,record
def eval_group(arm,X,Y,old,incoming,idx,seed):
    allx,y,yv=[torch.as_tensor(z,device=device) for z in (X,Y,Y[idx])]
    P=classbank(X[old],Y[old],seed,range(10))
    H=design(arm,allx,P)
    W,c=ridge(H[old],2.*torch.nn.functional.one_hot(y[old],num_classes=10)-1.)
    v=H@W+c
    groups=[[[i,i+1] for i in range(0,10,2)],matching(v[old],y[old])]
    V=v[idx]
    out=[int(idx[0]),seed,arm]
    for pairs in groups:
        states=V.repeat(3,1,1)
        max_err=0.
        totals=torch.zeros((3,5),device=device)
        checks=torch.zeros_like(totals)
        worst=torch.zeros(3,device=device)
        for pair in pairs:
            i,j=pair
            sel=np.r_[old[np.isin(Y[old],pair)],incoming[np.isin(Y[incoming],pair)]]
            other=[k for k in range(10) if k not in pair]
            p=P.clone()
            for k in pair:p[5*k:5*k+5]=classbank(X[sel],Y[sel],seed,[k])
            h=design(arm,allx,p)
            w,b=ridge(h[sel],(2.*(y[sel]==i).double()-1.)[:,None])
            delta=2.*(h@w+b)[:,0]
            g=v[:,i]-v[:,j]
            m=torch.logaddexp(v[:,i],v[:,j])
            protect=unit((m[:,None]-math.log(2.)-v[:,other])/.05).prod(1)
            active=unit((v[:,pair,None]-v[:,None,other])/.05).prod(-1)
            weak=1.-(1.-active).prod(-1)
            gates=torch.stack((protect,weak,torch.ones_like(weak)))
            s=gates*(delta-g)
            alpha,record=solve_all(g[sel],s[:,sel],(y[sel]==i).double())
            checks+=record
            worst=torch.maximum(worst,abs(1.-alpha[:,0]))
            d=(g+alpha*s)[:,idx]
            before=states.argmax(2)
            prob=states.softmax(2)
            for k,odds in ((i,d),(j,-d)):
                fresh=m[idx]+torch.nn.functional.logsigmoid(odds)
                states[:,:,k]=torch.where(alpha*gates[:,idx]>0.,fresh,V[:,k])
            err=abs((prob-states.softmax(2))[:,:,other]).max()
            max_err=max(max_err,float(err))
            after=states.argmax(2)
            lost=(before==yv)&(after!=yv)
            gained=(before!=yv)&(after==yv)
            outside=(yv!=i)&(yv!=j)
            move=((before==i)|(before==j))!=((after==i)|(after==j))
            totals+=torch.stack([a.sum(1) for a in (lost,gained,lost&outside,gained&outside,move)],dim=1)
        assert max_err<2e-13 and totals[0,4]==0 and totals[:2,2].sum()==0
        correct=(states.argmax(2)==yv).sum(1)
        ce=-states.log_softmax(2)[:,torch.arange(len(idx),device=device),yv].sum(1)
        out.append([correct.tolist(),ce.tolist(),totals.to(torch.int64).tolist(),checks.tolist(),max_err,worst.tolist()])
    return out

