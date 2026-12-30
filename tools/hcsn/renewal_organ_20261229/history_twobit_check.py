"""Independent integer proof of a two-bit side channel for the archived Q24 problem."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
data=json.loads((root/'history_observation.json').read_text())['fit53']['quantized']
plan=json.loads((root/'history_twobit.json').read_text())
Q=1<<24
assert plan['Q']==data['Q']==Q
C=plan['gate']
assert len(C)==33 and all(type(x)==int and abs(x)<=Q for x in C)
A,B,T=[list(zip(*data['columns_'+k])) for k in 'ABT']
assert len(A)==36 and len(B)==7 and len(T)==18
assert all(type(x)==int and 0<=x<=Q for m in A+B+T for x in m)
assert all(sum(col)==Q for col in zip(*A))
def rnd(x):
    return (x+Q//2)//Q
def dot(u,v):
    assert len(u)==len(v)
    return sum(x*y for x,y in zip(u,v))
def readout(rows,x):
    return [rnd(dot(a,x)) for a in rows]
def observe(x):
    z=[dot(a,x) for a in A]
    base=[p//Q for p in z]
    s=sorted(range(36),key=lambda i:(-(z[i]%Q),i))
    for i in s[:Q-sum(base)]:base[i]+=1
    assert sum(base)==Q
    return base+readout(B,x)
def verify(piece):
    low,high=piece['lo'],piece['hi']
    valid=[j for j,v in enumerate(C) if low<=v<=high]
    edges=[(j,k,C[k]-C[j],h)for h in (low,high)for j,x in enumerate(C)if x<h for k,y in enumerate(C)if y>h]
    assert len(valid)+len(edges)==piece['vertices']
    assert len(piece['coeff'])==len(piece['bounds'])==18
    maxacc=0
    for i,row in enumerate(piece['coeff']):
        assert len(row)==7 and all(type(x)==int and abs(x)<2**31 for x in row)
        norm=sum(map(abs,row));maxacc=max(maxacc,norm*Q+Q//2)
        v=[Q*t-dot(row,col)for t,col in zip(T[i],zip(*B))]
        candidates=[(abs(v[j]),1) for j in valid]
        candidates.extend((abs((C[k]-h)*v[j]+(h-C[j])*v[k]),d)for j,k,d,h in edges)
        ticks=max((2*num+den*(norm+2*Q))//(2*den*Q) for num,den in candidates)
        assert ticks==piece['bounds'][i]
    assert maxacc<2**63
    return maxacc
assert [p['symbol']for p in plan['branches']]==[0,1,2,3]
edges=[p['lo']for p in plan['branches']]+[Q]
assert edges[0]==-Q and all(x<y for x,y in zip(edges,edges[1:]))
assert [p['hi']for p in plan['branches']]==edges[1:]
peak=max(verify(p)for p in plan['branches'])
upper=max(max(p['bounds'])for p in plan['branches'])
assert upper==plan['worst']
u,v=data['u'],data['v']
z=observe(u)
assert z==observe(v)
def probe(k,N=128):
    # Round a convex mixture of u,v and search a bounded one-coordinate transport.
    a=[(N-k)*x+k*y for x,y in zip(u,v)]
    p=[x//N for x in a]
    order=sorted(range(33),key=lambda j:(-(a[j]%N),j))
    for j in order[:Q-sum(p)]:p[j]+=1
    for step in range(1,4):
        for i in range(33):
            for j in range(33):
                p[i]+=step;p[j]-=step
                if observe(p)==z:return p
                p[i]-=step;p[j]+=step
    raise AssertionError(k)
witness=[u]+[probe(i)for i in range(1,128)]+[v]
for p in witness:
    assert len(p)==33 and sum(p)==Q and all(type(x)==int and x*1650>=Q for x in p) and observe(p)==z
scores=[readout(T,p)[11] for p in witness]
bounds=[]
for bits in range(8):
    values=scores[::128//(1<<bits)]
    assert len(values)==1+(1<<bits)
    distance=min(x-y for x,y in zip(values,values[1:]))
    assert distance>0
    bounds.append((distance+1)//2)
physical=[[Q*int(i==j)for i in range(33)]for j in range(33)]+witness
def symbol(p):
    s=dot(C,p)
    return sum(s>=cut*Q for cut in edges[1:-1])
actual=[]
for x in physical:
    k=symbol(x)
    piece=plan['branches'][k]
    assert edges[k]*Q<=dot(C,x)<=edges[k+1]*Q
    output=readout(piece['coeff'],readout(B,x))
    target=readout(T,x)
    deltas=[abs(a-b)for a,b in zip(output,target)]
    assert all(a<=b for a,b in zip(deltas,piece['bounds']))
    actual.append(max(deltas))
print(json.dumps(dict(lower_for_0_to_7_bits=bounds,upper=upper,
    trial_worst=max(actual),peak=peak,
    three_scores=scores[::64],symbols=[symbol(p)for p in witness[::64]])))
