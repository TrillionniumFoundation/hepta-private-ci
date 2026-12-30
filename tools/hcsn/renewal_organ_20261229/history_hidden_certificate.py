"""Independent Q24 simplex arithmetic. No model import or training."""
from fractions import Fraction as F
from array import array
from hashlib import sha256
import sys, json
C, Q, FLOOR = 72, 1 << 24, 4096
a = F(503,512)
M = array("i", (FLOOR + (Q - C*FLOOR)*(i==j) for i in range(C) for j in range(C)))
assert M.itemsize==4
if sys.byteorder!="little":M.byteswap()
digest=sha256(M.tobytes()).hexdigest()
assert digest=="87f2ab2123be17295be5a6b1a7928dc340359cfff70b0e9b02977106f1bc2dfb"
assert F(Q-C*FLOOR,Q)==a
def allocate(p):
    assert len(p)==C and sum(p)==Q and min(p)>=0
    u=[int(t) for t in p]
    order=sorted(range(C),key=lambda j:-(p[j]-u[j]))
    n=Q-sum(u)
    assert 0<=n<C
    for j in order[:n]:u[j]+=1
    assert sum(u)==Q and all(abs(u[j]-p[j])<1 for j in range(C))
    return u
def guard(raw):
    q=allocate(raw)
    y=allocate([FLOOR+x*a for x in q])
    for v,z in zip(y,raw):
        assert v>=FLOOR and v>=a*z+4094
    assert y[raw.index(max(raw))]==max(y)
    return y
# Check every remainder class for the second apportionment and all basis vectors.
for r in range(512):
    v=a*r
    assert 0<=v-int(v)<=F(511,512)
    assert FLOOR-a-(v-int(v))>4094
for i in range(C):
    x=[0]*C;x[i]=Q
    assert guard(x)==[FLOOR+(Q-C*FLOOR)*(i==j) for j in range(C)]
# A strict leader can become a tie at finite precision.
x=[F(Q,2)-F(1,4),F(Q,2)+F(1,4)]+[0]*(C-2)
y=guard(x)
assert x.index(max(x))==1 and y.index(max(y))==0 and y[0]==y[1]
print(json.dumps({"sha256":digest,"basis":C,"residues":512,"tie_witness":y[:2]}))
