"""Synthetic 4x4 two-register task. The planner receives only opaque state labels."""
from hashlib import sha256
from itertools import permutations
from collections import deque
N=16
OPS=('alpha','beta','gamma','delta')
HOSTS=('O','L')
ORDER=tuple(sorted(range(N),key=lambda j:sha256(('cross4379-'+str(j)).encode()).digest()))
LOC={s:i for i,s in enumerate(ORDER)}
def step(s,k):
    i=LOC[s]
    u,v=divmod(i,4)
    if k=='alpha':v=(v+1)%4
    elif k=='beta':v=(v-1)%4
    elif k=='gamma':u=(u+1)%4
    elif k=='delta':u=(u-1)%4
    else:raise ValueError('unsupported operation')
    return ORDER[4*u+v]

def coords(s):
    return next((r,c) for r in range(4) for c in range(4) if ORDER[r*4+c]==s)

def direct(s,y):
    # A separate coordinate relation for supervision.
    u,v=coords(s)
    a,b=coords(y)
    return {(0,1):'alpha',(0,3):'beta',(1,0):'gamma',(3,0):'delta'}.get(((a-u)%4,(b-v)%4))

def distance(s,y):
    d=[abs(a-b) for a,b in zip(coords(s),coords(y))]
    return sum(min(4-j,j) for j in d)

def rule(s,y):
    a,b=coords(s)
    u,v=coords(y)
    if b!=v:return 'alpha' if (v-b)%4 in (1,2) else 'beta'
    if a!=u:return 'gamma' if (u-a)%4 in (1,2) else 'delta'
    return None

def task_set():
    return [(a,b) for a,b in permutations(range(N),2) if distance(a,b)>=2]

def specialist(host,s,y):
    for k in (OPS[:2] if host=='O' else OPS[2:]):
        if step(s,k)==y:return k
    raise ValueError('outside specialist support')

def expand(graph,s,y):
    # Dynamic shortest path over the edges supported by an observation head.
    queue=deque([(s,None)])
    visited={s}
    while queue:
        a,first=queue.popleft()
        for k in OPS:
            v=graph.get((a,k))
            if v is None or v in visited:continue
            lead=k if first is None else first
            if v==y:return lead
            visited.add(v)
            queue.append((v,lead))
    return None
