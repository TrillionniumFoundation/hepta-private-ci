"""Exact integer tests for STOP versus the two optionally legal terminal actions."""
from fractions import Fraction as F

from prefix import require

SCALE = 8192
STOP,LEFT,RIGHT,UNRESOLVED = 0,4,5,6


def utility(p,x):
    def u(r):
        return r-5*max(0,x-r)
    return p*u(1)+(1-p)*u(-1)-u(0)


def value(p,x,s):
    """s squared times the relative score for success probability p/s and offset x/s."""
    if x<=-s:
        return s*(2*p-s)
    if x<0:
        return (2*p-s)*s-5*(s-p)*(x+s)
    if x<s:
        return p*(7*s+5*x)-6*s*s
    return 6*s*(2*p-s)


def bounds(a,b,l,h,s):
    closest = max(l,min(h,0))
    return value(a,closest,s),max(value(b,l,s),value(b,h,s))


def decision(a,b,l,h,mask,s=SCALE):
    require(all(type(v) is int for v in (a,b,l,h,mask,s)) and
            s>0 and 0<=a<=b<=s and -3*s<=l<=h<=3*s and 0<=mask<=3,"terminal range")
    possible = False
    for bit,lo,hi,action in ((1,s-b,s-a,LEFT),(2,a,b,RIGHT)):
        if bit&mask:
            minimum,maximum = bounds(lo,hi,l,h,s)
            if minimum>0:
                return action
            possible |= maximum>0
    return UNRESOLVED if possible else STOP


def margin(a,b,l,h,mask,s,coefficient):
    radius = (12*(b-a)+coefficient*(h-l))*(2*s)
    ambiguous = False
    for bit,p,action in ((1,2*s-a-b,LEFT),(2,a+b,RIGHT)):
        if mask&bit:
            mid = value(p,l+h,2*s)
            if mid>radius:
                return action
            ambiguous |= mid+radius>0
    return UNRESOLVED if ambiguous else STOP


def grid(s):
    scores = {}
    for p in range(s+1):
        for x in range(-3*s,3*s+1):
            score = utility(F(p,s),F(x,s))
            require(score*s*s==value(p,x,s),"utility identity")
            scores[p,x] = score
    fee = max(abs(scores[p,x+1]-scores[p,x])*s for p in range(s+1) for x in range(-3*s,3*s))
    prob = max(abs(scores[p+1,x]-scores[p,x])*s for p in range(s) for x in range(-3*s,3*s+1))
    require(fee==5 and prob==12,"sharp constants")
    return scores


def histogram(s,point,mask):
    """An independent area count from direct point utilities, no use of endpoint inequalities."""
    tables = {action:[[0]*(6*s+2) for _ in range(s+2)] for action in (STOP,LEFT,RIGHT)}
    for p in range(s+1):
        for j in range(6*s+1):
            choices = [(F(0),0)]
            if mask&1:
                choices.append((point[s-p,j-3*s],-LEFT))
            if mask&2:
                choices.append((point[p,j-3*s],-RIGHT))
            best = -max(choices)[1]
            for option,d in tables.items():
                d[p+1][j+1] = int(option==best)+d[p][j+1]+d[p+1][j]-d[p][j]
    return tables


def enumerate_boxes(s=8):
    point = grid(s)
    for mask in range(4):
        tables = histogram(s,point,mask)
        for a in range(s+1):
            for b in range(a,s+1):
                for l in range(-3*s,3*s+1):
                    for h in range(l,3*s+1):
                        j,k = l+3*s,h+3*s+1
                        actions = [act for act,d in tables.items()
                                   if d[b+1][k]-d[a][k]-d[b+1][j]+d[a][j]>0]
                        winner = actions[0] if len(actions)==1 else UNRESOLVED
                        yield a,b,l,h,mask,winner
