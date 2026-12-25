"""Exact optimization of one common root-mixture weight under two-law budgets."""
from fractions import Fraction as F
from itertools import product
from collections import Counter

ALPHA, GAMMA, COST = F(19,20), F(1,4), F(1,100)
COUNTS = Counter()


def stats(distribution, calls):
    COUNTS['complete_saved_distribution_statistics'] += 1
    assert sum(distribution.values(), F(0)) == 1 and all(p > 0 for p in distribution.values())
    mean = sum((r*p for r,p in distribution.items()),F(0))
    risks = {eta: eta+sum((p*max(-r-eta,F(0)) for r,p in distribution.items()),F(0))/(1-ALPHA)
             for eta in {-r for r in distribution}}
    risk = min(risks.values())
    return {'mean':mean,'CVaR':risk,'calls':calls,'J':mean-GAMMA*risk-COST*calls}


def law_model(parent, safe, global_policy):
    COUNTS['law_models_built'] += 1
    pm, pn = parent; sm, sn = safe; gm, gn = global_policy
    base, left, right = stats(pm,pn), stats(sm,sn), stats(gm,gn)
    knots = sorted({-r for r in sm}|{-r for r in gm})
    lines = []
    for eta in knots:
        COUNTS['affine_CVaR_threshold_lines'] += 1
        a = eta+sum((p*max(-r-eta,F(0)) for r,p in sm.items()),F(0))/(1-ALPHA)
        b = eta+sum((p*max(-r-eta,F(0)) for r,p in gm.items()),F(0))/(1-ALPHA)
        lines.append((eta,a,b-a))
    return {'parent':base,'safe':left,'global':right,'lines':lines,
            'mean_intercept':left['mean'],'mean_slope':right['mean']-left['mean'],
            'calls_intercept':sn,'calls_slope':gn-sn}


def evaluate(model, t):
    COUNTS['mixture_metric_queries'] += 1
    COUNTS['affine_risk_line_evaluations'] += len(model['lines'])
    assert 0 <= t <= 1
    mean = model['mean_intercept']+t*model['mean_slope']
    calls = model['calls_intercept']+t*model['calls_slope']
    risk = min(a+b*t for _,a,b in model['lines'])
    return {'mean':mean,'CVaR':risk,'calls':calls,'J':mean-GAMMA*risk-COST*calls}


def interval(inequalities):
    """Intersect a*t+b<=0 with [0,1], exactly, including boundary equality."""
    lo, hi = F(0), F(1)
    COUNTS['interval_intersections_started'] += 1
    for a,b in inequalities:
        COUNTS['linear_inequalities_processed'] += 1
        if not a:
            if b>0:return None
        elif a>0: hi=min(hi,-b/a)
        else:lo=max(lo,-b/a)
    return None if lo>hi else (lo,hi)


def hard_budgets(model,t):
    v,b=evaluate(model,t),model['parent']
    return v['mean']>=b['mean'] and v['CVaR']<=b['CVaR'] and v['calls']<=b['calls']


def solve(models, grid):
    COUNTS['finite_family_optimizations_started'] += 1
    assert len(models)==2 and type(grid) is int and grid>0
    common=[]
    for m in models:
        common.extend(((-m['mean_slope'],m['parent']['mean']-m['mean_intercept']),
                       (m['calls_slope'],m['calls_intercept']-m['parent']['calls'])))
    segments=[];continuous=set();integers=set();infeasible=0
    for i,j in product(range(len(models[0]['lines'])),range(len(models[1]['lines']))):
        inequalities=list(common)
        for m,index in zip(models,(i,j)):
            _,a,b=m['lines'][index]
            inequalities.append((b,a-m['parent']['CVaR']))
        bounds=interval(inequalities)
        if bounds is None:
            infeasible+=1;segments.append({'eta_indices':[i,j],'bounds':None});continue
        lo,hi=bounds
        low=-((-lo.numerator*grid)//lo.denominator)
        high=(hi.numerator*grid)//hi.denominator
        continuous.update((lo,hi))
        if low<=high:integers.update((low,high))
        segments.append({'eta_indices':[i,j],'bounds':bounds,'grid_endpoints':[low,high] if low<=high else []})
    assert continuous and integers
    assert all(all(hard_budgets(m,t) for m in models) for t in continuous)
    assert all(all(hard_budgets(m,F(k,grid)) for m in models) for k in integers)
    # For each feasible interval, J is a maximum of affine functions and thus
    # convex. A maximum is attained at an interval endpoint (on either grid).
    best_continuous=max(continuous,key=lambda t:(evaluate(models[0],t)['J'],-t))
    best_integer=max(integers,key=lambda k:(evaluate(models[0],F(k,grid))['J'],-k))
    COUNTS['finite_family_optimizations_completed'] += 1
    return {'segments':segments,'infeasible_segments':infeasible,
            'continuous_points':sorted(continuous),'grid_points':sorted(integers),
            'continuous_optimum':best_continuous,'grid_optimum_integer':best_integer,
            'grid_denominator':grid}


def gates(model,t):
    v,b=evaluate(model,t),model['parent']
    q={'mean_not_lower':v['mean']>=b['mean'],'CVaR_not_higher':v['CVaR']<=b['CVaR'],
       'calls_not_higher':v['calls']<=b['calls'],'J_strictly_higher':v['J']>b['J']}
    q['all_four']=all(q.values())
    return q


def choose_policy(k, uniform48):
    """One independent uniform 48-bit word, once per root; no per-state mixing."""
    assert type(k) is int and 0<=k<=1<<48
    assert type(uniform48) is int and 0<=uniform48<1<<48
    COUNTS['pure_threshold_calls'] += 1
    return 'global' if uniform48<k else 'safe'
