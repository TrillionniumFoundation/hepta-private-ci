"""Sharp pathwise Brier improvements on the specified independent support."""
from fractions import Fraction as F
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_tail.solve import run
from ..direct_cancel_value.value import posterior
from ..direct_repeated.study import check

RULES = ("none","one","project","adaptive","full","safe1","safe2","safe","short")


def feasible(base,m,path):
    """D=0, N=1, C=2. Labels use referral=0, decline=1, confirm=2."""
    check(len({k for k,v in path})==len(path)<=m and all(0<=k<m and 0<=v<=2 for k,v in path),"prefix")
    known = {v for k,v in path}
    if 0 in known:
        return (0,)
    special = base or 2 in known
    if len(path)==m:
        return (2,) if special else (1,)
    return (0,2) if special else (0,1,2)


def project(prior,allowed):
    check(sum(prior)==1 and min(prior)>=0 and allowed,"distribution")
    shift = sum((p for i,p in enumerate(prior) if i not in allowed),F(0))/len(allowed)
    updated = tuple(p+shift if i in allowed else F(0) for i,p in enumerate(prior))
    value = sum((x-y)**2 for x,y in zip(updated,prior,strict=True))
    return updated,value


def minimum(prior,allowed,m,h,price):
    check(0<=h and price>=0 and m>0,"budget")
    check(project(prior,allowed)[0]==prior,"initial support")
    if h<m:
        return F(0)
    return max(F(0),min(loss(prior,LABELS[y]) for y in allowed)-m*price)


def reserve(action):
    if action.first is None:
        return 0
    return 1+int(action.normal is not None or action.cancel is not None)


def act(base,legs,order,program,rule,price,ask):
    m = len(legs)
    prior = posterior(base,legs,1)
    allowed = feasible(base,m,())
    check(sorted(order)==list(range(m)) and rule in RULES,"request")
    guarantee = None
    if rule in ("one","project","adaptive"):
        a = program["one" if rule=="project" else rule]
        prepay = reserve(a)
        path,answer = run(base,legs,a,ask)
        if rule=="project":
            answer,_ = project(prior,feasible(base,m,path))
    else:
        h = {"none":0,"safe1":1,"safe2":2}.get(rule,m)
        buy = rule=="full"
        if not buy:
            guarantee = minimum(prior,allowed,m,h,price)
            buy = guarantee>0
        path,answer = (),prior
        prepay = m if buy else 0
        if buy:
            for i in order:
                path += ((i,ask(i)),)
                options = feasible(base,m,path)
                answer,delta = project(prior,options)
                if len(options)==1 or rule=="short" and delta-price*len(path)>=guarantee:
                    break
    options = feasible(base,m,path)
    bound = min(loss(prior,LABELS[y])-loss(answer,LABELS[y]) for y in options)-price*len(path)
    if guarantee is not None:
        check(bound>=guarantee,"unpaid commitment")
    check(len(path)<=prepay,"overspend")
    return dict(prior=prior,path=path,answer=answer,actual_bound=bound,guarantee=guarantee,
                prepay=prepay,support=options)
