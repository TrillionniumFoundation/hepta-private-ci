"""Verify archived routing tables and a counterexample with an unseen class pair."""
import json
from pathlib import Path
Q=2**24
here=Path(__file__).resolve().parent
data=json.loads((here/'history_compartment.json').read_text())
single=json.loads((here/'history_finite.json').read_text())
assert data['seed_order']==[271,577,911]
count=filled=0
for key,items in data['records'].items():
    for i,row in enumerate(items):
        sparse=dict(row['pair'])
        assert len(sparse)==len(row['pair']) and all(0<=k<100 and k//10!=k%10 and 0<=v<Q for k,v in sparse.items())
        parent=[min(sparse.get(10*j+k,Q)for k in range(10))for j in range(10)]
        assert row['parent']==parent
        assert min(parent)==row['global']==single['effects']['aggregate'][key]['q'][i]
        count+=1
        filled+=len(sparse)
for part in ['old','A','B','C']:
    target=data['summaries'][part]['accuracy']
    for method in range(3):
        rows=list(single['effects']['aggregate'].values())
        base=sum(x[part][method]for x in rows)/len(rows)
        assert abs(base-target[method])<1e-12
def winner(p,q,t):
    s=[(Q-t)*x+t*y for x,y in zip(p,q)]
    return s.index(max(s))
# The first sample fixes a bound for class 0 and pair (0,1).
# On an old sample with unseen conflict (0,2), an unconstrained pair flips the old choice.
old=[3,2,0]
candidate=[0,4,1]
limit=Q//5
assert winner(old,candidate,limit)==0 and winner(old,candidate,limit+1)==1
x,y=[3,0,2],[0,1,4]
assert winner(x,y,limit)==0 and winner(x,y,Q)==2
assert count==162
print(json.dumps({'states':count,'nontrivial_pairs':filled,'unseen_conflict':True}))
