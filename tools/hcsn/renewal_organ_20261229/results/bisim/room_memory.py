"""Exact minimal finite memory for the last predecessor of any named room.
Rooms 1..m. 0 denotes missing location. Adjacent equal known locations collapse.
"""
from math import comb,perm
from collections import deque
from itertools import combinations
import random

def init(m):
    return 0,(0,)*m

def step(state,y,model='skip'):
    """'skip' drops unknowns. 'reset' observes unknown, 'each' also counts repeats."""
    l,p=state
    if not 0<=y<=len(p) or model not in ('skip','reset','each'):raise ValueError('room or model')
    if not y:return state if model=='skip' else (0,p)
    if l==y and model!='each':return state
    return y,p[:y-1]+(l,)+p[y:]

def fixed(state,y,target):
    previous,answer=state
    if y==target:return previous,previous
    if y:return y,answer
    return state

def B(m):
    return 1+sum(perm(m,t) for t in range(2,m+1))
def closed(m,k):
    return comb(m,k)*(k-1)**k*B(m-k)
def count(m):
    """Reachable skip states. Minimal for m>=3."""
    return m+B(m)+sum(k*closed(m,k) for k in range(2,m+1))
def snapshots(m):
    return B(m)+sum(closed(m,k) for k in range(2,m+1))

def chain_rank(pool,chain):
    if not chain:return 0
    t=len(chain)
    if not 2<=t<=len(pool):raise ValueError('invalid terminal chain')
    n=len(pool)
    k=1+sum(perm(n,i) for i in range(2,t))
    rem=list(pool)
    for i,x in enumerate(chain):
        j=rem.index(x)
        k+=j*perm(n-i-1,t-i-1)
        rem.pop(j)
    return k
def chain_unrank(pool,k):
    if k==0:return ()
    n=len(pool);k-=1
    for t in range(2,n+1):
        size=perm(n,t)
        if k<size:break
        k-=size
    else:raise ValueError('bad chain index')
    seq=[];rem=list(pool)
    for i in range(t):
        j,k=divmod(k,perm(n-i-1,t-i-1))
        seq.append(rem.pop(j))
    return tuple(seq)

def rank(state):
    last,p=state;m=len(p)
    if min((last,*p))<0 or max((last,*p))>m:raise ValueError('range')
    if not any(p):return last
    rooms=tuple(range(1,m+1))
    def orbit(x):
        seen=set();chain=[]
        while x and x not in seen:
            seen.add(x);chain.append(x);x=p[x-1]
        return x,tuple(chain)
    C=tuple(x for x in rooms if orbit(x)[0])
    k=len(C)
    if not k:
        chain=orbit(last)[1]
        index=m+chain_rank(rooms,chain)
    else:
        rem=tuple(x for x in rooms if x not in C)
        heads=[x for x in rem if p[x-1] and x not in p]
        tail=orbit(heads[0])[1] if heads else ()
        u=next(i for i,a in enumerate(combinations(rooms,k)) if a==C)
        for x in C:
            opts=tuple(y for y in C if y!=x)
            u=u*(k-1)+opts.index(p[x-1])
        u=u*k+C.index(last)
        u=u*B(m-k)+chain_rank(rem,tail)
        index=m+B(m)+sum(i*closed(m,i) for i in range(2,k))+u
    if unrank(m,index)!=state:raise ValueError('unreachable predecessor table')
    return index

def unrank(m,index):
    if not 0<=index<count(m):raise ValueError('index')
    rooms=tuple(range(1,m+1))
    p=[0]*m
    if index<=m:return index,tuple(p)
    index-=m
    if index<B(m):
        tail=chain_unrank(rooms,index)
        last=tail[0]
    else:
        index-=B(m)
        for k in range(2,m+1):
            n=k*closed(m,k)
            if index<n:break
            index-=n
        index,tail_id=divmod(index,B(m-k))
        index,slot=divmod(index,k)
        comb_id,func=divmod(index,(k-1)**k)
        C=next(a for i,a in enumerate(combinations(rooms,k)) if i==comb_id)
        last=C[slot]
        for x in reversed(C):
            func,j=divmod(func,k-1)
            p[x-1]=tuple(y for y in C if y!=x)[j]
        tail=chain_unrank(tuple(x for x in rooms if x not in C),tail_id)
    for x,y in zip(tail,tail[1:]):p[x-1]=y
    return last,tuple(p)

def update_code(code,y,m=9):
    return rank(step(unrank(m,code),y))
def before(code,target,m=9):
    if not 1<=target<=m:raise ValueError('target')
    return unrank(m,code)[1][target-1]

def bfs(m,mode):
    start=init(m)
    seen={start};todo=deque([start])
    while todo:
        state=todo.popleft()
        for y in range(m+1):
            nxt=step(state,y,mode)
            if nxt not in seen:
                seen.add(nxt);todo.append(nxt)
    return seen

def verify():
    tables={}
    for m in range(3,6):
        row={}
        for model in ('skip','reset','each'):
            states=bfs(m,model)
            expect={'skip':count(m),'reset':(m+1)*m**m,'each':(m+1)**(m+1)}[model]
            assert len(states)==expect
            row[model]=len(states)
            if model=='skip':
                assert len(set(p for _,p in states))==snapshots(m)
                assert {rank(z) for z in states}==set(range(expect))
                # Distinguish different predecessor tables by a query, or same
                # tables with different last rooms by a common one-step extension.
                groups={}
                for l,p in states:groups.setdefault(p,[]).append(l)
                for p,ls in groups.items():
                    for a,b in combinations(ls,2):
                        y=next(i for i in range(1,m+1) if i not in (a,b))
                        assert step((a,p),y)[1]!=step((b,p),y)[1]
        tables[m]=row
    m=9
    N=count(m)
    rng=random.Random(202612299)
    for j in [0,1,m,m+1,m+B(m)-1,m+B(m),N-1]+[rng.randrange(N) for _ in range(2048)]:
        assert rank(unrank(m,j))==j
    code=0
    word=[];fixed_mem=[(0,0)]*m
    for _ in range(2048):
        y=rng.randrange(m+1)
        code=update_code(code,y)
        if y and (not word or word[-1]!=y):word.append(y)
        for i in range(1,m+1):
            fixed_mem[i-1]=fixed(fixed_mem[i-1],y,i)
            j=next((j for j in range(len(word)-1,-1,-1) if word[j]==i),-1)
            ref=word[j-1] if j>0 else 0
            assert before(code,i)==ref==fixed_mem[i-1][1]
    nums={'fixed':m*(m-1)+1,'snapshot_any':snapshots(m),'online_any':N,
          'online_any_current':2*N-1,'reset':(m+1)*m**m,'each':(m+1)**(m+1)}
    return dict(exhaustive=tables,rooms=m,states=nums,bits={k:(v-1).bit_length() for k,v in nums.items()},
                random_rank=2048,stream_steps=2048,stream_checks=2048*m)
if __name__=='__main__':
    import json
    print(json.dumps(verify(),sort_keys=True))
