"""Independent tiny-policy enumeration, path PMFs, and Cramer basis checks."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product,combinations,permutations
from pathlib import Path
import json,resource,time
import constrained as c
import risk_cap as r

def determinant(a):
    n=len(a);out=F(0)
    for p in permutations(range(n)):
        inversions=sum(p[i]>p[j] for i in range(n) for j in range(i+1,n))
        term=F((-1)**inversions)
        for i,j in enumerate(p):term*=a[i][j]
        out+=term
    return out

def solve(a,b):
    d=determinant(a)
    if not d:return None
    return [determinant([[b[i] if k==j else a[i][k] for k in range(len(b))]
                         for i in range(len(b))])/d for j in range(len(b))]

def paths(model,policy):
    stack=[(0,F(1),0)];pmf=defaultdict(F);calls=F(0);completion=F(0)
    while stack:
        i,p,n=stack.pop();a=policy[i];rule=model['actions'][i][a]
        if 'terminal' in rule:
            calls+=p*(n+1);completion+=p*int(a in (4,5))
            for q,z in rule['terminal']:pmf[z]+=p*q
        else:
            for q,j in rule['edges']:stack.append((j,p*q,n+1))
    mean=sum((z*p for z,p in pmf.items()),F(0))
    return dict(pmf=pmf,mean=mean,calls=calls,completion=completion,g=(mean,completion,-calls))

def independent_tail(pmf,beta):
    knots=sorted(-z for z in pmf)
    return min(eta+sum((p*max(-z-eta,F(0)) for z,p in pmf.items()),F(0))/beta for eta in knots)

def reference(columns,eta,kappa,cost,beta,bounds,phase=False):
    vectors=[r.vector(x,eta,beta) for x in columns]
    best=None;systems=0;vertices=0
    for slack_variable in ([False,True] if phase else [False]):
        for k in range(1,min(4 if slack_variable else 5,len(columns))+1):
            for support in combinations(range(len(columns)),k):
                for active in combinations(range(4),k if slack_variable else k-1):
                    matrix=[[F(1)]*k+([F(0)] if slack_variable else [])]
                    matrix += [[vectors[j][i] for j in support]+([F(1)] if slack_variable else []) for i in active]
                    v=solve(matrix,[F(1)]+[bounds[i] for i in active]);systems+=1
                    if v is None or any(x<0 for x in v):continue
                    coeff=v[:-1] if slack_variable else v;slack=v[-1] if slack_variable else F(0)
                    g=[sum((coeff[t]*vectors[j][i] for t,j in enumerate(support)),F(0)) for i in range(4)]
                    if any(x+slack<b for x,b in zip(g,bounds)):continue
                    vertices+=1
                    value=-slack if phase else sum((coeff[t]*c.surrogate(columns[j],eta,kappa,cost,beta) for t,j in enumerate(support)),F(0))
                    if best is None or value>best:best=value
    return best,systems,vertices

def encode(x):
    if isinstance(x,F):return str(x)
    if isinstance(x,dict):return {str(k):encode(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [encode(v) for v in x]
    return x

def main():
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(240,241));resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    model={'actions':[
        {0:{'terminal':[(F(1),F(0))]},1:{'edges':[(F(1),1)]},
         4:{'terminal':[(F(1,2),F(-1)),(F(1,2),F(2))]},
         5:{'terminal':[(F(1,4),F(-2)),(F(3,4),F(2))]}},
        {4:{'terminal':[(F(1,2),F(-1,2)),(F(1,2),F(5,2))]},
         5:{'terminal':[(F(1,4),F(-3,2)),(F(3,4),F(3,2))]}}]}
    model['knots']=sorted({-z for rules in model['actions'] for rule in rules.values() for p,z in rule.get('terminal',[])})
    columns=[];seen=set();all_policies=list(product(*(sorted(x) for x in model['actions'])))
    for policy in all_policies:
        col=c.column([model],[F(1)],[policy]);ind=paths(model,policy)
        assert all(col[k]==ind[k] for k in ('pmf','mean','calls','completion','g'))
        key=(tuple(sorted(col['pmf'].items())),col['g'])
        if key not in seen:seen.add(key);columns.append(col)
    rows=[];systems=vertices=prices=0;phase_cache={}
    for parent in [(4,4),(1,5)]:
      for beta in [F(1,4),F(1,2)]:
        pc=c.column([model],[F(1)],[parent]);cap=independent_tail(pc['pmf'],beta)
        assert cap==c.cvar(pc['pmf'],beta)
        for eta in model['knots']:
            bounds=pc['g']+(eta-cap,)
            phase,n,m=reference(columns,eta,F(0),F(0),beta,bounds,True);systems+=n;vertices+=m
            assert phase is not None
            phase_cache[(parent,beta,eta)]=phase
            for lam in [(F(0),)*4,(F(1,4),)*4]+[tuple(F(int(i==j)) for i in range(4)) for j in range(4)]:
                upper,_=r.phase_bound([model],[F(1)],eta,beta,lam,bounds)
                full=max(sum((lam[i]*(r.vector(col,eta,beta)[i]-bounds[i]) for i in range(4)),F(0)) for col in columns)
                assert upper==full and upper>=phase
                if upper<0:assert phase<0
                prices+=1
        for kappa in [F(0),F(1,4),F(1)]:
          for cost in [F(0),F(1,10),F(1,2)]:
            maxima=[]
            for eta in model['knots']:
                bounds=pc['g']+(eta-cap,)
                value,n,m=reference(columns,eta,kappa,cost,beta,bounds);systems+=n;vertices+=m
                assert (value is not None)==(phase_cache[(parent,beta,eta)]==0)
                if value is not None:maxima.append(value)
                for lam in [(F(0),)*4,(F(1,3),F(2),F(1,5),F(3))]:
                    upper,_=r.objective_bound([model],[F(1)],eta,kappa,cost,beta,lam,bounds)
                    full=max(c.surrogate(col,eta,kappa,cost,beta)+sum((lam[i]*(r.vector(col,eta,beta)[i]-bounds[i]) for i in range(4)),F(0)) for col in columns)
                    assert upper==full and (value is None or upper>=value);prices+=1
            expected=max(maxima)
            result=r.optimize([model],[F(1)],[parent],kappa,cost,beta)
            assert result['lower']<=expected<=result['upper']
            assert result['closed_to_declared_tolerance'] and result['gap']<=F(1,10**9)
            best=result['best'];assert independent_tail(best['pmf'],beta)<=cap
            assert best['mean']-cost*best['calls']-kappa*independent_tail(best['pmf'],beta)==result['lower']
            rows.append({'parent':parent,'beta':beta,'kappa':kappa,'cost':cost,'reference':expected,
                         'lower':result['lower'],'upper':result['upper'],'excluded_thresholds':result['excluded_thresholds']})
    # eta=0 alone is wrong even at zero risk price: this parent's valid CVaR
    # threshold is elsewhere, while its eta=0 four-constraint problem is empty.
    assert phase_cache[((4,4),F(1,4),F(0))]<0
    original=r.master
    def failed(*args,**kwargs):return {'success':False,'status':4,'support':[0],'lam':(F(0),)*4}
    r.master=failed
    result=r.optimize([model],[F(1)],[(1,5)],F(0),F(1,2),F(1,4),objective_iterations=1,phase_iterations=1)
    matching=next(x for x in rows if x['parent']==(1,5) and x['beta']==F(1,4) and x['kappa']==0 and x['cost']==F(1,2))
    assert result['lower']<=matching['reference']<=result['upper']
    r.master=original
    out={'completed':True,'cases':rows,'case_count':len(rows),'complete_policy_maps':len(all_policies),
         'unique_terminal_columns':len(columns),'independent_basis_systems':systems,'feasible_vertex_records':vertices,
         'complete_policy_pricing_equalities':prices,'kappa_zero_eta_zero_counterexample':True,
         'LP_failure_retains_valid_bounds':True,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
         'new_worlds':0,'model_forwards':0,'gradient_steps':0,'weight_edits':0}
    raw=(json.dumps(encode(out),sort_keys=True,indent=2)+'\n').encode()
    with (Path(__file__).parent/'QUALIFICATION.json').open('xb') as f:f.write(raw)
    print(json.dumps({k:v for k,v in out.items() if k!='cases'}),flush=True)

if __name__=='__main__':main()
