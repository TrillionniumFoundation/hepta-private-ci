"""Independent integer proof of a one-bit side channel for the archived Q24 problem."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
data=json.loads((root/'history_observation.json').read_text())['fit53']['quantized']
plan=json.loads((root/'history_onebit.json').read_text())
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
def verify(poly):
    sign=poly['sign'];R=[sign*x for x in C]
    # Each extreme point is a permitted vertex or a two-vertex edge crossing.
    # A crossing is held in numerator / denominator form. No floating point.
    valid=[j for j,x in enumerate(R) if x>=0]
    edges=[(j,k,R[k]-R[j])for j,x in enumerate(R)if x<0 for k,y in enumerate(R)if y>0]
    assert len(valid)+len(edges)==poly['vertices']
    assert len(poly['coeff'])==len(poly['bounds'])==18
    maxacc=0
    for i,row in enumerate(poly['coeff']):
        assert len(row)==7 and all(type(x)==int and abs(x)<2**31 for x in row)
        norm=sum(map(abs,row));maxacc=max(maxacc,norm*Q+Q//2)
        v=[Q*t-dot(row,col)for t,col in zip(T[i],zip(*B))]
        candidates=[(abs(v[j]),1) for j in valid]
        candidates.extend((abs(R[k]*v[j]-R[j]*v[k]),d) for j,k,d in edges)
        # ceil/floor-free numerator bound for integral output error.
        ticks=max((2*num+den*(norm+2*Q))//(2*den*Q) for num,den in candidates)
        assert ticks==poly['bounds'][i]
    assert maxacc<2**63
    return maxacc
assert [p['sign']for p in plan['branches']]==[-1,1]
peak=max(verify(p)for p in plan['branches'])
upper=max(max(p['bounds'])for p in plan['branches'])
assert upper==plan['worst']<=47151
u,v=data['u'],data['v']
for x in (u,v):
    assert len(x)==33 and sum(x)==Q and all(type(a)==int and a>=0 for a in x)
assert observe(u)==observe(v)
gap=max(abs(x-y)for x,y in zip(readout(T,u),readout(T,v)))
lower=(gap+1)//2
assert lower==69158 and 1000*upper<=3*Q<1000*lower
physical=[[Q*int(i==j)for i in range(33)]for j in range(33)]+[u,v]
actual=[];bits=[]
for x in physical:
    bit=int(dot(C,x)>=0)
    z=plan['branches'][bit]
    output=readout(z['coeff'],readout(B,x))
    target=readout(T,x)
    e=[abs(p-q)for p,q in zip(output,target)]
    assert all(a<=b for a,b in zip(e,z['bounds']))
    actual.append(max(e));bits.append(bit)
assert bits[-2]!=bits[-1]
print(json.dumps(dict(no_bit_lower=lower,one_bit_upper=upper,tested_worst=max(actual),
    witness_bits=bits[-2:],witness_errors=actual[-2:],max_decode_accumulator=peak)))
