#!/usr/bin/env python3
"""Independent exhaustive contingent-policy witness, without importing Torch."""
import argparse, ast, hashlib, itertools, json, math
from pathlib import Path
import numpy as np

def scalar_ce(values, eta, weights=None):
    if weights is None: weights = [1/len(values)]*len(values)
    if eta == 0: return math.fsum(p*v for p,v in zip(weights,values))
    lo = min(values)
    return lo-math.log(math.fsum(p*math.exp(-eta*(v-lo)) for p,v in zip(weights,values)))/eta

def verify(source):
    tree=ast.parse(source.read_text())
    functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('ce','graph','solve')]
    costs,initial,price=[3504,3504,3600,5328],10368,.01/18336
    paths=[()]+[(a,) for a in range(4)]+list(itertools.product(range(4),repeat=2))
    scope=dict(np=np,itertools=itertools,A=costs,INITIAL=initial,KAPPA=price,PATHS=paths)
    exec(compile(ast.Module(body=functions,type_ignores=[]),str(source),'exec'),scope)
    nodes,children=scope['graph']()
    assert len(nodes)==73
    for parent in range(9):
        for a in range(4):
            for bit in range(2):
                child=1+2*a+bit if parent==0 else 9+(parent-1)*8+2*a+bit
                assert children[parent,a,bit]==child
                assert nodes[child]['spent']==nodes[parent]['spent']+costs[a]
    rng=np.random.default_rng(930909)
    utility=rng.uniform(.1,.9,size=(73,5,7)); posterior=rng.dirichlet(np.ones(7),size=5)
    records=[]; maximum_error=0.; evaluations=0
    for etas in ((0.,0.,0.),(4.,4.,4.),(2.,4.,8.)):
        for budget in (13872,17376,25184):
            result,summary=scope['solve'](utility,posterior,nodes,children,etas,budget)
            for request in range(5):
                values=[scalar_ce(utility[0,request],etas[0],posterior[request])-price*initial]
                for first in range(4):
                    if initial+costs[first]>budget: continue
                    for pair in itertools.product(range(-1,4),repeat=2):
                        if any(a>=0 and initial+costs[first]+costs[a]>budget for a in pair): continue
                        continuations=[]
                        for bit,second in enumerate(pair):
                            middle=1+2*first+bit
                            if second<0:
                                v=scalar_ce(utility[middle,request],etas[1],posterior[request])
                            else:
                                leaves=[9+(middle-1)*8+2*second+last for last in range(2)]
                                ends=[scalar_ce(utility[leaf,request],etas[2],posterior[request]) for leaf in leaves]
                                v=scalar_ce(ends,etas[1])-price*costs[second]
                            continuations.append(v)
                        values.append(scalar_ce(continuations,etas[0])-price*(initial+costs[first]))
                error=abs(max(values)-(result['value'][0,request]-price*initial))
                assert error<=2e-12
                maximum_error=max(maximum_error,error); evaluations+=len(values)
            records.append(dict(etas=etas,budget=budget,**summary))
    # Remove noise dependence while preserving different action-path outcomes.
    for node in range(1,73):
        path=[]; current=node
        while current:
            path.append(nodes[current]['action']); current=nodes[current]['parent']
        canonical=0
        for a in reversed(path): canonical=int(children[canonical,a,0])
        utility[node]=utility[canonical]
    deterministic=[]
    for etas in ((0.,0.,0.),(4.,4.,4.),(2.,4.,8.)):
        _,summary=scope['solve'](utility,posterior,nodes,children,etas,25184)
        assert abs(summary['feedback_minus_conditional_openloop'])<=2e-12
        deterministic.append(dict(etas=etas,**summary))
    return dict(schema='neural-recursive-independent-finite-solver-witness-v1',passed=True,
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),graph_nodes=73,
        complete_contingent_policies_at_full_budget=101,input_cases=5,profile_budget_cases=9,
        explicit_policy_evaluations=evaluations,maximum_scalar_oracle_difference=maximum_error,
        stochastic_cases=records,deterministic_cases=deterministic,
        scope='Actual NumPy DP compared with scalar exhaustive contingent policies; no Torch/GPU/checkpoints executed.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',default=str(Path(__file__).with_name('run_recursive_neural.py')))
    parser.add_argument('--output',required=True); args=parser.parse_args()
    report=verify(Path(args.source)); Path(args.output).write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ('passed','explicit_policy_evaluations','maximum_scalar_oracle_difference')}))
