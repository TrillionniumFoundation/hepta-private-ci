"""Column generation with hard resource constraints on every trajectory
and moment ceilings for each request group in conditional expectation.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
from recourse import derivative, solve, conditional_choices, bits
from sweep import screen


def cost_of(plan,table,raw):
    de,dm,dl,_,_=derivative(*table,plan)
    e,m,l=raw[:3]
    return de*e+(dm*m).sum(1)+(dl*l).sum((1,2,3))


def slice_rows(tab,idx):
    return tuple(x[idx] for x in tab)


def fixed(tab,plan):
    e,m,l,p,q=tab
    s,t=plan['fixed_S'],plan['fixed_T']
    costs=e.copy()
    costs[s]=m[s,0]+p[s]*(m[s,1]-m[s,0])
    small=slice_rows(tab,t)
    local=solve(*small,h=4)
    costs[t]=cost_of(local,small,small)
    assert abs(costs.sum()-plan['static'])<1.e-9
    return costs,dict(kind='fixed',S=s.tolist(),T=t.tolist())


def oracle(tab,weight):
    e,m,l,p,q=tab
    assert np.min(weight)>=1.
    tilt=e*weight,m*weight[:,None],l*weight[:,None,None,None],p,q
    result=screen(tilt,prices=(0.,.0001,.0006))
    assert result['finished']
    s=np.array(result['S'])
    cond=slice_rows(tilt,s)
    local=solve(*cond,h=8)
    costs=e.copy()
    costs[s]=cost_of(local,cond,slice_rows(tab,s))
    assert np.isclose(costs@weight,result['value'],atol=1.e-8,rtol=1.e-10)
    choices=s[conditional_choices(local['T_table'],8,np.arange(8),bits(8))[0]]
    return costs,dict(kind='responsive',S=s.tolist(),weight=weight.tolist(),
                      T_sha=hashlib.sha256(choices.astype('u1').tobytes()).hexdigest())


def column_generation(tab,groups,rounds=80):
    from scipy.optimize import linprog
    # The group labels and the conditional thresholds are known at the root.
    pre=solve(*tab)
    baseline,desc=fixed(tab,pre)
    g=np.asarray(groups)
    assert set(g)==set(range(4))
    def totals(c):
        return np.bincount(g,c,minlength=4)
    b=totals(baseline)
    columns=[b]
    policies=[desc]
    first=None
    trajectory=[]
    for _ in range(rounds):
        matrix=np.stack(columns,axis=1)
        result=linprog(matrix.sum(0),A_ub=matrix,b_ub=b,
                A_eq=np.ones((1,len(columns))),b_eq=[1],bounds=(0,None),method='highs',
                options={'primal_feasibility_tolerance':1.e-9,'dual_feasibility_tolerance':1.e-9})
        assert result.success
        lam=np.maximum(0.,-result.ineqlin.marginals)
        if len(columns)==1:
            lam=np.zeros(4)
        coeff=1.+lam[g]
        c,policy=oracle(tab,coeff)
        col=totals(c)
        if first is None:
            first=col
            assert abs(first.sum()-pre['value'])<1.e-8
        low=float(c@coeff-b@lam)
        high=float(result.fun)
        assert low<=high+1.e-8
        trajectory.append([low,high])
        if high-low<1.e-8:
            active=np.flatnonzero(result.x>0.)
            assert len(active)<=len(b)+1
            assert abs(result.x[active].sum()-1.)<1.e-9
            y=matrix@np.where(result.x>0.,result.x,0.)
            assert (y<=b+1.e-8).all() and abs(y.sum()-high)<1.e-8
            return dict(fixed=b.tolist(),unconstrained=first.tolist(),protected=y.tolist(),
                        prices=lam.tolist(),bounds=trajectory,
                        mixture=[dict(probability=float(result.x[j]),costs=columns[j].tolist(),
                                      plan=policies[j]) for j in active])
        assert not any(np.max(abs(x-col))<1.e-10 for x in columns)
        columns.append(col)
        policies.append(policy)
    raise ArithmeticError('bounds did not meet')


def run():
    here=Path(__file__).resolve().parent
    tab=tuple(np.array(x) for x in json.loads((here.parent/'recursive/certify_input.json').read_bytes()))
    out=[]
    for seed in (None,9023,9024,9025):
        t=tab
        if seed is not None:
            rng=np.random.default_rng(seed)
            p=rng.uniform(.1,.9,16)
            q=rng.uniform(.1,.9,(16,2))
            e=rng.uniform(2.,3.,16)
            m=e[:,None]+rng.uniform(-.55,.3,(16,2))
            l=m[:,:,None,None]+rng.uniform(-.45,.3,(16,2,2,1))+rng.uniform(-.04,.04,(16,2,2,8))
            t=e,m,l,p,q
        g=np.arange(16)%4
        out.append(dict(seed=seed,**column_generation(t,g)))
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=='__main__':
    run()
