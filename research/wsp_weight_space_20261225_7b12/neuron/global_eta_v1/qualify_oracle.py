"""Frozen data-free checks against explicit finite policy enumeration."""
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import time
from types import SimpleNamespace
import scalar_oracle as oracle

HERE=Path(__file__).resolve().parent


def fixture(zero=False,bad_merge=False):
    positive=tuple(F(i==1) for i in range(33))
    counts=defaultdict(int)
    machine=SimpleNamespace(checked=lambda x:x,
        dot=lambda a,b:sum((x*y for x,y in zip(a,b)),F(0)),
        advance=lambda q,t:tuple(q),deadline={0:positive,1:positive})
    e=(F(0),)*33 if zero else tuple(F(1,10) if i==0 else F(9,10) if i==1 else F(1,2) for i in range(33))
    other=tuple(1-x for x in e)
    root=(0,F(0));left=(1,F(1,10));right=(2,F(1,10))
    branches=[(left,e),(right,other)]
    repeated=[(left,other),(right,e)] if bad_merge else list(branches)
    nodes={root:dict(tick=0,branches={1:branches,2:repeated}),
           left:dict(tick=1,branches={}),right:dict(tick=1,branches={})}
    circuit=SimpleNamespace(ordered=[root,left,right],nodes=nodes,ids={root:0,left:1,right:2})
    prior=(F(1,2),F(1,2))+(F(0),)*31
    return oracle.build_closure(machine,circuit,prior,counts),counts


def independent_paths(policy):
    # Explicit two-time path enumeration, not the implementation's recursive PMF.
    root,left,right=policy
    paths=[]
    def terminal(action,fee,positive,probability,calls,node):
        if action==0:paths.append((-fee,calls,probability,(0,node) if node else (0,)))
        else:
            win=positive if action==5 else 1-positive
            paths.extend([(1-fee,calls,probability*win,(0,node) if node else (0,)),
                          (-1-fee,calls,probability*(1-win),(0,node) if node else (0,))])
    if root in (0,4,5):terminal(root,F(0),F(1,2),F(1),1,0)
    else:
        terminal(left,F(1,10),F(9,10),F(1,2),2,1)
        terminal(right,F(1,10),F(1,10),F(1,2),2,2)
    return paths


def main():
    protocol=json.loads((HERE/'SYNTHETIC_PROTOCOL.json').read_text())
    for name,pin in protocol['sources'].items():
        assert hashlib.sha256((HERE/name).read_bytes()).hexdigest()==pin
    started=time.process_time();nodes,closure_counts=fixture();counts=defaultdict(int)
    assert nodes[1]['positive']==F(9,10) and nodes[2]['positive']==F(1,10)
    assert closure_counts['closure_merged_posterior_equalities']==2
    zero,zcounts=fixture(zero=True)
    assert zero[1]['reachable'] is False and zcounts['closure_zero_probability_edges']==2
    try:fixture(bad_merge=True)
    except AssertionError:bad_rejected=True
    else:raise AssertionError('incompatible posterior merge accepted')
    policies=list(itertools.product((0,1,2,4,5),(0,4,5),(0,4,5)))
    atoms=sorted({n['fee']+offset for n in nodes for offset in (-1,0,1)})
    costs=[{a:F(a+1,100) for a in n['legal']} for n in nodes]
    cases=[(F(1),F(5),F(1,100),F(0)),(F(3,2),F(7),F(1,50),F(1,3)),
           (F(1),F(5),F(1,100),F(10))]
    reference_values={};checks=0
    for policy in policies:
        paths=independent_paths(policy);pmf=oracle.policy_pmf(nodes,policy,counts);expected={}
        for reward,calls,probability,visited in paths:
            key=(reward,calls);expected[key]=expected.get(key,F(0))+probability
        assert pmf==expected;checks+=1
        m=oracle.metrics(pmf)
        hinge_values=[eta+20*sum((prob*max(-reward-eta,F(0)) for reward,_,prob,_ in paths),F(0)) for eta in atoms]
        assert m['CVaR']==min(hinge_values);checks+=1
        k=sum((prob*sum(costs[node][policy[node]] for node in visited) for _,_,prob,visited in paths),F(0))
        assert oracle.policy_resource(nodes,policy,costs,counts)==k;checks+=1
        for eta in atoms:
            for weights in cases:
                a,b,c,z=weights
                value=sum((prob*(a*reward-b*max(-reward-eta,F(0))-c*calls)
                    for reward,calls,prob,_ in paths),F(0))-z*k
                reference_values.setdefault((eta,weights),[]).append(value)
    solutions=[]
    for eta in atoms:
        for weights in cases:
            a,b,c,z=weights
            solution=oracle.solve_eta(nodes,eta,mean_weight=a,hinge_weight=b,call_weight=c,
                resource_weight=z,resource_costs=costs,counts=counts)
            assert solution['root']==max(reference_values[(eta,weights)]);checks+=1
            assert solution['policy'][0]!=2  # equal action 1 precedes action 2.
            solutions.append((eta,weights,solution))
    best=max(s['root']-F(1,4)*eta for eta,w,s in solutions if w==cases[0])
    global_reference=max(oracle.metrics(oracle.policy_pmf(nodes,policy,counts))['J'] for policy in policies)
    assert best==global_reference;checks+=1
    zero_solution=oracle.solve_eta(zero,F(0),counts=counts)
    assert sum(oracle.policy_pmf(zero,zero_solution['policy'],counts).values(),F(0))==1;checks+=1
    result=dict(schema='hepta-context-scalar-oracle-qualification-v1',completed=True,
        enumerated_policies=len(policies),eta_atoms=len(atoms),price_profiles=len(cases),
        explicit_policy_eta_price_values=sum(map(len,reference_values.values())),
        scalar_oracle_comparisons=len(solutions),checks=checks,zero_mass_handled=True,
        incompatible_posterior_merge_rejected=bad_rejected,strict_action_tie_qualified=True,
        global_eta_J_exact=True,counts=dict(counts),CPU_seconds=time.process_time()-started,
        actual_model_calls=0,actual_worlds=0,actual_value_DPs=0,gradient_calls=0,
        scope='new implementation qualification on a constructed 33-coordinate identity-transition fixture')
    body=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'SYNTHETIC_QUALIFICATION.json').open('xb') as stream:stream.write(body)
    print(json.dumps(dict(completed=True,checks=checks,CPU_seconds=result['CPU_seconds'],sha256=hashlib.sha256(body).hexdigest())))


if __name__=='__main__':main()
