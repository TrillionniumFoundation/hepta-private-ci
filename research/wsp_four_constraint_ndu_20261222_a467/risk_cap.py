"""Exact pooled-risk ceiling; floating LP proposes, exact arithmetic decides."""
from fractions import Fraction as F
from itertools import combinations
import math
import constrained as c

def vector(col,eta,beta):
    h=sum((p*max(-r-eta,F(0)) for r,p in col['pmf'].items()),F(0))/beta
    return col['g']+(-h,)

def feasible(col,eta,beta,bounds):
    return all(x>=b for x,b in zip(vector(col,eta,beta),bounds))

def price(models,weights,eta,beta,reward,completion,decisions,hinge):
    c.require(all(x>=0 for x in (reward,completion,decisions,hinge)),'pricing coefficients')
    policies,roots=[],[]
    for model in models:
        values=[F(0)]*len(model['actions']);policy=[None]*len(values)
        for i in range(len(values)-1,-1,-1):
            for a,rule in sorted(model['actions'][i].items()):
                value=-decisions
                if 'terminal' in rule:
                    value+=completion*int(a in (4,5))
                    value+=sum((p*(reward*r-hinge/beta*max(-r-eta,F(0))) for p,r in rule['terminal']),F(0))
                else:value+=sum((p*values[j] for p,j in rule['edges']),F(0))
                if policy[i] is None or value>values[i]:values[i],policy[i]=value,a
            c.require(policy[i] is not None,'complete DAG')
        policies.append(tuple(policy));roots.append(values[0])
    col=c.column(models,weights,policies);value=c.dot(weights,roots);g=vector(col,eta,beta)
    c.require(value==reward*g[0]+completion*g[1]+decisions*g[2]+hinge*g[3],'pricing/PMF identity')
    return value,col

def objective_bound(models,weights,eta,kappa,cost,beta,lam,bounds):
    c.require(len(lam)==len(bounds)==4 and all(isinstance(x,F) and x>=0 for x in lam),'objective dual domain')
    value,col=price(models,weights,eta,beta,1+lam[0],lam[1],cost+lam[2],kappa+lam[3])
    upper=value-c.dot(lam,bounds)-kappa*eta
    c.require(upper==c.surrogate(col,eta,kappa,cost,beta)+c.dot(lam,tuple(x-b for x,b in zip(vector(col,eta,beta),bounds))),'objective identity')
    return upper,col

def phase_bound(models,weights,eta,beta,lam,bounds):
    c.require(len(lam)==4 and all(isinstance(x,F) and x>=0 for x in lam) and sum(lam)<=1,'phase-I dual domain')
    value,col=price(models,weights,eta,beta,*lam);upper=value-c.dot(lam,bounds)
    c.require(upper==c.dot(lam,tuple(x-b for x,b in zip(vector(col,eta,beta),bounds))),'phase-I identity')
    return upper,col

def master(columns,eta,kappa,cost,beta,bounds,phase):
    import numpy as np
    from scipy.optimize import linprog
    vectors=[vector(col,eta,beta) for col in columns];n=len(columns)
    scale=[max(1.,abs(float(bounds[i])),*(abs(float(g[i])) for g in vectors)) for i in range(4)]
    matrix=[[-float(g[i])/scale[i] for g in vectors] for i in range(4)]
    if phase:
        for i in range(4):matrix[i].append(-1/scale[i])
        objective=[0.]*n+[1.];equality=[1.]*n+[0.]
    else:
        objective=[-float(c.surrogate(col,eta,kappa,cost,beta)) for col in columns];equality=[1.]*n
    result=linprog(np.array(objective),A_ub=np.array(matrix),b_ub=-np.array([float(bounds[i])/scale[i] for i in range(4)]),
        A_eq=[equality],b_eq=[1.],bounds=(0,None),method='highs-ds',
        options={'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9})
    if not result.success:return {'success':False,'status':int(result.status),'support':[0],'lam':(F(0),)*4}
    c.require(np.isfinite(result.x).all(),'finite LP proposals')
    ranked=sorted(range(n),key=lambda j:(-result.x[j],j));support=sorted({0}|{j for j in ranked[:7] if result.x[j]>1e-10})
    lam=tuple(F(str(max(0.,-float(v)/s))).limit_denominator(10**9) for v,s in zip(result.ineqlin.marginals,scale))
    c.require(all(math.isfinite(float(x)) and x>=0 for x in lam),'finite exact dual')
    if phase:
        divisor=max(F(1),sum(lam));lam=tuple(x/divisor for x in lam)
    return {'success':True,'status':int(result.status),'support':support,'lam':lam}

def recover(columns,indices,eta,kappa,cost,beta,bounds,phase):
    indices=sorted(set(indices)|{0});c.require(len(indices)<=8,'bounded recovery pool')
    best,best_value,checked=None,None,0;vectors=[vector(col,eta,beta) for col in columns]
    if phase:
        best=c.mix(columns,(0,),(F(1),));best['slack']=max(F(0),*(b-x for x,b in zip(vector(best,eta,beta),bounds)));best_value=-best['slack']
    for k in range(1,min(5,len(indices))+1):
        for support in combinations(indices,k):
            for active in combinations(range(4),k-1):
                matrix=[[F(1)]*k]+[[vectors[j][i] for j in support] for i in active]
                coeff=c.linear_solve(matrix,[F(1)]+[bounds[i] for i in active]);checked+=1
                if coeff is None or any(x<0 for x in coeff):continue
                candidate=c.mix(columns,support,coeff)
                if not feasible(candidate,eta,beta,bounds):continue
                if phase:
                    candidate['slack']=F(0);return candidate,checked
                value=c.surrogate(candidate,eta,kappa,cost,beta)
                if best_value is None or value>best_value:best,best_value=candidate,value
    if phase:
        for k in range(1,min(4,len(indices))+1):
            for support in combinations(indices,k):
                for active in combinations(range(4),k):
                    matrix=[[F(1)]*k+[F(0)]]+[[vectors[j][i] for j in support]+[F(1)] for i in active]
                    values=c.linear_solve(matrix,[F(1)]+[bounds[i] for i in active]);checked+=1
                    if values is None or any(x<0 for x in values):continue
                    coeff,slack=values[:-1],values[-1];candidate=c.mix(columns,support,coeff)
                    if not all(x+slack>=b for x,b in zip(vector(candidate,eta,beta),bounds)):continue
                    if -slack>best_value:candidate['slack']=slack;best,best_value=candidate,-slack
    if best is not None:best['surrogate']=c.surrogate(best,eta,kappa,cost,beta)
    return best,checked

def optimize(models,weights,parents,kappa,cost,beta,*,tolerance=F(1,10**9),objective_iterations=20,phase_iterations=20,column_cap=4096,progress=None):
    c.require(kappa>=0 and cost>=0 and 0<beta<=1 and tolerance>=0,'objective domain')
    parent=c.column(models,weights,parents);cap=c.cvar(parent['pmf'],beta)
    columns,identities=[parent],{parent['policies']:0};best=c.mix(columns,(0,),(F(1),));lower=c.actual(best,kappa,cost,beta)
    knots=sorted(set().union(*(set(m['knots']) for m in models)));c.require(bool(knots),'all terminal loss knots')
    logs,dp,bases=[],0,0
    def add(col):
        if col['policies'] in identities:return identities[col['policies']],False
        c.require(len(columns)<column_cap,'column budget');j=len(columns);columns.append(col);identities[col['policies']]=j;return j,True
    def improve(candidate):
        nonlocal best,lower
        c.require(c.feasible(candidate,parent['g']) and c.cvar(candidate['pmf'],beta)<=cap,'actual task and risk gates')
        value=c.actual(candidate,kappa,cost,beta)
        if value>lower:best,lower=candidate,value
    for ordinal,eta in enumerate(knots):
        bounds=parent['g']+(eta-cap,)
        upper,col=objective_bound(models,weights,eta,kappa,cost,beta,(F(0),)*4,bounds);dp+=len(models);j,_=add(col)
        if feasible(col,eta,beta,bounds):improve(c.mix(columns,(j,),(F(1),)))
        log={'eta':eta,'upper':upper,'objective_lam':(F(0),)*4,'phase':[],'objective':[],'excluded':False,'status':'initial_bound'};seed=None
        if upper>lower+tolerance:
            if feasible(parent,eta,beta,bounds):seed=c.mix(columns,(0,),(F(1),))
            else:
                for iteration in range(phase_iterations):
                    proposal=master(columns,eta,kappa,cost,beta,bounds,True)
                    candidate,n=recover(columns,proposal['support'],eta,kappa,cost,beta,bounds,True);bases+=n
                    if candidate['slack']==0:
                        seed=candidate;improve(seed);log['phase'].append({'iteration':iteration,'feasible_exactly':True,'slack':F(0)});break
                    phase_upper,priced=phase_bound(models,weights,eta,beta,proposal['lam'],bounds);dp+=len(models)
                    c.require(phase_upper>=-candidate['slack'],'phase-I weak duality')
                    log['phase'].append({'iteration':iteration,'LP_success':proposal['success'],'slack':candidate['slack'],'upper':phase_upper,'lam':proposal['lam']})
                    if phase_upper<0:log['excluded']=True;log['status']='exact_phase_I_infeasible';break
                    _,fresh=add(priced)
                    if not proposal['success'] or not fresh:log['status']='open_phase_I';break
                else:log['status']='open_phase_I_budget'
            if seed is not None and not log['excluded']:
                improve(seed)
                for iteration in range(objective_iterations):
                    if upper<=lower+tolerance:log['status']='bounded_by_actual_feasible_lower';break
                    proposal=master(columns,eta,kappa,cost,beta,bounds,False)
                    candidate,n=recover(columns,proposal['support'],eta,kappa,cost,beta,bounds,False);bases+=n
                    if candidate is not None:improve(candidate)
                    next_upper,priced=objective_bound(models,weights,eta,kappa,cost,beta,proposal['lam'],bounds);dp+=len(models)
                    c.require(next_upper>=c.surrogate(seed,eta,kappa,cost,beta),'objective weak duality')
                    if candidate is not None:c.require(next_upper>=c.surrogate(candidate,eta,kappa,cost,beta),'recovered primal/dual')
                    if next_upper<upper:upper,log['objective_lam']=next_upper,proposal['lam']
                    log['objective'].append({'iteration':iteration,'LP_success':proposal['success'],'upper':upper,'lower':lower})
                    _,fresh=add(priced)
                    if upper<=lower+tolerance:log['status']='bounded_by_actual_feasible_lower';break
                    if not proposal['success'] or not fresh:log['status']='open_objective';break
                else:log['status']='open_objective_budget'
        else:log['status']='bounded_by_actual_feasible_lower'
        log['upper']=upper;logs.append(log)
        if progress:progress(ordinal+1,len(knots),len(columns),lower,upper)
    active=[x['upper'] for x in logs if not x['excluded']];c.require(active,'parent feasibility at some knot');upper=max(active)
    c.require(upper>=lower,'global bound versus actual value');c.require(c.feasible(best,parent['g']) and c.cvar(best['pmf'],beta)<=cap,'final gates')
    return {'lower':lower,'upper':upper,'gap':upper-lower,'closed_to_declared_tolerance':upper-lower<=tolerance,'tolerance':tolerance,
        'task_bounds':parent['g'],'risk_cap':cap,'parent':parent,'best':best,'best_columns':[columns[j] for j in best['support']],
        'eta_bounds':logs,'columns':len(columns),'complete_DPs':dp,'exact_basis_systems':bases,'knots':len(knots),
        'excluded_thresholds':sum(x['excluded'] for x in logs),'open_phase_thresholds':sum(x['status'].startswith('open_phase') for x in logs),
        'new_worlds':0,'model_forwards':0,'gradient_steps':0,'weight_edits':0}
