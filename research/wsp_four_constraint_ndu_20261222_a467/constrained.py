"""Exact finite DAG pooled-risk bounds; floating LP provides proposals only."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations
import math

def require(ok, message):
    if not ok: raise ValueError(message)

def dot(a,b): return sum((x*y for x,y in zip(a,b)),F(0))

def cvar(pmf,beta):
    require(0 < beta <= 1 and sum(pmf.values())==1,'CVaR domain')
    left,total=beta,F(0)
    for r,p in sorted(pmf.items()):
        take=min(left,p); total-=take*r; left-=take
        if not left: break
    require(left==0,'full tail')
    return total/beta

def measure(model,policy):
    require(len(policy)==len(model['actions']),'complete policy')
    mass=[F(0)]*len(policy); mass[0]=F(1)
    pmf,calls,completion=defaultdict(F),F(0),F(0)
    for i,p0 in enumerate(mass):
        require(policy[i] in model['actions'][i],'legal policy')
        if not p0: continue
        calls+=p0; rule=model['actions'][i][policy[i]]
        if 'terminal' in rule:
            require(sum(p for p,r in rule['terminal'])==1,'terminal mass')
            completion+=p0*int(policy[i] in (4,5))
            for p,r in rule['terminal']:
                require(p>=0,'positive probability'); pmf[r]+=p0*p
        else:
            require(sum(p for p,j in rule['edges'])==1,'edge mass')
            for p,j in rule['edges']:
                require(p>=0 and j>i,'acyclic positive edge'); mass[j]+=p0*p
    require(sum(pmf.values())==1,'complete PMF')
    return dict(pmf),calls,completion

def column(models,weights,policies):
    require(len(models)==len(weights)==len(policies),'world lengths')
    require(sum(weights)==1 and all(w>0 for w in weights),'world weights')
    pmf,calls,completion=defaultdict(F),F(0),F(0)
    for m,w,policy in zip(models,weights,policies):
        d,n,q=measure(m,policy); calls+=w*n; completion+=w*q
        for r,p in d.items(): pmf[r]+=w*p
    mean=sum((r*p for r,p in pmf.items()),F(0))
    return {'policies':tuple(tuple(p) for p in policies),'pmf':dict(pmf),
            'mean':mean,'calls':calls,'completion':completion,'g':(mean,completion,-calls)}

def surrogate(col,eta,kappa,cost,beta):
    return (col['mean']-cost*col['calls']-kappa*eta
            -kappa/beta*sum((p*max(-r-eta,F(0)) for r,p in col['pmf'].items()),F(0)))

def actual(col,kappa,cost,beta):
    return col['mean']-cost*col['calls']-kappa*cvar(col['pmf'],beta)

def pricing(models,weights,eta,kappa,cost,beta,multipliers,bounds):
    require(kappa>=0 and cost>=0 and 0<beta<=1,'objective domain')
    require(len(multipliers)==len(bounds)==3,'three expectation constraints')
    require(all(isinstance(x,F) and x>=0 for x in multipliers),'exact nonnegative multipliers')
    lm,lq,ln=multipliers; policies,roots=[],[]
    for model in models:
        values=[F(0)]*len(model['actions']); policy=[None]*len(values)
        for i in range(len(values)-1,-1,-1):
            for a,rule in sorted(model['actions'][i].items()):
                if 'terminal' in rule:
                    value=-(cost+ln)+lq*int(a in (4,5))
                    value+=sum((p*((1+lm)*r-kappa/beta*max(-r-eta,F(0))) for p,r in rule['terminal']),F(0))
                else: value=-(cost+ln)+sum((p*values[j] for p,j in rule['edges']),F(0))
                if policy[i] is None or value>values[i]: values[i],policy[i]=value,a
            require(policy[i] is not None,'nonempty actions')
        policies.append(tuple(policy)); roots.append(values[0])
    col=column(models,weights,policies)
    upper=dot(weights,roots)-dot(multipliers,bounds)-kappa*eta
    require(upper==surrogate(col,eta,kappa,cost,beta)+dot(multipliers,tuple(x-b for x,b in zip(col['g'],bounds))),
            'DP/full PMF identity')
    return upper,col

def linear_solve(matrix,rhs):
    n=len(rhs); require(len(matrix)==n and all(len(row)==n for row in matrix),'square system')
    a=[[F(v) for v in row]+[F(y)] for row,y in zip(matrix,rhs)]
    for j in range(n):
        pivot=next((i for i in range(j,n) if a[i][j]),None)
        if pivot is None: return None
        a[j],a[pivot]=a[pivot],a[j]; d=a[j][j]; a[j]=[x/d for x in a[j]]
        for i in range(n):
            if i!=j and a[i][j]:
                d=a[i][j]; a[i]=[x-d*y for x,y in zip(a[i],a[j])]
    return [row[-1] for row in a]

def mix(columns,support,coefficients):
    require(len(support)==len(coefficients) and sum(coefficients)==1,'mixture sum')
    require(all(x>=0 for x in coefficients),'nonnegative mixture')
    pmf,calls,completion=defaultdict(F),F(0),F(0)
    for j,alpha in zip(support,coefficients):
        col=columns[j]; calls+=alpha*col['calls']; completion+=alpha*col['completion']
        for r,p in col['pmf'].items(): pmf[r]+=alpha*p
    pmf={r:p for r,p in pmf.items() if p}; require(sum(pmf.values())==1,'mixture PMF')
    mean=sum((r*p for r,p in pmf.items()),F(0))
    return {'pmf':pmf,'mean':mean,'calls':calls,'completion':completion,'g':(mean,completion,-calls),
            'support':tuple(support),'coefficients':tuple(coefficients)}

def feasible(col,bounds): return all(x>=b for x,b in zip(col['g'],bounds))

def exact_primal(columns,indices,eta,kappa,cost,beta,bounds):
    indices=sorted(set(indices)|{0}); require(len(indices)<=8,'bounded support recovery')
    best=mix(columns,(0,),(F(1),)); require(feasible(best,bounds),'feasible parent')
    best_value=surrogate(best,eta,kappa,cost,beta); checked=0
    for k in range(1,min(4,len(indices))+1):
        for support in combinations(indices,k):
            for active in combinations(range(3),k-1):
                matrix=[[F(1)]*k]+[[columns[j]['g'][i] for j in support] for i in active]
                coeff=linear_solve(matrix,[F(1)]+[bounds[i] for i in active]); checked+=1
                if coeff is None or any(x<0 for x in coeff): continue
                candidate=mix(columns,support,coeff)
                if not feasible(candidate,bounds): continue
                value=surrogate(candidate,eta,kappa,cost,beta)
                if value>best_value: best,best_value=candidate,value
    best['surrogate']=best_value
    return best,checked

def restricted_master(columns,eta,kappa,cost,beta,bounds):
    """Floating LP suggests support and exact nonnegative dual multipliers."""
    import numpy as np
    from scipy.optimize import linprog
    values=[surrogate(col,eta,kappa,cost,beta) for col in columns]
    scale=[max(1.,abs(float(bounds[i])),*(abs(float(c['g'][i])) for c in columns)) for i in range(3)]
    result=linprog(-np.array([float(v) for v in values]),
        A_ub=-np.array([[float(c['g'][i])/scale[i] for c in columns] for i in range(3)]),
        b_ub=-np.array([float(bounds[i])/scale[i] for i in range(3)]),
        A_eq=np.ones((1,len(columns))),b_eq=[1.],bounds=(0,None),method='highs-ds',
        options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
    if not result.success:
        return {'success':False,'status':int(result.status),'message':str(result.message),
                'support':[0],'multipliers':(F(0),)*3}
    require(np.isfinite(result.x).all(),'finite LP weights')
    ranked=sorted(range(len(columns)),key=lambda j:(-result.x[j],j))
    support=sorted({0}|{j for j in ranked[:7] if result.x[j]>1e-10})
    lambdas=tuple(F(str(max(0.,-float(v)/s))).limit_denominator(10**9)
                  for v,s in zip(result.ineqlin.marginals,scale))
    require(all(math.isfinite(float(x)) and x>=0 for x in lambdas),'finite dual proposal')
    return {'success':True,'status':int(result.status),'support':support,
            'multipliers':lambdas,'float_objective':-float(result.fun)}

def optimize(models,weights,parents,kappa,cost,beta,*,tolerance=F(1,10**9),
             iterations=20,column_cap=2048,progress=None):
    """Preserve open bound gaps; never substitute solver status for exact proof."""
    require(tolerance>=0 and iterations>=1,'optimization limits')
    parent=column(models,weights,parents); bounds=parent['g']
    columns=[parent]; identities={parent['policies']:0}
    best=mix(columns,(0,),(F(1),)); lower=actual(best,kappa,cost,beta)
    knots=[F(0)] if kappa==0 else sorted(set().union(*(set(m['knots']) for m in models)))
    require(bool(knots),'finite nonempty loss knots')
    log,total_dp,recoveries=[],0,0
    def add(col):
        if col['policies'] in identities: return identities[col['policies']],False
        require(len(columns)<column_cap,'column cap; no closed result')
        index=len(columns);identities[col['policies']]=index;columns.append(col)
        return index,True
    for ordinal,eta in enumerate(knots):
        upper,col=pricing(models,weights,eta,kappa,cost,beta,(F(0),)*3,bounds)
        total_dp+=len(models);index,_=add(col)
        if feasible(col,bounds):
            candidate=mix(columns,(index,),(F(1),));value=actual(candidate,kappa,cost,beta)
            if value>lower: best,lower=candidate,value
        dual=(F(0),)*3;status,steps='initial_bound',[]
        for iteration in range(iterations):
            if upper<=lower+tolerance:
                status='bounded_by_global_feasible_lower';break
            proposal=restricted_master(columns,eta,kappa,cost,beta,bounds)
            recovered,n=exact_primal(columns,proposal['support'],eta,kappa,cost,beta,bounds)
            recoveries+=n;value=actual(recovered,kappa,cost,beta)
            if value>lower: best,lower=recovered,value
            multipliers=proposal['multipliers']
            next_upper,next_col=pricing(models,weights,eta,kappa,cost,beta,multipliers,bounds)
            total_dp+=len(models)
            require(next_upper>=recovered['surrogate'],'exact weak duality at fixed eta')
            if next_upper<upper: upper,dual=next_upper,multipliers
            steps.append({'iteration':iteration,'LP_success':proposal['success'],
                'LP_status':proposal['status'],'exact_surrogate':recovered['surrogate'],
                'global_feasible_lower':lower,'upper':upper})
            _,fresh=add(next_col)
            if upper<=lower+tolerance:
                status='bounded_by_global_feasible_lower';break
            if not proposal['success'] or not fresh:
                status='open_LP_failure' if not proposal['success'] else 'open_duplicate_pricing';break
        else: status='open_iteration_limit'
        log.append({'eta':eta,'upper':upper,'multipliers':dual,'status':status,'steps':steps})
        if progress: progress(ordinal+1,len(knots),len(columns),lower,upper)
    global_upper=max(entry['upper'] for entry in log)
    require(feasible(best,bounds),'final exact expectation constraints')
    require(global_upper>=lower,'global bound versus actual feasible NDU')
    require(actual(best,kappa,cost,beta)==lower,'complete mixture PMF objective')
    return {'lower':lower,'upper':global_upper,'gap':global_upper-lower,
        'closed_to_declared_tolerance':global_upper-lower<=tolerance,'tolerance':tolerance,
        'bounds':bounds,'parent':parent,'best':best,'best_columns':[columns[j] for j in best['support']],
        'eta_bounds':log,'columns':len(columns),'complete_DPs':total_dp,
        'exact_basis_systems':recoveries,'knots':len(knots),
        'new_worlds':0,'model_forwards':0,'gradient_steps':0,'weight_edits':0}
