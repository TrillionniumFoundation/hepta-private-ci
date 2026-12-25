"""Upper/lower bounds for the expanded visible-reference family."""
from pose import (augment,atoms,np,Path,sys,json,WIDTH,N,K,local_mean,residual_bank,PARAM)
from single import active,counts
from capped import RESIDUES
from tail import T,Q,M,F,scales,envelope,profile,bounds

SIZE=4*WIDTH


def feasible(w,kind):
    assert len(w)==SIZE and w.sum()==T and w.min()>=0 and w.dtype==np.int64
    table=w.reshape(4,WIDTH)
    if kind!="free":assert np.all(table.sum(1)==T//4)
    if kind=="capped":
        used=table[:,1:N].reshape(4,-1,K).sum(1)
        assert used.max()<=T//(4*RESIDUES)
    return w


def project(x,kind):
    w=np.floor(x*T).astype(np.int64)
    if kind=="free":
        fill=T-int(w.sum())
        assert 0<=fill<=len(w)
        w[np.argsort(w-x*T)[:fill]]+=1
    else:
        w[::WIDTH]+=T//4-w.reshape(4,WIDTH).sum(1)
    return feasible(w,kind)


def oracle(cost,kind):
    w=np.zeros(SIZE,dtype=np.int64)
    if kind=="free":
        w[np.argmin(cost)]=T
    else:
        unit=T//(4*RESIDUES)
        for j in range(4):
            start=j*WIDTH
            z=cost[start:start+WIDTH]
            if kind=="uniform":
                w[start+np.argmin(z)]=T//4
                continue
            if kind!="capped":raise ValueError("unknown constraints")
            zero=np.r_[0,N:WIDTH]
            best=zero[np.argmin(z[zero])]
            rest=z[1:N].reshape(-1,K)
            i=rest.argmin(0)
            prizes=rest.min(0)
            take=[k for k in np.argsort(prizes)[:RESIDUES] if prizes[k]<z[best]]
            for k in take:
                w[start+1+i[k]*K+k]=unit
            w[start+best]=T//4-unit*len(take)
    return feasible(w,kind)


def initial():
    w=np.zeros((4,WIDTH),np.int64)
    w[:,:N]=np.asarray(counts(16,active())).reshape(4,N)
    return feasible(w.ravel(),"capped")


def paired(lo,hi,start):
    # Move mass between the most expensive used and the cheapest allowed
    # alternative within each label. Every recorded bound uses integer mass.
    x=start/T
    h=(lo+hi)/(2*M)
    upper=4*Q
    lower=0
    for _ in range(2500):
        u=project(x,"uniform")
        v=oracle(lo@u,"uniform")
        top=int(u@hi@u)
        upper=min(upper,top)
        lower=max(lower,2*int(v@lo@u)-top)
        assert lower<=upper
        if upper-lower<Q//10000:break
        grad=h@x
        offsets=WIDTH*np.arange(4)
        a=offsets+np.argmax(np.where(x>0,grad,-np.inf).reshape(4,-1),axis=1)
        b=offsets+np.argmin(grad.reshape(4,-1),axis=1)
        j=int(np.argmax(grad[a]-grad[b]))
        old,new=a[j],b[j]
        gap=grad[old]-grad[new]
        if gap<1.e-12:break
        curvature=h[old,old]+h[new,new]-2*h[old,new]
        step=min(float(x[old]),gap/max(1.e-18,curvature))
        x[old]-=step
        x[new]+=step
    return F(lower,Q),F(upper,Q)


def report(data):
    train=data[0]
    scale=scales(train[2])
    bank=residual_bank(train,PARAM)
    start=initial()
    output={}
    for key,(actor,x,y,(frame,audio)) in zip(("reference","two_phrases"),data[2:],strict=True):
        rows={k:[] for k in ("capped","uniform","free")}
        mean=local_mean(train,x,PARAM)
        for pred,truth,f in zip(zip(*mean),zip(*y),frame,strict=True):
            lo,hi=bounds(atoms(pred,bank,f),truth,scale)
            for kind,vals in rows.items():
                vals.append(paired(lo,hi,start) if kind=="uniform"
                            else envelope(lo,hi,start,kind,project,oracle))
        output[key]={kind:profile(vals,actor) for kind,vals in rows.items()}
    return output


if __name__=="__main__":
    print(json.dumps(report(augment(*map(Path,sys.argv[1:]))),allow_nan=False))
