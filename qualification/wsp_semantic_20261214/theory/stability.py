"""Finite-law perturbations and an exact model-residual performance identity."""
from fractions import Fraction as F
from collections import defaultdict
from pathlib import Path
from copy import deepcopy
from functools import lru_cache
import json
from pwlin import FiniteLaw,compile_model,rat,clip,nested,shifted_clip,weighted
from verify import fixture,atom


def measure(row,key):
    p=defaultdict(F)
    for z in row:p[key(z)]+=z['p']
    return p


def tv(p,q):return sum(abs(p[k]-q[k])for k in p.keys()|q.keys())/2


def transport(p,q,cost):
    p=sorted([(x,m)for x,m in p.items()if m]);q=sorted([(x,m)for x,m in q.items()if m])
    assert sum(m for x,m in p)==sum(m for x,m in q)==1
    i=j=0;left=p[0][1];right=q[0][1];out=F(0)
    while i<len(p)and j<len(q):
        mass=min(left,right);out+=mass*cost(p[i][0],q[j][0]);left-=mass;right-=mass
        if not left:
            i+=1
            if i<len(p):left=p[i][1]
        if not right:
            j+=1
            if j<len(q):right=q[j][1]
    assert i==len(p)and j==len(q)
    return out


def stability_bound(reference,actual):
    K,G,T=reference.K,reference.gamma,reference.T
    assert (K,G,T)==(actual.K,actual.gamma,actual.T)
    assert reference.initial==actual.initial and reference.unavailable==actual.unavailable
    values=[]
    for t in range(T):
        assert reference.levels[t].keys()==actual.levels[t].keys()
        tau=omega=beta=totalvariation=F(0)
        for c,row in reference.levels[t].items():
            ar=actual.levels[t][c]
            key=lambda z:(z['gross'],z['cost'],z['gap'],z['next'])
            totalvariation=max(totalvariation,tv(measure(row,key),measure(ar,key)))
            tau=max(tau,tv(measure(row,lambda z:z['next']),measure(ar,lambda z:z['next'])))
            for action in (1,-1):
                p=measure(row,lambda z:clip(reference.payment(z,action),-K,K))
                q=measure(ar,lambda z:clip(actual.payment(z,action),-K,K))
                omega=max(omega,transport(p,q,lambda x,y:abs(x-y)))
                D=K if t==T-1 else K*(1+G)
                def key(m,z):
                    if z['gap']:return (1,0,F(0))
                    return(0,z['next']if t+1<T else 0,clip(m.payment(z,action),-D,D))
                p=measure(row,lambda z:key(reference,z));q=measure(ar,lambda z:key(actual,z))
                def cost(x,y):
                    if x[0]and y[0]:return F(0)
                    if x[0]!=y[0]:return 2*K
                    return min(2*K,abs(x[2]-y[2])+(G*K if x[1]!=y[1]else 0))
                beta=max(beta,transport(p,q,cost))
        if t==T-1:tau=F(0)
        zeta=G**t*max(beta,omega,G*K*tau)
        values.append(dict(t=t,next_tv=tau,payoff_wasserstein=omega,joint_transport=beta,joint_tv=totalvariation,local_root=zeta))
    bound=sum(v['local_root']for v in values)
    generic=sum(2*K*G**v['t']*v['joint_tv']for v in values)
    return dict(root_error=bound,policy_regret=min(2*K,2*bound),generic_tv_error=min(2*K,generic),rows=values)


def residual_bound(compiled,actual):
    """Uniform Bellman residual of one frozen value function under another law."""
    hat=compiled;ref=hat.m;m=actual;K,G,T=m.K,m.gamma,m.T
    assert (ref.K,ref.gamma,ref.T)==(K,G,T)
    rows=[];terminal=shifted_clip(0,K);D=K*(1+G)
    for t in range(T):
        best=(F(0),None)
        for c,ar in m.levels[t].items():
            actions=(0,)if c in m.unavailable else(0,1,-1)
            for index,action in enumerate((0,1,-1)):
                if action not in actions:continue
                if action==0:
                    value=G*sum(z['p']*hat.V.get((t+1,z['next']),F(0))for z in ar)
                else:
                    value=sum(z['p']*(-K if z['gap']else hat.W.get((t,t+1,z['next']),terminal)(m.payment(z,action)))for z in ar)
                error=G**t*abs(value-hat.first_q[t,c][index])
                if error>best[0]:best=(error,dict(cell=c,first=None,action=action,credit=None))
                for s in range(t):
                    if action==0:q=weighted([(z['p'],hat.W.get((s,t+1,z['next']),terminal))for z in ar])
                    else:q=weighted([(z['p'],shifted_clip(G**(t-s)*clip(m.payment(z,action),-K,K),K))for z in ar])
                    diff=weighted([(1,q),(-1,hat.Q[s,t,c][index])])
                    points=set(diff.knots)|{-D,D}
                    x=max(points,key=lambda x:abs(diff(x)));error=G**s*abs(diff(x))
                    if error>best[0]:best=(error,dict(cell=c,first=s,action=action,credit=str(x)))
        rows.append(dict(t=t,bound=best[0],witness=best[1]))
    return dict(root_error=sum(x['bound']for x in rows),rows=rows)


def fixed_policy(compiled,actual,clip_credit=False):
    """Expand actual histories. The policy and potential remain frozen."""
    m=actual;hat=compiled;K,G,T=m.K,m.gamma,m.T
    records=[dict(compiler=F(0),model=F(0),occupancy=F(0))for t in range(T)]
    action_counts=defaultdict(F)
    def potential(t,c,first,past):
        if t==T:return nested(past,G,K)
        if first is None:return G**t*hat.V[t,c]
        s,a=first
        return G**s*hat.W[s,t,c](a)
    def solve(t,c,first,past,weight):
        if t==T:return nested(past,G,K)
        fc=first
        if first is not None and clip_credit:fc=(first[0],clip(first[1],-K,K))
        action=hat.action(t,c,fc);idx=(0,1,-1).index(action)
        value=potential(t,c,first,past)
        chosen=G**t*hat.first_q[t,c][idx]if first is None else G**first[0]*hat.Q[first[0],t,c][idx](first[1])
        gap=value-chosen;assert gap>=0
        records[t]['compiler']+=weight*gap
        records[t]['occupancy']+=weight
        action_counts[action]+=weight
        result=F(0)
        for event in m.levels[t][c]:
            r=m.payment(event,action)if action else F(0)
            history=(*past,r)
            last=bool(action and(event['gap']or first is not None))
            nxt=first if not action else(t,r)
            following=nested(history,G,K)if last else potential(t+1,event['next'],nxt,history)
            records[t]['model']+=weight*event['p']*(chosen-following)
            realized=following if last else solve(t+1,event['next'],nxt,history,weight*event['p'])
            result+=event['p']*realized
        return result
    value=sum(p*solve(0,c,None,(),p)for c,p in m.initial.items())
    total=sum(x['compiler']+x['model']for x in records)
    assert total==hat.value-value
    return dict(value=value,model_optimism=hat.value-value,ledger=records,expected_actions=dict(action_counts))


def factorized(raw):
    out=deepcopy(raw)
    for level in out['levels']:
        for key,row in level.items():
            new=[]
            for a in row:
                for b in row:
                    new.append(dict(a,p=str(rat(a['p'])*rat(b['p'])),next=b['next']))
            level[key]=new
    return out


def perturb(raw,amount):
    out=deepcopy(raw)
    for t,level in enumerate(out['levels']):
        for key,row in level.items():
            sign=1 if key=='0'else-1
            for z in row:
                z['gross']=str(rat(z['gross'])+sign*amount)
                z['cost']=str(rat(z['cost'])+amount/2)
            row[0]['p']=str(rat(row[0]['p'])-amount/4)
            row[1]['p']=str(rat(row[1]['p'])+amount/4)
    return out


def decimal(obj):
    if isinstance(obj,F):return dict(exact=str(obj),value=float(obj))
    if isinstance(obj,dict):return {k:decimal(v)for k,v in obj.items()}
    if isinstance(obj,list):return[decimal(v)for v in obj]
    return obj


def correlation_model():
    return dict(objective='bounded_instant',K='4',gamma='15/16',fee='0',initial={'0':'1'},unavailable=[],levels=[
        {'0':[atom('1/2',4,0,0),atom('1/2',-4,0,1)]},
        {'0':[atom('9/10',1,0,0),atom('1/10',-4,0,0)],
         '1':[atom('1/2',4,0,0),atom('1/2',-4,0,0)]}])


def main():
    raw=fixture();model=FiniteLaw(raw);compiled=compile_model(model);rows=[]
    variants=[('identity',raw),('factorized',factorized(raw))]+[(f'perturb_{e}',perturb(raw,e))for e in [F(1,1000),F(1,100),F(1,10),F(1,2),F(1)]]
    for name,example in variants:
        actual=FiniteLaw(example);opt=compile_model(actual);policy=fixed_policy(compiled,actual)
        bounds=stability_bound(model,actual);exact=residual_bound(compiled,actual)
        assert exact['root_error']<=bounds['root_error']+F(1,10**12)
        assert abs(policy['model_optimism'])<=exact['root_error']
        assert opt.value-policy['value']<=2*exact['root_error']
        assert abs(opt.value-compiled.value)<=bounds['root_error']
        assert abs(policy['value']-compiled.value)<=bounds['root_error']
        assert F(0)<=opt.value-policy['value']<=bounds['policy_regret']
        rows.append(dict(name=name,model=compiled.value,actual_optimum=opt.value,policy=policy,regret=opt.value-policy['value'],bound=bounds,frozen_value_bound=exact))
    raw=correlation_model();model=FiniteLaw(raw);compiled=compile_model(model)
    reversed_joint=deepcopy(raw)
    for z in reversed_joint['levels'][0]['0']:z['next']=1-z['next']
    for name,example in [('correlation_identity',raw),('correlation_factorized',factorized(raw)),('correlation_reversed',reversed_joint)]:
        actual=FiniteLaw(example);opt=compile_model(actual);policy=fixed_policy(compiled,actual);bounds=stability_bound(model,actual);exact=residual_bound(compiled,actual)
        assert exact['root_error']<=bounds['root_error']+F(1,10**12)
        assert abs(policy['model_optimism'])<=exact['root_error']
        assert opt.value-policy['value']<=2*exact['root_error']
        assert abs(opt.value-compiled.value)<=bounds['root_error']
        assert abs(policy['value']-compiled.value)<=bounds['root_error']
        assert 0<=opt.value-policy['value']<=bounds['policy_regret']
        assert bounds['rows'][0]['next_tv']==bounds['rows'][0]['payoff_wasserstein']==0
        rows.append(dict(name=name,model=compiled.value,actual_optimum=opt.value,policy=policy,regret=opt.value-policy['value'],bound=bounds,frozen_value_bound=exact))
    assert rows[-1]['regret']==F(33,64)
    path=Path(__file__).with_name('stability.json')
    path.write_text(json.dumps(decimal(rows),indent=2)+'\n')
    for r in rows:print(r['name'],float(r['actual_optimum']),float(r['policy']['value']),float(r['regret']),float(r['bound']['root_error']),float(r['frozen_value_bound']['root_error']))

if __name__=='__main__':main()
