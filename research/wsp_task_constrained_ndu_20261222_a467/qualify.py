"""Independent tiny-policy enumeration and Cramer-rule vertex reference."""
from fractions import Fraction as F
from itertools import combinations, product, permutations
from pathlib import Path
import hashlib,json,resource,time
import constrained as c

def determinant(a):
    n=len(a); out=F(0)
    for p in permutations(range(n)):
        inversions=sum(p[i]>p[j] for i in range(n) for j in range(i+1,n))
        value=F(-1 if inversions%2 else 1)
        for i,j in enumerate(p): value*=a[i][j]
        out+=value
    return out

def cramer(a,b):
    d=determinant(a)
    if not d:return None
    return [determinant([[b[i] if j==k else v for j,v in enumerate(row)]
                          for i,row in enumerate(a)])/d for k in range(len(b))]

def finite_model(p,safe):
    actions=[{0:{'terminal':[(F(1),F(0))]},
              5:{'terminal':[(p,F(1)),(1-p,F(-1))]},
              1:{'edges':[(F(1),1)]}},
             {5:{'terminal':[(F(1),safe)]}}]
    return {'actions':actions,'knots':sorted({F(0),F(-1),F(1),-safe})}

def independent_terminal_measure(model,policy):
    todo=[(0,F(1),0)];d={};count,complete=F(0),F(0)
    while todo:
        i,mass,n=todo.pop();a=policy[i];rule=model['actions'][i][a]
        if 'terminal' in rule:
            count+=mass*(n+1);complete+=mass*int(a in (4,5))
            for p,r in rule['terminal']:d[r]=d.get(r,F(0))+mass*p
        else:
            for p,j in rule['edges']:todo.append((j,mass*p,n+1))
    return d,count,complete

def vertices(columns,bounds):
    result=[];systems=0
    for k in range(1,min(4,len(columns))+1):
        for support in combinations(range(len(columns)),k):
            for active in combinations(range(3),k-1):
                a=[[F(1)]*k]+[[columns[j]['g'][i] for j in support] for i in active]
                b=[F(1)]+[bounds[i] for i in active];coeff=cramer(a,b);systems+=1
                if coeff is None or min(coeff)<0:continue
                g=tuple(sum((w*columns[j]['g'][i] for w,j in zip(coeff,support)),F(0)) for i in range(3))
                if any(x<y for x,y in zip(g,bounds)):continue
                pmf={}
                for j,w in zip(support,coeff):
                    for r,p in columns[j]['pmf'].items():pmf[r]=pmf.get(r,F(0))+w*p
                result.append({'mean':g[0],'completion':g[1],'calls':-g[2],'g':g,
                               'pmf':{r:p for r,p in pmf.items() if p},
                               'support':support,'coefficients':coeff})
    return result,systems

def exact_tail_reference(pmf,beta):
    # Independent quantile epigraph minimum over terminal loss support.
    return min(eta+sum((p*max(-r-eta,F(0)) for r,p in pmf.items()),F(0))/beta for eta in [-r for r in pmf])

def encode(v):
    if isinstance(v,F):return str(v)
    if isinstance(v,dict):return {str(k):encode(x) for k,x in v.items()}
    if isinstance(v,(tuple,list)):return [encode(x) for x in v]
    return v

def main():
    t,cpu=time.monotonic(),time.process_time();rows=[];ndual=0;nvertices=0;nsystems=0
    for fixture,(p,q,safe) in enumerate([(F(2,3),F(3,4),F(1,4)),(F(1,3),F(4,5),F(1,2)),(F(3,5),F(2,3),F(-1,5))]):
        models=[finite_model(p,safe),finite_model(q,F(1))];weights=[F(1,2)]*2;parents=[(1,5),(5,5)]
        allpolicies=list(product(*[list(product(*(sorted(row) for row in m['actions']))) for m in models]))
        cols=[c.column(models,weights,ps) for ps in allpolicies]
        parent=c.column(models,weights,parents);bounds=parent['g']
        for model in models:
            for policy in product(*(sorted(row) for row in model['actions'])):
                assert c.measure(model,policy)==independent_terminal_measure(model,policy)
        verts,systems=vertices(cols,bounds);nvertices+=len(verts);nsystems+=systems
        for kappa,cost,beta in product((F(0),F(1,4),F(1)),(F(0),F(1,100)),(F(1,4),F(1))):
            expected=max(v['mean']-cost*v['calls']-kappa*exact_tail_reference(v['pmf'],beta) for v in verts)
            result=c.optimize(models,weights,parents,kappa,cost,beta,tolerance=F(1,10**10))
            assert result['lower']<=expected<=result['upper']
            assert result['closed_to_declared_tolerance'],result
            assert expected-result['lower']<=F(1,10**10)
            for eta in sorted(set().union(*(set(m['knots']) for m in models))):
                for lam in ((F(0),)*3,(F(1,4),F(1),F(2)),(F(2),F(1,2),F(1,3))):
                    upper,col=c.pricing(models,weights,eta,kappa,cost,beta,lam,bounds)
                    brute=max(c.surrogate(v,eta,kappa,cost,beta)+c.dot(lam,tuple(x-b for x,b in zip(v['g'],bounds))) for v in cols)
                    assert upper==brute
                    assert all(c.surrogate(v,eta,kappa,cost,beta)<=upper for v in verts)
                    ndual+=1
            rows.append({'fixture':fixture,'kappa':kappa,'cost':cost,'beta':beta,'optimum':expected,
                         'gap':result['gap'],'columns':result['columns'],'complete_DPs':result['complete_DPs']})
    result={'completed':True,'cases':len(rows),'exact_vertex_systems':nsystems,'feasible_vertex_records':nvertices,
            'independent_dual_enumerations':ndual,'rows':rows,'CPU_seconds':time.process_time()-cpu,
            'wall_seconds':time.monotonic()-t,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'source_sha256':{name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest() for name in ('constrained.py','qualify.py')}}
    path=Path(__file__).parent/'QUALIFICATION.json'
    with path.open('x') as f:json.dump(encode(result),f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(encode({k:v for k,v in result.items() if k!='rows'})))

if __name__=='__main__':main()
