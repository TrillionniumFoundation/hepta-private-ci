"""Checked 64-bit quotient walk and a full-width reference fallback."""
from struct import Struct
from ..direct_repeated.study import check
from ..direct_cancel_exact.compare import direct


FRAME = Struct("<10I")
MAX = (1<<64)-1


def greater(a,b,c,d):
    check(0<=a<=MAX and 0<=c<=MAX and 0<b<=MAX and 0<d<=MAX,"fraction")
    for i in range(1,130):
        q,x = divmod(a,b)
        t,y = divmod(c,d)
        if q!=t:
            return q>t,i
        if not x or not y:
            return x>y,i
        a,b,c,d = d,y,b,x
    raise ArithmeticError("iteration bound")


def reference(frame,room=16):
    if len(frame)!=40 or room<16:
        return (102,None),0
    x = FRAME.unpack(frame)
    r,k,b,u,n,c,L,a,z,h = x
    if not (1<=r<=8 and k in (2,3) and b>0 and u+n+c==b and (k==3 or n==0)
            and L>0 and h<=L and a<=z<=2*L):
        return (100,None),0
    Y = 2*k*max(r-1,1)
    if b*b>MAX//(2*Y*L):
        return (103,None),0
    ok,w,v,bits = direct(x)
    if r==1:
        return ((0,(0,1)) if ok else (1,None)),0
    J = (b-u)**2+n*n+c*c
    K = h*J+(r-1)*z*b*b-r*a*b*b
    M = Y*L*b*u
    W = min(M,(k-1)*max(0,K))
    V = Y*L*b*b
    if not W:
        check(not ok,"zero shift")
        return (1,None),0
    buy,steps = greater(W,V,2*(k-1)*(r-1)*z*b*b,2*M-W)
    check(ok==buy and (not ok or (w,v)==(W,V)),"ratio identity")
    return ((0,(W,V)) if buy else (1,None)),steps


def resolve(x):
    """Unsupported byte widths never enter the narrower kernel."""
    ok,w,v,_ = direct(x)
    if not all(0<=t<1<<32 for t in x):
        return None,None,0,(ok,w,v)
    frame = FRAME.pack(*x)
    expected,steps = reference(frame)
    status,ans = expected
    check(status in (0,1,103),"input contract")
    if status!=103:
        check(ok==(status==0) and (not ok or ans==(w,v)),"exact output")
    return frame,expected,steps,(ok,w,v)
