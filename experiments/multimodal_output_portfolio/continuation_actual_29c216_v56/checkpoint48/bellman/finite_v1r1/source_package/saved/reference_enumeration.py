"""Independent exhaustive finite-policy comparison, with 160-bit bisection.

No producer or saved-verifier imports. Preserves all enumerated policies,
their complete value maps and global utility intervals, including losers.
"""
from fractions import Fraction as F
from itertools import product


def sqrt_interval(x):
    if not (type(x) is F and 0<=x<=4):
        raise ValueError('Reference square-root domain')
    scale=1<<160;left,right=0,2*scale
    target=x.numerator*scale*scale;den=x.denominator
    while left+1<right:
        middle=(left+right)//2
        if middle*middle*den<=target:
            left=middle
        else:
            right=middle
    if right*right*den==target:
        left=right
    lo=F(left,scale)
    hi=lo if left*left*den==target else F(left+1,scale)
    if not lo*lo<=x<=hi*hi:
        raise ValueError('Independent squared reference')
    return lo,hi


def risk(ps,boxes,h,beta):
    endpoints=[]
    for side in (0,1):
        xs=[x[side] for x in boxes]
        mean=sum(ps[i]*xs[i] for i in range(len(ps)))
        variance=sum(ps[i]*xs[i]*xs[i] for i in range(len(ps)))-mean*mean
        lo,hi=sqrt_interval(F(1)+variance/h)
        endpoints.append(mean-h*beta*((hi if side==0 else lo)-1))
    return tuple(endpoints)


def evaluate(graph,policy):
    values={}
    for key,node in reversed(tuple(graph['nodes'].items())):
        action=policy[key];spec=node['actions'][action]
        if action=='stop':
            x=node['hard']-node['emit']-node['decision'];value=(x,x)
        elif action=='reset':
            value=tuple(x-F(1,2000)-node['decision'] for x in values[spec['child']])
        else:
            v=risk(spec['probabilities'],[values[k] for k in spec['children']],F(1,4),F(1,2))
            value=tuple(F(4,5)*(x-spec['fee'])-node['entry']-node['decision'] for x in v)
        if not F(-1,16)<=value[0]<=value[1]<=1:
            raise ValueError('Reference value domain')
        values[key]=value
    roots=tuple(tuple(x-fee for x in values[k]) for k,fee in zip(graph['roots'],graph['prefix_costs']))
    return {'policy':policy,'values':values,'root_values':roots,
            'initial':risk((F(1,2),F(1,2)),roots,F(1,2),F(1,4))}


def enumerate_all(graph):
    nodes=graph['nodes'];keys=tuple(nodes)
    count=1
    for n in nodes.values():
        count*=len(n['actions'])
    if not 1<=count<=128:
        raise ValueError('Predeclared finite enumeration cap')
    groups={}
    for key,n in nodes.items():
        groups.setdefault((n['features'],tuple(n['actions'])),[]).append(key)
    rows=[]
    for actions in product(*(tuple(nodes[k]['actions']) for k in keys)):
        policy=dict(zip(keys,actions));value=evaluate(graph,policy)
        value['feature_measurable']=all(len({policy[k] for k in g})==1 for g in groups.values())
        rows.append(value)
    phi=[r for r in rows if r['feature_measurable']]
    if len(rows)!=count or not phi:
        raise ValueError('Incomplete policy enumeration')
    best=(max(r['initial'][0] for r in rows),max(r['initial'][1] for r in rows))
    phi_best=(max(r['initial'][0] for r in phi),max(r['initial'][1] for r in phi))
    return {'schema':'ndu.finite-bellman.exhaustive.v1','case':graph['case'],
            'complete_policy_count':count,'feature_policy_count':len(phi),'policies':rows,
            'optimal_initial':best,'feature_optimal_initial':phi_best,
            'feature_gap':(max(F(0),best[0]-phi_best[1]),max(F(0),best[1]-phi_best[0])),
            'reference_precision_bits':160,'complete_policies_saved':True}
