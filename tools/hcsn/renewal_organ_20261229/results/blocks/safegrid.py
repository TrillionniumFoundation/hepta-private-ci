"""Exact preconditions for Q8 joint retention on a 1/6 grid. No dataset access."""
import math
D=12_000_000
Q=46_875
STEP=2_000_000
Y=1_200_000
R=1_828_800
R2=R**2
E=12
H=10_000
M=31_575_625
def encode(cmd):
    if type(cmd)not in (list,tuple)or len(cmd)!=4 or type(cmd[0])is not int or not 0<=cmd[0]<2**63:
        return None
    xyz=[]
    for v in cmd[1:]:
        if type(v)not in (int,float)or not -16<=v<=16 or not math.isfinite(v)or v*256!=round(v*256):
            return None
        xyz.append(round(v*256))
    return (cmd[0],*xyz)
def gap(q,i,j):
    return (Q*q[1]-STEP*i,Q*q[2]-Y,Q*q[3]-STEP*j)
def limits(d,plane):
    e=(E,0,E)if plane else(E,E,E)
    return (sum(max(abs(a)-b,0)**2 for a,b in zip(d,e)),
            sum((abs(a)+b)**2 for a,b in zip(d,e)))
def sphere(d):
    return sum(t*t for t in d)==R2+M
def dominates(o,n):
    # Horizontal certificate when the true y is exactly 0.1.
    if not sphere(o)or not sphere(n):return False
    dx=n[0]-o[0];dz=n[2]-o[2]
    for a,b in ((o[0],dx),(o[2],dz)):
        m=abs(a);u=b if a>=0 else -b
        if m and u>=0 and u*(M-H)-2*E*(abs(m*dx-u*o[0])+abs(m*dz-u*o[2]))>2*H*m:
            return True
    return False
def test_cell(o,n,plane):
    if o==n:return True
    if limits(o,plane)[0]>R2+H:return True
    if limits(n,plane)[1]<=R2-H:return True
    return plane and dominates(o,n)
def corners(old):
    # old is the already checked (slot,Q8 integer,Q8 integer,Q8 integer).
    i=3*old[1]//128;j=3*old[3]//128
    return ((i,j),(i,j+1),(i+1,j),(i+1,j+1))
def _safe(old,new,plane):
    a=encode(old);b=encode(new)
    if a is None or b is None or a[0]!=b[0]:return False
    if a==b:return True
    return all(test_cell(gap(a,i,j),gap(b,i,j),plane) for i,j in corners(a))
def safegrid(old,new):
    """All three axes have absolute uncertainty <= 1e-6. The object id must be unchanged."""
    return _safe(old,new,False)
def safeplane(old,new):
    """Stronger contract: exact target y=0.1. x,z each within 1e-6 of a multiple of 1/6."""
    return _safe(old,new,True)

