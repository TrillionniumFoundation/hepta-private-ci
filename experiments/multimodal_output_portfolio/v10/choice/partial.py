"""Optimally hedge missing joint observations using a dual pair of linear programs."""
from belief import BITS,TREES,OPEN,ETA,law,tables,np,json
from itertools import combinations
from scipy.optimize import linprog


def scan(mask_order):
    return np.stack([np.prod(1.-2*BITS[:,ix],axis=1) for k in range(mask_order+1)
                      for ix in combinations(range(4),k)])


def hedge(mat,p,order):
    # Min over complete feedback trees' mixtures, max over compatible worlds.
    a=scan(order)
    b=a@p
    t,n=mat.shape
    q=len(a)
    upper=linprog(np.r_[np.zeros(t),b],A_ub=np.c_[mat.T,-a.T],b_ub=np.zeros(n),
        A_eq=np.r_[np.ones(t),np.zeros(q)][None],b_eq=[1.],
        bounds=[(0,None)]*t+[(None,None)]*q,method="highs")
    lower=linprog(np.r_[np.zeros(n),-1.],A_ub=np.c_[-mat,np.ones(t)],b_ub=np.zeros(t),
        A_eq=np.c_[a,np.zeros(q)],b_eq=b,bounds=[(0,None)]*n+[(None,None)],method="highs")
    assert upper.success and lower.success
    z=upper.x[:t].clip(min=0)
    z/=z.sum()
    prices=upper.x[t:]
    ub=float(b@prices+np.max(z@mat-prices@a))
    adv=lower.x[:n]
    # Correct the equality residual and mix with the strictly positive known generating distribution.
    adv=adv+a.T@(b-a@adv)/n
    blend=float(max(0.,np.max(-adv/(p-adv).clip(min=1.e-12),where=adv<0,initial=0)))
    adj=blend+1.e-12
    adv=(1-adj)*adv+adj*p
    assert p.min()>0 and adv.min()>=0 and abs(a@adv-b).max()<1.e-10
    lb=float((mat@adv).min())
    assert -1.e-9<ub-lb<1.e-8
    return dict(robust_ce=float(np.log(ub)/ETA),actual_ce=float(np.log(z@mat@p)/ETA),
                gap=ub-lb,support=int((z>1.e-9).sum()))


def run_partial():
    p,w=law()
    signal,loss=tables(w)
    m=np.exp(ETA*loss)
    a2=scan(2)
    a3=scan(3)
    assert np.max(abs(m-m@a3.T@a3/16))<1.e-12
    assert np.max(abs(m[:,OPEN]-m[:,OPEN]@a2.T@a2/16))<1.e-12
    result=[]
    for y,prior in zip(m,p,strict=True):
        costs=y@prior
        row=dict(known=float(np.log(costs.min())/ETA),open=float(np.log(costs[OPEN].min())/ETA))
        row.update({str(k):hedge(y,prior,k) for k in range(1,4)})
        assert abs(row["known"]-row["3"]["robust_ce"])<1.e-9
        assert row["2"]["robust_ce"]<=row["open"]+1.e-9
        result.append(row)
    # A hidden third-order parity has exactly zero correlation with every two-bit marginal.
    priors=(1+np.array([[-.8],[.8]])*np.prod(1-2*BITS[:,:3],axis=1))/16.
    assert np.allclose(priors@a2.T,np.r_[1.,np.zeros(10)])
    y=np.exp(ETA*tables(np.full((1,4),.25))[1][0])
    cost=priors@y.T
    ids=[np.flatnonzero(row<row.min()+1.e-10) for row in cost]
    assert len(np.intersect1d(*ids))==0
    middle=hedge(y,priors.mean(0),2)
    mean_loss=(cost.mean(0)).min()
    assert mean_loss>cost.min(1).mean()
    return dict(contexts=result,parity=dict(distinct_minimizers=[len(i) for i in ids],
            known_ce=(np.log(cost.min(1))/ETA).tolist(),robust=middle,
            unknown_ce=float(np.log(mean_loss)/ETA),
            regret_moment=float(mean_loss-cost.min(1).mean())))


if __name__=="__main__":
    with open("result.json","w") as f:
        json.dump(run_partial(),f,allow_nan=False,separators=(",",":"))
