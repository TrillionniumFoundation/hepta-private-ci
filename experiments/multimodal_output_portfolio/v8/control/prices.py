"""Dual bounds for joint sensing and decoding. Deployable candidate without look-ahead."""
import time
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
if 'second_table' not in globals():
    from recourse import bits,combos,TILES,solve,product_prob,conditional_choices


def price_table(table,mu):
    e,m,l,p,q=table
    at=(l+mu*TILES).min(3)
    u=at[:,:,0]+q*(at[:,:,1]-at[:,:,0])
    return u


def orders(table,h,lam,mu):
    e,m,l,p,q=table
    u=price_table(table,mu)
    costs=np.minimum(m,u+lam)
    diff=costs[:,0]+p*(costs[:,1]-costs[:,0])-e
    return np.argsort(diff,kind='stable')[:h],diff,m-u


def prices(table,h,k,budget):
    e,m,l,p,q=table
    n=len(e)
    assert 0<k<=h<=n and k<=budget<=k*305
    # Variables mu, lambda, eta, 4*n u, 2*n v, n r.
    i0,j0,r0,N=3,3+4*n,3+6*n,3+7*n
    mu,lam,eta=range(3)
    c=np.zeros(N)
    c[:3]=[budget,k,h]
    c[r0:]=-1.
    ii,jj,vals,rhs=[],[],[],[]
    def add(row,right):
        for col,val in row.items():
            ii.append(len(rhs))
            jj.append(col)
            vals.append(val)
        rhs.append(right)
    for i in range(n):
        for z in range(2):
            j=j0+2*i+z
            f=i0+4*i+2*z
            for bit in (0,1):
                for cost,y in zip(TILES,l[i,z,bit],strict=True):
                    add({f+bit:1,mu:-float(cost)},y)
            add({j:1},m[i,z])
            add({j:1,lam:-1,f:q[i,z]-1,f+1:-q[i,z]},0.)
        add({r0+i:1},e[i])
        add({r0+i:1,eta:-1,j0+2*i:p[i]-1,j0+2*i+1:-p[i]},0.)
    A=coo_matrix((vals,(ii,jj)),shape=(len(rhs),N)).tocsr()
    res=linprog(c,A_ub=A,b_ub=rhs,bounds=[(0,None)]+[(None,None)]*(N-1),
                method='highs',options={'primal_feasibility_tolerance':1e-9,
                                        'dual_feasibility_tolerance':1e-9})
    if not res.success:
        raise ArithmeticError(res.message)
    mu=max(0.,float(res.x[0]))
    lam=float(res.x[1])
    # Evaluate the formula directly. Feasibility of the returned LP auxiliaries
    # is not needed for validity of this price pair.
    start,d,g=orders(table,h,lam,mu)
    low=float(e.sum()+d[start].sum()-k*lam-budget*mu)
    assert abs(low+res.fun)<2.e-6*(1+abs(low))
    return low,lam,mu


def feedback_by_price(sub,score,obs,k):
    vals=score[sub,obs]
    loc=np.argsort(-vals,axis=1,kind='stable')[:,:k]
    return np.sort(sub[loc],axis=1)


def evaluate_bound(tab,sol):
    n=len(tab[0])
    e,m,l,p,q=tab
    low,lam,mu=prices(tab,8,4,772)
    first,_,score=orders(tab,8,lam,mu)
    s=np.sort(first)
    obs=bits(8)
    late=feedback_by_price(s,score,obs,4)
    ids=np.zeros(1<<n,dtype=int)
    ids[(1<<combos(n,4)).sum(1)]=np.arange(len(sol['T_table']))
    midcodes=np.take_along_axis(obs,np.searchsorted(s,late),axis=1)@(1<<np.arange(4))
    gain=sol['T_table'][ids[(1<<late).sum(1)],midcodes]
    _,best=conditional_choices(sol['T_table'],n,s,obs)
    cost=e.sum()-e[s].sum()+m[s,obs].sum(1)@product_prob(p[s])
    primal=cost-gain@product_prob(p[s])
    exact_second=cost-best@product_prob(p[s])
    assert low<=sol['value']+1.e-8<=exact_second+2.e-8<=primal+3.e-8
    return dict(lower=low,exact=sol['value'],fixed=sol['static'],price_first=exact_second,
                price_both=primal,lambda_value=lam,mu=mu)


def run_bounds():
    # Strong interaction between mask quality and prices. The full 16-row law
    # is integrated for each block, including all b/c branches.
    rng=np.random.default_rng(782130)
    n=256
    p=rng.uniform(.03,.97,n)
    q=rng.uniform(.03,.97,(n,2))
    e=1.8+rng.uniform(0,2,n)
    m=e[:,None]+rng.uniform(-.65,.35,(n,2))
    shape=(n,2,2,1)
    model=m[:,:,None,None]+rng.uniform(-.45,.35,shape)
    l=model-.36*np.sqrt(TILES/305)+rng.uniform(-.35,.35,(n,2,2,8))
    family=e,m,l,p,q
    blocks=[]
    groups={}
    for b in range(n//16):
        tab=tuple(a[16*b:16*(b+1)] for a in family)
        sol=solve(*tab)
        blocks.append(evaluate_bound(tab,sol))
        msize=(b+1)*16
        if msize in (16,32,64,128,256):
            lo,lam,mu=prices(tuple(v[:msize] for v in family),msize//2,msize//4,193*msize//4)
            hi=sum(d['exact'] for d in blocks)
            assert lo<=hi+1e-8
            groups[msize]=dict(lower=lo/msize,upper=hi/msize,log_gap=float(np.log(hi/lo)),
                               lambda_value=lam,mu=mu)
    # A degenerate law where capacity can be allocated trivially.
    trivial=(np.full(16,3.),np.full((16,2),2.),np.full((16,2,2,8),1.),p[:16],q[:16])
    exact=prices(trivial,8,4,772)[0]
    assert abs(exact-36)<1.e-9
    return dict(groups=groups,blocks=blocks,exact_sanity=exact)


if __name__=='__main__':
    import json
    from pathlib import Path
    result=run_bounds()
    Path('result.json').write_text(json.dumps(result,allow_nan=False,separators=(',',':')))
    print(result['groups'])
