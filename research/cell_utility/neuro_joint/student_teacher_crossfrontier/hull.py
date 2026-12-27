"""Upper envelopes over affine savings, with exact arithmetic."""
from fractions import Fraction as F

Z,O = F(0),F(1)


def require(yes):
    if not yes:
        raise ArithmeticError("invalid frontier certificate")


def knots(lines,lo,hi):
    # Lines are (intercept, slope). Keep a stack of first intersections.
    top = {}
    for c,m in lines:
        if m not in top or top[m]<c:
            top[m] = c
    stack = []
    for m,c in sorted(top.items()):
        while stack:
            start,c0,m0 = stack[-1]
            at = (c0-c)/(m-m0)
            if start is None or start<at:
                break
            stack.pop()
        stack.append((at if stack else None,c,m))
    return [lo]+[z for z,_,_ in stack if z is not None and lo<z<hi]+[hi]


def crossing(cloud):
    # Optimize the worst of two gains across a convex hull.
    lines = [(y,x-y) for key,x,y in cloud]
    value,z = min((max(c+z*m for c,m in lines),z) for z in knots(lines,Z,O))
    pure = max((min(x,y),key) for key,x,y in cloud)
    active = [(x-y,key,x,y) for key,x,y in cloud if z*x+(1-z)*y==value]
    left,right = min(active),max(active)
    if z==0 or left[0]>=0:
        atoms = [(O,right if z==0 else left)]
    elif z==1 or right[0]<=0:
        atoms = [(O,left if z==1 else right)]
    else:
        p = right[0]/(right[0]-left[0])
        atoms = [(p,left),(1-p,right)]
    x = sum(w*pt[2] for w,pt in atoms)
    y = sum(w*pt[3] for w,pt in atoms)
    require(all(w>0 for w,pt in atoms) and sum(w for w,pt in atoms)==1)
    require(min(x,y)==value and pure[0]<=value)
    return dict(pure=pure[0],pure_key=pure[1],margin=value,weight_air=z,
                primal=[(pt[1],w) for w,pt in atoms],gains=[x,y])


def feasible(cloud):
    # For all points require y + z*(x-y) <= 0, 0 <= z <= 1.
    lo,hi = Z,O
    for _,x,y in cloud:
        if x>y:
            hi = min(hi,-y/(x-y))
        elif x<y:
            lo = max(lo,y/(y-x))
        elif x>0:
            return None
    return None if lo>hi else (lo,hi)


def join(first,second):
    if first is None or second is None:
        return None
    lo = max(first[0],second[0])
    hi = min(first[1],second[1])
    return (lo,hi) if lo<=hi else None
