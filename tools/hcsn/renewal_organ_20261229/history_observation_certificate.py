"""Integer-only verification of the released 33-state, two-belief counterexample."""
import json
from pathlib import Path
w=json.loads(Path(__file__).with_name('history_observation.json').read_text())['fit53']['quantized']
Q=1<<24
assert w['Q']==Q
A,B,T=[w['columns_'+name]for name in ('A','B','T')]
for cols,n in ((A,36),(B,7),(T,18)):
    assert len(cols)==33 and all(len(c)==n and all(type(v)==int and 0<=v<=Q for v in c)for c in cols)
assert all(sum(c)==Q for c in A)
def dot(p,x):
    return [sum(v*z for v,z in zip(p,col))for col in zip(*x)]
def individually(a):
    return [(x+Q//2)//Q for x in a]
def simplex(a):
    assert sum(a)==Q*Q
    base=[v//Q for v in a]
    rank=sorted(range(len(a)),key=lambda i: (-(a[i]%Q),i))
    for k in rank[:Q-sum(base)]:base[k]+=1
    assert sum(base)==Q
    return base
def run(p):
    assert len(p)==33 and all(type(x)==int and 1650*x>=Q for x in p) and sum(p)==Q
    z=simplex(dot(p,A))+individually(dot(p,B))
    y=individually(dot(p,T))
    extra=int(p[w['index']]>=w['threshold'])
    assert w['side_bit_head'][extra]==y
    return z,y
za,ya=run(w['u'])
zb,yb=run(w['v'])
assert za==zb==w['observation'] and len(za)==43
assert ya==w['targets_u'] and yb==w['targets_v']
delta=[abs(x-y)for x,y in zip(ya,yb)]
assert delta==w['gap'] and max(delta)==138315
bound=(max(delta)+1)//2
mid=[(x+y)//2 for x,y in zip(ya,yb)]
assert max(abs(x-y) for x0 in [ya,yb]for x,y in zip(x0,mid))==bound==w['minimaxTicks']==69158
assert 5*ya[11]>3*Q>5*yb[11]
assert 5*ya[14]>3*Q>5*yb[14]
assert sum(x>0 for x in delta)==12
print(json.dumps({'same_observations':len(za),'positive_gaps':12,'max_gap':max(delta),'least_error_ticks':bound,'bit_count':1}))
