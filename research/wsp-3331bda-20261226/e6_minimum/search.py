"""Readout synthesis with fixed proposed hidden deltas, using no derivatives."""
from core import *
from native import RIDGE
from dataclasses import dataclass


def words(coordinates,values):
    x=np.zeros(4324)
    x[np.asarray(coordinates,dtype=int)+196]=values
    return x


def solve_hidden(c,positions,values,steps=10,margin=M):
    x=words(positions,values)
    active=()
    _,z,h,pre,_=forward(c,x)
    for step in range(steps):
        base=h@O.T
        coef=c.competition.copy()
        v=z[:,3]
        coef[:,3]*=np.divide(np.tanh(v/2),v,out=np.full_like(v,.5),where=v!=0)[c.index]
        C=(coef[:,:,None]*h[c.index,None,:]).reshape(len(coef),196)
        b=margin-(coef*base[c.index]).sum(axis=1)
        K=C@C.T
        K[np.diag_indices_from(K)]+=RIDGE
        L=np.linalg.cholesky(K)
        y,_=nnls(L.T,solve_triangular(L,b,lower=True),maxiter=2048)
        d=C.T@y
        x[:196]=d
        z=h@(O+d.reshape(4,49)).T
        gap=forward(c,x)[0].min()
        active=np.where(y>1.e-8)[0]
        if gap>=LIMIT*1.02:
            break
    return x,active,C,b,coef,h,pre,step+1


def proposals(c,positions,values,amplitude=.125):
    x,active,C,b,coef,h,pre,steps=solve_hidden(c,positions,values)
    s=c.index[active]
    T=coef[active]
    gram=C[active]@C[active].T
    rhs=b[active]
    # Candidate edit changes exactly one column in the hidden state matrix.
    # Replicating the current equality support avoids rebuilding all 196 logits.
    n=len(active)
    grid=np.array([-amplitude,amplitude])
    H0=h[s,:48].T
    z=pre[s,:].T
    X=c.features[s,:].T
    P=np.tanh(z[:,None,None,:]+X[None,:,None,:]*grid[None,None,:,None])
    gram2=gram[None,None,None,:,:]+(T@T.T)*(
        P[...,None]*P[...,None,:]-(H0[:,:,None]*H0[:,None,:])[:,None,None])
    gram2[...,np.arange(n),np.arange(n)]+=RIDGE
    rhs2=rhs-(P-H0[:,None,None,:])*(O[:,:48].T@T.T)[:,None,None,:]
    # Estimate the score only. The active set can change.
    y=np.linalg.solve(gram2,rhs2[...,None])[...,0]
    costs=(rhs2*y).sum(axis=-1)+sum(d*d for d in values)+amplitude**2
    result=costs.reshape(-1,2)
    result[list(positions)]=np.inf
    slots=np.argsort(result.min(axis=1),kind='stable')
    return [(int(j),float(grid[result[j].argmin()]),float(result[j].min())) for j in slots[:16]]


def beam(c,n=6,width=4,limit=8):
    pool=[((),())]
    records=[]
    for depth in range(n):
        new={}
        for positions,values in pool:
            for j,u,score in proposals(c,positions,values)[:limit]:
                rows=tuple(sorted(zip(positions+(j,),values+(u,))))
                loc,val=zip(*rows)
                if loc in new: continue
                x,*_=solve_hidden(c,loc,val)
                new[loc]=(float(x@x),val)
        selected=sorted(new.items(),key=lambda item:item[1][0])[:width]
        pool=[(k,r[1]) for k,r in selected]

        records.append(selected)
    return records


def tune(c,positions,values,n=5):
    best=solve_hidden(c,positions,values)[0]
    val=np.array(values)
    trials=0
    for i in range(n):
        for j in range(len(val)):
            before=val[j]
            winner=before
            for step in (-1,1):
                val[j]=before+step*2**(-4-i)
                x,*_=solve_hidden(c,positions,val)
                trials+=1
                if x@x<best@best and forward(c,x)[0].min()>LIMIT:
                    best=x
                    winner=val[j]
            val[j]=winner
    return best,val,trials



def discover(c):
    levels=beam(c,n=6,width=4,limit=8)
    trials=[]
    for positions,(cost,values) in levels[-1]:
        x,final,steps=tune(c,positions,values)
        trials.append((float(x@x),x,final,positions,steps))
    best=min(trials,key=lambda z:z[0])
    return best[1],best[3],best[2],dict(search=[float(np.sqrt(row[0][1][0])) for row in levels],
        tuned=[float(np.sqrt(z[0])) for z in trials],tuning_calls=sum(z[-1] for z in trials))
