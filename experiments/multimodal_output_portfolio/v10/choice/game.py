"""Minimax CE regret with a public within-request signal and unknown dependence."""
from sharing import BITS,OPEN,TREES,ETA,np,law,tables,D,FLIP,START,NEXT,json
from scipy.optimize import linprog


def arrays(p,L):
    raw=np.empty((len(FLIP),len(START),16,len(NEXT)))
    probabilities=np.array([e**D*(1-e)**(4-D) for e in FLIP])
    for h,prob in enumerate(probabilities):
        m=np.exp(ETA*L[OPEN]/4)
        f=np.empty((4,2,3,16))
        for i in range(4):
            for y in (0,1):
                f[i,y]=(m[TREES[OPEN,0]==i]*(BITS[:,i]==y))@prob.T
        for j,plan in enumerate(START):
            t=np.ones((16,len(NEXT),16))
            for b,i in enumerate(plan):
                t*=f[i,BITS[:,b,None],NEXT[None,:,b]]
            raw[h,j]=t@p
    return raw


def best(cost,r):
    v=(r@cost.reshape(len(r),-1)).reshape(cost.shape[1:])
    j=int(v.min(2).sum(1).argmin())
    action=v[j].argmin(1)
    return (j,action.astype("u1").tobytes().hex()),cost[:,j,np.arange(16),action].sum(1)


def optimize(raw,benchmark):
    # A column is the vector of normalized moments under one complete plan.
    cost=raw/np.exp(ETA*benchmark[:,None,None,None])
    d=len(benchmark)
    pool=dict(best(cost,r) for r in np.eye(d))
    opts={"primal_feasibility_tolerance":1.e-10,"dual_feasibility_tolerance":1.e-10}
    for step in range(500):
        z=np.array(list(pool.values())).T
        n=z.shape[1]
        lp=linprog(np.r_[np.zeros(n),1.],A_ub=np.c_[z,-np.ones(d)],b_ub=np.zeros(d),
                   A_eq=np.r_[np.ones(n),0.][None],b_eq=[1],method="highs",options=opts)
        if not lp.success:
            raise RuntimeError(lp.message)
        x=lp.x[:-1].clip(min=0.)
        x/=x.sum()
        r=(-lp.ineqlin.marginals).clip(min=0.)
        r/=r.sum()
        key,values=best(cost,r)
        ub=float(np.max(z@x))
        lb=float(values@r)
        assert lb<=ub+1.e-10
        if ub-lb<1.e-8:
            break
        if key in pool:
            raise ArithmeticError("repeated plan with nonzero gap")
        pool[key]=values
    else:
        raise ArithmeticError("unclosed lower bound")
    active=[[i,t,float(w)] for (i,t),w in zip(pool,x,strict=True) if w>0]
    gap=np.log(z@x)/ETA
    return dict(columns=n,support=active,weights=r.tolist(),regret=gap.tolist(),
                bound=[float(np.log(v)/ETA) for v in (lb,ub)])


def solve_game(reference):
    p,w=law()
    _,L=tables(w)
    output=[]
    for j,(prior,mat,row) in enumerate(zip(p,L,reference,strict=True)):
        raw=arrays(prior,mat)
        for i,q in enumerate(row):
            key=(q["first"],q["route"])
            actual=raw[i,key[0],np.arange(16),np.frombuffer(bytes.fromhex(key[1]),dtype="u1")].sum()
            assert abs(np.exp(ETA*q["shared"])-actual)<1.e-10
        output.append({key:optimize(raw,np.array([r[key] for r in row])) for key in ["shared","private"]})
    return output


if __name__=="__main__":
    from pathlib import Path
    ref=json.loads(Path(__file__).with_name("sharing_results.json").read_text())
    print(json.dumps(solve_game(ref),allow_nan=False,separators=(",",":")))
