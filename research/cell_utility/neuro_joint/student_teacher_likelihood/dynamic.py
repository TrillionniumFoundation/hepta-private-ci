"""Optimistic convex Bellman calculation plus independent downward mass propagation."""
from fractions import Fraction as Q

from . import grid as g

S,N,M,check=g.S,g.N,g.M,g.check
LOCAL,ASK,USE=0,1,2


def mul(left,right):
    # Kronecker substitution for nonnegative coefficients. No carry between digits.
    check(left and right and min(left)>=0 and min(right)>=0)
    upper=max(left)*max(right)*min(len(left),len(right))
    if upper==0:
        return [0]*(len(left)+len(right)-1)
    width=max(1,(upper.bit_length()+7)//8)
    def packed(row):
        return int.from_bytes(b"".join(v.to_bytes(width,"little") for v in row),"little")
    length=width*(len(left)+len(right)-1)
    raw=(packed(left)*packed(right)).to_bytes(length,"little")
    out=[int.from_bytes(raw[i:i+width],"little") for i in range(0,length,width)]
    check(sum(out)==sum(left)*sum(right))
    return out


def optimize(model):
    k,total=model["k"],model["total"]
    ratios=model["points"]
    # ceil(S*pi_j), where pi_j is probability under the null after the split
    masses=[g.ceil(model["atoms"][j]*S/total) for j in range(-2*k,2*k+1)]
    high_h,high_i=model["high"]
    tail=[g.ceil(S*(ratios[j]*high_h-high_i)/total) for j in range(-k,k+1)]
    check(min(tail)>=0)
    onset=[g.ceil((ratios[j]-1)*S) for j in range(-3*k,3*k+1)]
    future=None
    policy=[]
    for t in range(M,-1,-1):
        m=N-t
        if future is not None:
            # Input u is indexed -3k,...,3k. Reverse the -2k,...,2k kernel.
            extended=[0]*(2*k)+future+[(m-1)*w for w in onset[4*k+1:]]
            check(len(extended)==6*k+1)
            columns=mul(extended,masses[::-1])
        values=[]
        actions=[]
        for index in range(2*k+1):
            accept=m*onset[index+2*k]
            best,action=(accept,USE) if accept>0 else (0,LOCAL)
            if future is not None and 0<index<2*k:
                expected=(columns[index+4*k]+S-1)//S
                ask=-S+expected+(m-1)*tail[index]
                if ask>best:
                    best,action=ask,ASK
            check(best>=0)
            actions.append(action)
            values.append(best)
        policy.append(bytes(actions))
        future=values
    encoded=b"".join(reversed(policy))
    return encoded,Q(future[k],S)


def rates(masses,total):
    check(min(masses)>=0 and sum(masses)==total)
    return [S*v//total for v in masses]


def trace(policy,k,measurements):
    check(len(measurements)>=M and len(policy)==(M+1)*(2*k+1))
    remaining=[0]*(2*k+1)
    remaining[k]=S
    accepted=[0]*(M+1)
    rejected=[0]*(M+1)
    for t in range(M+1):
        pending=[]
        for j,mass in enumerate(remaining):
            mode=policy[t*(2*k+1)+j]
            check(mode in (LOCAL,ASK,USE))
            if mode==USE:
                accepted[t]+=mass
            elif mode==LOCAL:
                rejected[t]+=mass
            else:
                check(t<M and 0<j<2*k)
            pending.append(mass if mode==ASK else 0)
        if t<M:
            measure=measurements[t]
            check(min(measure)>=0 and sum(measure)<=S and len(measure)==4*k+1)
            full=mul(pending,measure)
            # All values outside [-K,K] terminate at once on the next step.
            rejected[t+1]+=sum(full[:2*k])//S
            accepted[t+1]+=sum(full[4*k+1:])//S
            remaining=[v//S for v in full[2*k:4*k+1]]
    missed=S-sum(accepted)-sum(rejected)
    check(0<=missed<=M*(6*k+4))
    return accepted,rejected,missed


def summary(trace,epsilon,change=None):
    accepted,rejected,missing=trace
    check(sum(accepted)+sum(rejected)+missing==S)
    pilot=sum(t*(a+r) for t,(a,r) in enumerate(zip(accepted,rejected,strict=True)))
    active=sum((N-t)*a for t,a in enumerate(accepted))
    def bounds(amount,limit):
        lo=max(Q(0),Q(amount,S)-limit*M*epsilon)
        hi=min(Q(limit),Q(amount+limit*missing,S)+limit*M*epsilon)
        check(0<=lo<=hi<=limit)
        return lo,hi
    costs=dict(declare=bounds(sum(accepted),1),active=bounds(active,N),sent=bounds(pilot+active,N),
               pilot=bounds(pilot,M))
    if change is not None:
        check(0<change<N)
        post=sum((N-max(t,change))*a for t,a in enumerate(accepted))
        earlier=active-post
        costs.update(after=bounds(post,N-change),before=bounds(earlier,change))
    return costs
