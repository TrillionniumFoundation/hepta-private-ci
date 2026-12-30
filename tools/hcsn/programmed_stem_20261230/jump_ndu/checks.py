"""Finite-grid qualification, action observability, and out-of-domain witnesses."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import combinations,product
from math import exp
from kernel import (ACTIONS, I, ONE, P, PROFILES, Term, ZERO, check, h, inverse_proposal,
                    largest, moments, reward, run_grid, sqrt_box)

BASE = 10**21


def numeral(x,upper):
    # Directed decimal print, including negative numbers.
    x=F(x)
    n=x.numerator*BASE
    m=-(-n//x.denominator) if upper else n//x.denominator
    a,b=divmod(abs(m),BASE)
    return (("-" if m<0 else "")+str(a)+"."+str(b).zfill(21)).rstrip("0").rstrip(".")


def box(x):
    return [numeral(x.lo,False), numeral(x.hi,True)]


def ceiling(x):
    return numeral(x,True)


def floor(x):
    return numeral(x,False)


def root(rhs,step):
    x=inverse_proposal(rhs,step)
    e=h(x,step).sub(rhs).mag/(1+P.kappa*step)
    return I(x-e,x+e)


def pure(mean,var,run,step,beta=ONE):
    rhs=sqrt_box(1+var/step).scale(-beta*step).shift(mean+step*(run+beta))
    return root(rhs,step)


def domain():
    zero=(((ZERO,ZERO),),((ZERO,ZERO),))
    admissible=[
        (P,Term,ONE),
        (replace(P,M=ZERO,R=ZERO,actions=zero),(ZERO,ZERO),ONE),
        (replace(P,R=ONE,lam=ZERO),Term,ONE),
        (replace(P,beta=ZERO,lam=ZERO,actions=zero),Term,ONE),
        (replace(P,actions=(((F(2),ZERO),),zero[1])),Term,F(1,2)),
    ]
    for profile,g,step in admissible:
        profile.validate(g,step)
    bad={
        "negative_jump":(replace(P,actions=(((F(-1),ZERO),),zero[1])),Term,ONE),
        "negative_stay":(replace(P,actions=(((F(2),ZERO),),zero[1])),Term,ONE),
        "positive_utility":(replace(P,actions=(((ONE,ONE),),zero[1])),Term,ONE),
        "empty_action_row":(replace(P,actions=((),zero[1])),Term,ONE),
        "beta_above_limit":(replace(P,beta=F(101,100)),Term,ONE),
        "negative_beta":(replace(P,beta=-ONE),Term,ONE),
        "zero_kappa":(replace(P,rho=P.lam),Term,ONE),
        "R_too_high":(replace(P,R=ONE),Term,ONE),
        "terminal_outside":(P,(F(-2),ZERO),ONE),
        "step_zero":(P,Term,ZERO),
        "step_above_profile":(P,Term,F(3,2)),
        "binary_float":(P,Term,1.),
    }
    failed=[]
    for name,(profile,g,step) in bad.items():
        try:
            profile.validate(g,step)
        except ValueError:
            failed.append(name)
        else:
            raise AssertionError(name)
    mu,v,b,gamma=moments(-ONE,ZERO,F(1,10**18),ONE)
    rare=pure(mu,v,ZERO,ONE).sub(pure(-ONE,ZERO,ZERO,ONE))
    # A root proposal accurate to 2^-50 cannot separate probability 10^-18.
    # Prove positive displacement directly by the common inverse derivative.
    rare_rhs=sqrt_box(1+v).scale(-ONE).shift(mu+2)
    check(rare_rhs.lo>0)
    rare_change=I(rare_rhs.lo/(1+P.rho+P.lam),rare_rhs.hi/(1+P.kappa))
    check(moments(-ONE,ZERO,ONE,ONE)[1]==moments(-ONE,ZERO,ZERO,ONE)[1]==0)
    # Beyond beta M <= 1, increasing a successor value can reduce the backup.
    reversed_values=[]
    for other in (F(-1,10),ZERO):
        m,s,*_=moments(-ONE,other,F(1,8),ONE)
        reversed_values.append(pure(m,s,ZERO,ONE,F(2)))
    check(reversed_values[0].lo>reversed_values[1].hi)
    # r = -1 on a constant -1 continuation violates closure when lambda = 1/4.
    check(h(-ONE,ONE).lo > -2)
    return dict(admitted=len(admissible),refused=failed,rare_p="1/10^18",
                rare_displacement_by_inverse=box(rare_change),
                rare_coarse_root_difference=box(rare),zero_variance_endpoints=True,
                beta_2_increasing_successor=list(map(box,reversed_values)),
                outside_R_root_is_below_minus_one=True)


def grid():
    xs=list(product([F(-k,8) for k in range(9)],repeat=2))
    out=[]
    for step in (ONE,F(1,8),F(1,512)):
        P.validate(Term,step)
        alpha=1/(1+P.kappa*step)
        y=[]
        moments_checked=0
        for x in xs:
            intervals=[]
            for i,row in enumerate(ACTIONS):
                rhs=largest([reward(a,x[1-i]-x[i],step) for a in row]).scale(step).shift(x[i])
                intervals.append(root(rhs,step))
                for q,_ in row:
                    moments(x[i],x[1-i],q,step)
                    moments_checked+=1
            check(all(-ONE<=t.lo<=t.hi<=ZERO for t in intervals))
            y.append(intervals)
        ratios=ZERO
        comparable=0
        for j,k in combinations(range(len(xs)),2):
            norm=max(abs(b-a) for a,b in zip(xs[j],xs[k]))
            diff=[b.sub(a) for a,b in zip(y[j],y[k])]
            ratios=max(ratios,max(x.mag for x in diff)/norm)
            if all(b<=a for a,b in zip(xs[j],xs[k])):
                comparable+=1
                check(all(x.hi<=0 for x in diff))
        check(ratios <= alpha)
        out.append(dict(step=str(step),points=len(xs),ordered_distinct_pairs=comparable,
                        contraction_pairs=len(xs)*(len(xs)-1)//2,
                        observed_ratio_upper=ceiling(ratios),theorem_upper=str(alpha),
                        moment_identities=moments_checked))
    return out


def alternatives():
    # Two one-step costs, each classified using the exact original criterion.
    ans=[]
    for gap in (F(9,20),F(12,25)):
        roots={}
        decisions={}
        for mode in PROFILES:
            raw=[reward(a,-gap,ONE,mode) for a in ACTIONS[1]]
            roots[mode]=[root(r,ONE) for r in raw]
            j=int(raw[1].lo>raw[0].hi)
            check(raw[j].lo>raw[1-j].hi)
            decisions[mode]=j
        good=decisions["exact"]
        other=roots["exact"][1-good]
        cost=roots["exact"][good].sub(other)
        check(cost.lo>0)
        ans.append(dict(gap=str(gap),decisions=decisions,wrong_action_loss=box(cost),
                        values={k:list(map(box,v)) for k,v in roots.items()}))
    check(ans[0]["decisions"]["exact"]!=ans[0]["decisions"]["gamma_only"])
    check(ans[1]["decisions"]["exact"]!=ans[1]["decisions"]["no_risk"])
    return ans


def visibility():
    # Two actions, equal weights. No fees in the random continuation.
    out={}
    for name,means,rates in (
        ("different_jumps",(-ONE,ZERO),(ZERO,ZERO)),
        ("different_prices",(F(-1,2),F(-1,2)),(F(-1,2),ZERO)),
    ):
        vals=[pure(x,ZERO,r,ONE) for x,r in zip(means,rates)]
        seen=vals[0].add(vals[1]).scale(F(1,2))
        mean=sum(means)/2
        run=sum(rates)/2
        between=sum((m-mean)**2 for m in means)/2
        mixed=pure(mean,between,run,ONE)
        wrong=pure(mean,ZERO,run,ONE)
        best=largest(vals)
        check(mixed.hi<best.lo)
        if name=="different_jumps":
            check(mixed.hi<seen.lo and mixed.hi<wrong.lo)
        else:
            check(seen.hi<mixed.lo)
        out[name]=dict(known_action_conditional_values=list(map(box,vals)),
                       external_mean_of_conditional_values=box(seen),
                       mixed_once=box(mixed),omitting_between_variance=box(wrong),
                       between_variance=str(between),best_pure=box(best))
    # Additional information test: both states have the same two possible
    # actions. State 0 charges a premium for action 1. A 50/50 PRIOR average
    # of per-state NDU scores is explicit; this is not a filtered-state NDU.
    v=(F(-1,5),ZERO)
    delta=F(1,2)
    rows=(((F(1,2),F(-1,4)),(F(1,2),F(-1,2))),ACTIONS[1])
    replace(P,actions=rows).validate(v,delta)
    scores=[]
    for i,row in enumerate(rows):
        scores.append([root(reward(a,v[1-i]-v[i],delta).scale(delta).shift(v[i]),delta)
                       for a in row])
    visible=largest(scores[0]).add(largest(scores[1])).scale(F(1,2))
    fixed=largest([a.add(b).scale(F(1,2)) for a,b in zip(*scores)])
    check(visible.lo>fixed.hi)
    out["state_signal"] = dict(known_state=box(visible),one_precommitted_action=box(fixed),
                               information_gap=box(visible.sub(fixed)),
                               scores=[list(map(box,row)) for row in scores])
    return out


def bias():
    # Single-state section 8 example with M=rho=T=1, lambda=beta=0.
    out={}
    for n in (2,32,512):
        h=F(1,n)
        a=1/(1+h)
        b=F(1,8)*h*(1-a**n)/(1-a)
        check(-a**n/2+b<0)
        out[n]=dict(coherent_step_bias=ceiling(b),quadratic_step_bias=ceiling(h*b))
    return out


def readiness():
    # No inverse of an empirical rate fitted here. Find the fixed mathematical
    # drive in [-1,.825] giving the preselected low rate.
    lo,hi=-1.,.825
    def hit(x):
        z=.825-x
        return (.625+.5*z)*exp(-2*z)
    for _ in range(70):
        m=(lo+hi)/2
        if hit(m)<.125:
            lo=m
        else:
            hi=m
    return dict(low_drive_approx=(lo+hi)/2,high_drive=.825,
                hit_at_low_approx=hit((lo+hi)/2),hit_at_high=hit(.825))

def histories():
    # Enumerate all deterministic policy trees at N=4, including dependence
    # on previously observed states. Every next state has nonzero probability.
    step=F(1,2)
    trees=[[I(v,v)] for v in Term]
    counts=[]
    for _ in range(4):
        new=[[],[]]
        for i,row in enumerate(ACTIONS):
            for rate,u,w in product(row,trees[0],trees[1]):
                def endpoint(x):
                    rhs=reward(rate,x[1-i]-x[i],step).scale(step).shift(x[i])
                    return root(rhs,step)
                lo=endpoint((u.lo,w.lo))
                hi=endpoint((u.hi,w.hi))
                check(-ONE<=lo.lo<=hi.hi<=ZERO)
                new[i].append(I(lo.lo,hi.hi))
        trees=new
        counts.append(list(map(len,trees)))
    v,e,*_=run_grid(4)
    gaps=[]
    for i,row in enumerate(trees):
        ranked=sorted(row,key=lambda x:x.lo,reverse=True)
        gap=ranked[0].lo-max(x.hi for x in ranked[1:])
        check(gap>0 and ranked[0].lo<=v[i]+e and ranked[0].hi>=v[i]-e)
        gaps.append(floor(gap))
    return dict(tree_counts_by_depth=counts, value_enclosures=[box(largest(r)) for r in trees],
                runner_up_gap_lower=gaps, overlaps_markov_intervals=True)
