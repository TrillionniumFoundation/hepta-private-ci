"""Two-date dual lower bound for sparse direction changes, at three trades per panel."""
from parent_surgery import *
def rows():
    w=parent();w['gate_0'].fill(1.);w['gate_1'].fill(0.)
    x=features(read('D'),w);y=payments(x)[x.ix]
    _,_,p,b,d=evaluate(x,w);assert b.max()<0
    side=np.where((y[:,:,0]-y[:,:,1]-.5>0).all(1),1,np.where((-y[:,:,0]-y[:,:,1]-.5>0).all(1),-1,0))
    X=x.base*(side*p)[:,None];h=-b[:,1]-d[:,1]*side
    dates=[np.flatnonzero((side!=0)&(x.mark//DAY==q))for q in x.days]
    return X,h,dates
def bound(X,h,i,j,subsets):
    t,u=X[i],X[j]
    alpha=np.divide(u,u-t,out=np.zeros_like(u),where=t!=u).clip(0,1)
    # For fixed support, maximize a ratio of affine functions between sign changes.
    # At least one endpoint or zero crossing attains the same optimum.
    ta=t[subsets];ua=u[subsets]
    result=np.full(len(ta),-np.inf);wt=np.zeros(len(ta))
    def step(a):
        numerator=a*h[i]+(1-a)*h[j]
        den=abs(a[:,None]*ta+(1-a[:,None])*ua).sum(1)
        val=numerator/np.maximum(den,1.e-20);idx=val>result
        result[idx]=val[idx];wt[idx]=a[idx]
    for end in (0.,1.):step(np.full(len(ta),end))
    for pos in range(subsets.shape[1]):step(alpha[subsets[:,pos]])
    k=result.argmin()
    return float(result[k]),subsets[k],float(wt[k])
def best(k):
    X,h,dates=rows()
    S=np.array(list(combinations(range(60),k)),dtype='i4')
    table=[]
    for i,j in product(dates[0],dates[2]):
        lo,columns,a=bound(X,h,i,j,S)
        mat=X[[i,j]][:,columns];out=linprog(np.r_[np.zeros(k),1.],A_ub=np.vstack([np.c_[-mat,np.zeros(2)],np.c_[np.eye(k),-np.ones(k)],np.c_[-np.eye(k),-np.ones(k)]]),
              b_ub=np.r_[-h[[i,j]],np.zeros(2*k)],bounds=(None,None))
        assert out.success and abs(out.fun-lo)<1.e-7,(out.fun,lo)
        row=dict(k=k,first=i,last=j,lower=lo,columns=columns,dual=a,coefs=out.x[:-1],
                 middle_slack=float((X[dates[1]][:,columns]@out.x[:-1]-h[dates[1]]).max()))
        table.append(row)
    return sorted(table,key=lambda v:v['lower'])
if __name__=='__main__':
    doc={}
    for k in [1,2,3,60]:
        doc[str(k)]=best(k);print(doc[str(k)][0])
    js('pair_lower.json',doc)
