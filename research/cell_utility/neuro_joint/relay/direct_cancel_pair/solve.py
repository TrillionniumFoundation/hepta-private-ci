"""Nonlinear proposals, rational verification independent of solver status."""
from fractions import Fraction as F
from functools import lru_cache
import numpy as np
from scipy.optimize import minimize
from ..direct_repeated.study import check
from ..direct_cancel_dual.solve import solve as one, simplex
from ..direct_cancel_dual.bound import UNIT,truth,extremes
from .bound import counts,matrix,verify,payoff,upper,SIGNALS

GOAL = F(1,10**6)
ZERO,ONES = (F(0),F(0)), (F(1),F(1))


def numerical(prior,base,m,p,required,warm,alpha):
    """Search a lower proposal and use rounded inequality multipliers in the dual."""
    e = np.eye(3)[[truth(base,v) for v in counts(m)]]
    freq = np.array(matrix(m),dtype=float)
    price = float(p)
    before = ((e-np.array(prior,dtype=float))**2).sum(axis=1)-price
    def components(x):
        a,b = x[12:14]
        q = x[:12].reshape((6,2))
        q = np.column_stack([q,1-q.sum(axis=1)])
        diff = q[None,:,:]-e[:,None,:]
        risk = (diff*diff).sum(axis=2)
        weights = freq*np.array([1-a,1-b,a,a,b,b])
        return diff,risk,weights
    def constraints(x):
        diff,risk,weight = components(x)
        fees = price*(freq[:,:2]@x[12:14])
        return np.concatenate([before-fees-(weight*risk).sum(axis=1)-x[14],
                                1-x[:12].reshape((6,2)).sum(axis=1)])
    extra = np.zeros((6,15))
    for j in range(6):
        extra[j,2*j:2*j+2] = -1
    def jac(x):
        diff,risk,weight = components(x)
        grad = -2*weight[:,:,None]*(diff[:,:,:2]-diff[:,:,2:])
        renewal = freq[:,:2]*(risk[:,:2]-price)-(freq[:,2:]*risk[:,2:]).reshape((-1,2,2)).sum(axis=2)
        top = np.column_stack([grad.reshape((-1,12)),renewal,-np.ones(len(freq))])
        return np.vstack([top,extra])
    bounds = []
    for prefix in SIGNALS:
        bounds.extend([(0.,1.),(0.,0.) if base or 2 in prefix else (0.,1.)])
    bounds += [(1.,1.) if required else (0.,1.)]*2+[(None,None)]
    start = np.array([*[v for row in warm for v in row[:2]],*alpha,0.],dtype=float)
    start[-1] = min(constraints(start)[:len(freq)])
    target = np.zeros(15)
    target[-1] = -1
    ans = minimize(lambda x:-x[-1],start,jac=lambda x:target,method="SLSQP",
                   bounds=bounds,constraints=dict(type="ineq",fun=constraints,jac=jac),
                   options=dict(maxiter=150,ftol=1.e-13))
    q = tuple(simplex((a,b,1-a-b)) for a,b in ans.x[:12].reshape((6,2)))
    chance = tuple(simplex((a,1-a))[0] for a in ans.x[12:14])
    weights = simplex(ans.multipliers[:len(freq)])
    return (chance,q),weights,int(ans.status),int(ans.nit)


def adversary(prior,base,m,p,required,initial):
    """Alternative proposal for inactive primal faces. Tiny offsets only here."""
    e = np.eye(3)[[truth(base,v) for v in counts(m)]]
    before = ((e-np.array(prior,dtype=float))**2).sum(axis=1)-float(p)
    freq = np.array(matrix(m),dtype=float)
    width = len(freq)
    def evaluate(x):
        joint = (x[:width,None]*freq).T@e+1.e-11
        sums = joint.sum(axis=1,keepdims=True)
        post = joint/sums
        risk = (joint*(1-post)).sum(axis=1)
        derivative = (freq*((post[None,:,:]-e[:,None,:])**2).sum(axis=2)).T
        go = risk[2:].reshape(2,2).sum(axis=1)+float(p)*(x[:width]@freq[:,:2])
        slope = derivative[2:].reshape(2,2,width).sum(axis=1)+float(p)*freq[:,:2].T
        if required:
            return go-x[-2:],np.column_stack([slope,-np.eye(2)])
        values = np.concatenate([risk[:2],go])
        return values-np.tile(x[-2:],2),np.column_stack([np.vstack([derivative[:2],slope]),-np.tile(np.eye(2),(2,1))])
    start = np.array([*initial,0.,0.],dtype=float)
    target = np.r_[before,-1.,-1.]
    result = minimize(lambda x:target@x,start,jac=lambda x:target,method="SLSQP",
                 bounds=[(0.,1.)]*width+[(None,None)]*2,
                 constraints=[dict(type="eq",fun=lambda x:sum(x[:width])-1,
                                   jac=lambda x:np.r_[np.ones(width),0.,0.]),
                              dict(type="ineq",fun=lambda x:evaluate(x)[0],jac=lambda x:evaluate(x)[1])],
                 options=dict(maxiter=300,ftol=1.e-13))
    return simplex(result.x[:width]),int(result.status),int(result.nit)


def regenerate(prior,base,m,mix,warm):
    e = np.eye(3)[[truth(base,v) for v in counts(m)]]
    freq = np.array(matrix(m),dtype=float)
    masses = (np.asarray(mix,dtype=float)[:,None]*freq).T@e
    return tuple(simplex(row) if row.sum()>0 else old for row,old in zip(masses,warm))


def columns(prior,base,m,p,required,policy,dual,low,high):
    """Sequential finite games. No LP residual alone certifies a bound."""
    from scipy.optimize import linprog
    from .bound import response
    options = [policy]
    best_mix = dual
    pay = [tuple(payoff(prior,base,m,p,policy))]
    status = 0
    for steps in range(1,121):
        _,act = response(prior,base,m,p,dual,required)
        options.append(act)
        pay.append(tuple(payoff(prior,base,m,p,act)))
        M = np.asarray(pay,dtype=float).T
        n = M.shape[1]
        game = linprog(np.r_[np.zeros(n),-1.],A_ub=np.column_stack([-M,np.ones(len(M))]),
                       b_ub=np.zeros(len(M)),A_eq=np.array([np.r_[np.ones(n),0.]]),b_eq=[1.],
                       bounds=[(0.,1.)]*n+[(None,None)],method="highs-ds",
                       options=dict(primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9))
        status = int(game.status)
        if not game.success:
            break
        mix = simplex(-game.ineqlin.marginals)
        wts = simplex(game.x[:-1])
        active = [(w,o) for w,o in zip(wts,options) if w]
        rates = tuple(sum(w*o[0][j] for w,o in active) for j in range(2))
        terminal = []
        for j,path in enumerate(SIGNALS):
            follow = len(path)==2
            z = path[0]-1
            mass = rates[z] if follow else 1-rates[z]
            if not mass:
                terminal.append(policy[1][j])
                continue
            weights = [w*(o[0][z] if follow else 1-o[0][z]) for w,o in active]
            terminal.append(simplex(tuple(sum(a*o[1][j][y] for a,(_,o) in zip(weights,active))/mass
                                          for y in range(3))))
        proposal = rates,tuple(terminal)
        a,b = verify(prior,base,m,p,proposal,mix,required)
        if a>low:
            policy,low = proposal,a
        if b<high:
            best_mix,high = mix,b
        dual = mix
        if high-low<=GOAL/10:
            break
    return policy,best_mix,low,high,300+status,steps


def start(prior,base,m,p):
    rec = one(prior,base,m)
    first = rec["policy"][1:]
    later = []
    for i,row in enumerate(first):
        if m==2:
            later.extend((UNIT[2] if base or i else UNIT[1],UNIT[2]))
        else:
            later.extend(one(row,base or i==1,m-1)["policy"][1:])
    weights = [F(0)]*len(counts(m))
    for w,v in zip(rec["weights"],extremes(m)):
        weights[counts(m).index(v)] += w
    arm = (ZERO,first+tuple(later))
    check(min(payoff(prior,base,m,p,arm))==rec["lower"]-p,"single")
    return arm,tuple(weights),rec["lower"]-p,rec["upper"]-p


@lru_cache(maxsize=8192)
def solve(prior,base,m,p):
    arm,weights,low,high = start(prior,base,m,p)
    result = {"one":dict(policy=arm,weights=weights,lower=low,upper=high,attempts=())}
    for required in (True,False):
        attempts = []
        if required:
            policy,dual,lower,ceiling = None,None,None,None
            warm = arm[1]
        else:
            comp = result["two"]
            policy,lower = (arm,low) if low>=comp["lower"] else (comp["policy"],comp["lower"])
            dual = min((weights,comp["weights"]),key=lambda v:upper(prior,base,m,p,v,False))
            ceiling = upper(prior,base,m,p,dual,False)
            warm = arm[1][:2]+comp["policy"][1][2:]
        for alpha in ((ONES,) if required else ((F(1,2),)*2,ONES,ZERO)):
            if ceiling is not None and ceiling-lower<=GOAL/10:
                break
            proposal,mix,status,steps = numerical(prior,base,m,p,required,warm,alpha)
            attempts.append((status,steps))
            a,b = verify(prior,base,m,p,proposal,mix,required)
            if lower is None or a>lower:
                policy,lower = proposal,a
            if ceiling is None or b<ceiling:
                dual,ceiling = mix,b
        if ceiling-lower>GOAL/10:
            mix,status,steps = adversary(prior,base,m,p,required,dual)
            attempts.append((100+status,steps))
            val = upper(prior,base,m,p,mix,required)
            if val<ceiling:
                ceiling,dual = val,mix
        if ceiling-lower>GOAL/10:
            start_rows = regenerate(prior,base,m,dual,warm)
            proposal,mix,status,steps = numerical(prior,base,m,p,required,start_rows,ONES if required else (.5,.5))
            attempts.append((200+status,steps))
            a,b = verify(prior,base,m,p,proposal,mix,required)
            if a>lower:
                policy,lower = proposal,a
            if b<ceiling:
                dual,ceiling = mix,b
        if ceiling-lower>GOAL/10:
            policy,dual,lower,ceiling,status,steps = columns(prior,base,m,p,required,policy,dual,lower,ceiling)
            attempts.append((status,steps))
        check(verify(prior,base,m,p,policy,dual,required)==(lower,ceiling),"final witnesses")
        name = "two" if required else "adaptive"
        result[name] = dict(policy=policy,weights=dual,lower=lower,upper=ceiling,attempts=tuple(attempts))
    return result
