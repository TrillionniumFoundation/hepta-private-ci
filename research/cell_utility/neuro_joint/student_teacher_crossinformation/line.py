"""Piecewise-linear upper bounds on value of binary classification."""
from collections import Counter
from fractions import Fraction as F

Z = F(0)
END = F(4)


def check(ok):
    if not ok:
        raise ArithmeticError("invalid classification envelope")


def options(name,masses):
    # Include only bins with positive gross savings. Equal breakpoints enter together.
    weights = Counter()
    for p,n in masses:
        if 4*p>n:
            weights[(4*p-n)/(p+n)] += p+n
    value,mass = Z,Z
    yield value,-mass,name
    for price in sorted(weights,reverse=True):
        value += price*weights[price]
        mass += weights[price]
        yield value,-mass,name


def envelope(lines):
    highest = {}
    for value,slope,k in lines:
        if slope not in highest or highest[slope]<(value,k):
            highest[slope] = value,k
    stack = []
    for slope,(value,key) in sorted(highest.items()):
        start = Z
        while stack:
            z,b,m,_ = stack[-1]
            start = (b-value)/(slope-m)
            if start>z:
                break
            stack.pop()
        stack.append((start if stack else Z,value,slope,key))
    check(stack[0][0]==0 and stack[-1][0]<=END)
    return stack


def at(records,t):
    i = len(records)-1
    while i>0 and records[i][0]>t:
        i -= 1
    _,b,m,k = records[i]
    return b+m*t,k


def positive(a,b,x,y):
    check(a<b)
    if x<=0 and y<=0:
        return None
    if x>0 and y>0:
        return (a,b,True,True)
    z = (a*y-b*x)/(y-x)
    return (a,z,True,False) if x>0 else (z,b,False,True)


def intervals(left,right):
    points = sorted({END,*[r[0] for r in left],*[r[0] for r in right]})
    gains = []
    regions = []
    for t in points:
        x,l = at(left,t)
        y,r = at(right,t)
        gains.append((x-y,t,l,r))
    for (x,a,*_),(y,b,*_) in zip(gains,gains[1:]):
        piece = positive(a,b,x,y)
        if piece is None:
            continue
        if regions and regions[-1][1]==piece[0] and piece[2]:
            prev = regions.pop()
            regions.append((prev[0],piece[1],prev[2],piece[3]))
        else:
            regions.append(piece)
    return dict(initial=gains[0],maximum=max(gains),partitions=len(points)-1,positive=regions)


def common(xs,ys):
    overlaps = []
    for a,b,c,d in xs:
        for e,f,g,h in ys:
            low,high = max(a,e),min(b,f)
            if low<high:
                overlaps.append((low,high,(low>a or c) and (low>e or g),
                                 (high<b or d) and (high<f or h)))
    return overlaps
