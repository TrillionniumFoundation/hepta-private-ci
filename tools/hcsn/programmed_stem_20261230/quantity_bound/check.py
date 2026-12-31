"""Forward enumeration of synthetic operation trees and three-instruction programs."""
from pathlib import Path
import sys,json,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fractions import Fraction as F
from reachable import Solver,FAIL,inverse
from extract import extract

def actions(x,y):
    # Ordered operands. Reversal is generated in the loops, independently of the tested code.
    z=[x+y,x-y,x*y]
    if y:z.append(x/y)
    return z

def forward(quantities):
    # Every expression tree is partitioned at its final binary node.
    typed=[{(x,1<<i) for i,x in enumerate(quantities)}]
    free=[set(quantities)]
    for k in range(1,4):
        hits=set()
        hits_free=set()
        for left in range(k):
            right=k-1-left
            for x,a in typed[left]:
                for y,b in typed[right]:
                    if not a&b:
                        hits.update((t,a|b) for t in actions(x,y))
            for x in free[left]:
                for y in free[right]:hits_free.update(actions(x,y))
        typed.append(hits)
        free.append(hits_free)
    dag=[set(),set(),set(),set()]
    states={frozenset(quantities)}
    for k in range(1,4):
        next_states=set()
        for pool in states:
            for x,y in itertools.product(pool,repeat=2):
                for t in actions(x,y):
                    dag[k].add(t)
                    if k<3:next_states.add(pool|{t})
        states=next_states
    return dict(once=[{v for v,_ in group} for group in typed],tree=free,dag=dag)

def test():
    trials=[[0],[1],[],[2,3],[2,2,0],[1,-1],[1,2,3,4],[3,9,9,0],
            [F(1,2),F(-3,7),F(2,5)],[F(5,8),F(2,9),0,F(4,7)]]
    trials.extend(itertools.combinations_with_replacement([-2,0,1,3],3))
    results=dict(inputs=0,targets=0,models=3,oracle_tree_gap=0,tree_dag_gap=0)
    for row in trials:
        row=tuple(map(F,row))
        ref=forward(row)
        solver=Solver(row)
        probes=set().union(*ref['dag']) | {F(i,j) for i in range(-11,35) for j in (1,2,5)}
        for target in probes:
            record=solver.minimum(target)
            assert record['leaf']==int(target in row)
            for name,levels in ref.items():
                assert record[name]==next((k for k in range(1,4) if target in levels[k]),FAIL)
            results['targets']+=1
            results['oracle_tree_gap']+=int(record['once']>record['tree'])
            results['tree_dag_gap']+=int(record['tree']>record['dag'])
        results['inputs']+=1
    assert results['oracle_tree_gap'] and results['tree_dag_gap']
    nums=[F(i,j) for i in range(-5,6) for j in (1,3)]
    for x,y,t in itertools.product(nums,repeat=3):
        r=inverse(t,x)
        assert (r is None or y in r)==(t in actions(x,y)+actions(y,x))
    results['inverse_probes']=len(nums)**3
    text='Eight hundred and twenty-five cartons weigh 1,100.50 pounds per week, two-thirds full.'
    bag,keys=extract(text)
    assert bag['X']==(F('1100.50'),)
    assert bag['W']==bag['X']+(F(825),F(2,3))
    assert {1,16,7}<=set(bag['U'])
    assert extract('2, 2, .25, and 4/5')[0]['X']==(2,2,F(1,4),4,5)
    return results
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(test(),sort_keys=True,indent=1))
