"""Joint word budget: backward elimination plus one-for-one support exchanges."""
from source import *
from scipy.optimize import nnls,minimize
from scipy.linalg import solve_triangular
from core import derivative
from proof_read import verify,round_edited,altered,packed_patch

RIDGE=2**-32
GOAL=4.e-5


def matrix(c,x,margin=GOAL):
    gap,z,h,pre,a=forward(c,x)
    comp=c.competition.copy()
    raw=z[:,3]
    comp[:,3]*=np.divide(np.tanh(raw/2),raw,out=np.full_like(raw,.5),where=raw!=0)[c.index]
    cols=(comp[:,:,None]*h[c.index,None,:]).reshape(len(comp),196)
    denom=pre-c.pre
    init=2*(np.tanh(c.pre+.25)-np.tanh(c.pre-.25))
    chord=np.divide(h[:,:48]-c.hidden[:,:48],denom,out=init,where=abs(denom)>1.e-12)
    left=(comp@O[:,:48])*chord[c.index]
    early=(left[:,:,None]*c.features[c.index,None,:]).reshape(len(comp),4128)
    C=np.column_stack((cols,early))
    b=margin-(comp*c.logits[c.index]).sum(1)
    assert np.max(abs(C@x-b-gap+margin))<1.e-9
    norm=np.linalg.norm(C,axis=1)
    return C/norm[:,None],b/norm


def refit(c,ids,start=None,iterations=15,margin=GOAL):
    x=np.zeros(4324) if start is None else start
    best=None
    for j in range(iterations):
        C,b=matrix(c,x,margin)
        V=C[:,ids]
        G=V@V.T
        G[np.diag_indices_from(G)]+=RIDGE
        lower=np.linalg.cholesky(G)
        lam=nnls(lower.T,solve_triangular(lower,b,lower=True),maxiter=2048)[0]
        use=lam>1.e-8
        z=np.zeros_like(x)
        z[ids]=V.T@lam
        gap=forward(c,z)[0].min()
        offer=(float(z@z),z,C[use],lam[use])
        if gap>=LIMIT*1.05 and (best is None or offer[0]<best[0]):best=offer
        if np.linalg.norm(z-x)<2.e-8:break
        x=.25*x+.75*z
    return (offer if best is None else best)


def alterations(ids,C,lam,n=0):
    V=C[:,ids]
    K=V@V.T
    K[np.diag_indices_from(K)]+=RIDGE
    B=solve_triangular(np.linalg.cholesky(K),C,lower=True)
    lev=(B*B).sum(0)
    p=C.T@lam
    d=np.maximum(1.e-12,1-lev[ids])
    penalty=p[ids]**2/d
    if n==0:return np.argsort(penalty,kind='stable')
    cross=B[:,ids].T@B
    lift=(p[None,:]+cross*(p[ids]/d)[:,None])**2/(1+lev[None,:]+cross**2/d[:,None])
    predicted=penalty[:,None]-lift
    predicted[:,ids]=np.inf
    pairs=np.argpartition(predicted.ravel(),n)[:n]
    return [divmod(int(a),C.shape[1]) for a in pairs[np.argsort(predicted.ravel()[pairs])]]


def sharpen(c,ids,fit,cap=3):
    for it in range(cap):
        cost,x,C,y=fit
        current=None
        for row,j in alterations(ids,C,y,n=6):
            trial=ids.copy()
            trial[row]=j
            trial.sort()
            candidate=refit(c,trial,x,iterations=8)
            if forward(c,candidate[1])[0].min()<LIMIT:continue
            if candidate[0]<cost-1.e-7 and (current is None or candidate[0]<current[1][0]):
                current=trial,candidate
        if current is None:break
        ids,fit=current
    return ids,fit


def sqp(c,ids,margin=GOAL):
    hidden=ids[ids>=196]-196
    ij=np.stack(divmod(hidden,86),1)
    short=ids.copy()
    short[ids>=196]=196+np.arange(len(hidden))
    def full(v):
        x=np.zeros(4324)
        x[ids]=v
        return x
    opt=minimize(lambda x:(.5*x@x,x),np.zeros(len(ids)),jac=True,method='SLSQP',
            constraints=dict(type='ineq',jac=lambda v:derivative(c,full(v),ij)[1][:,short],
                         fun=lambda v:forward(c,full(v))[0]-margin),
            options=dict(ftol=1.e-11,maxiter=160))
    return full(opt.x),int(opt.nfev)


def path(c,swaps=True):
    first=np.r_[np.arange(196),196+np.arange(4128).reshape(48,86)[:,[0,8,80]].ravel()]
    ids=np.sort(first)
    x=None
    while len(ids)>33:
        fit=refit(c,ids,x,iterations=8)
        if len(ids)<=59 and swaps:
            ids,fit=sharpen(c,ids,fit)
        cost,x,C,y=fit
        if len(ids)<=60:
            z,n=sqp(c,ids)
            yield ids,x,z,n
            if min(np.linalg.norm(z),np.linalg.norm(x))>.66:break
        order=alterations(ids,C,y)
        ids=np.sort(ids[order[max(1,(len(ids)-60)//8):]])


if __name__=='__main__':
    for key in ('627','10'):
        c=sample(key)[2]
        for ids,x,z,n in path(c):
            print(key,len(ids),int(sum(ids>=196)),round(float(np.linalg.norm(x)),6),
                  round(float(forward(c,x)[0].min()),8),round(float(np.linalg.norm(z)),6),flush=True)
