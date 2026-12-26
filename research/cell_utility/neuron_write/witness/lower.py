"""Integer bounds for the cost of imposing a vocabulary margin on an active query."""
from functools import lru_cache
from fractions import Fraction as F
import numpy as np

BASE = 4096
Q = 1<<40
CAP = BASE*32
UNIT = 10**6
ELOW = 2718281
LOG2_HIGH = 693148
SCALE = 10**10


@lru_cache(maxsize=1)
def bounds():
    up = [Q]
    down = [Q]
    d = 2*BASE*BASE
    for _ in range(CAP):
        up.append((up[-1]*(d-2*BASE+1)+d-1)//d)
        down.append(down[-1]*(BASE-1)//BASE)
    return np.array(up,dtype=np.int64),down


def log_lower(a,b):
    if not 0<a<=4*b:
        raise ValueError("log input")
    s = 0
    while a<b:
        a *= 2
        s += 1
    v = F(a-b,a+b)
    total = 2*sum((v**k)/k for k in range(1,24,2))
    return (SCALE*(total-F(s*LOG2_HIGH,UNIT)))//1


def propose(row,t):
    # Floating arithmetic only selects a feasible dual proposal.
    p = np.exp(row.astype(np.float64)-float(row.max()))
    total = p[t]
    p[t] = 0.
    n = min(len(row),128)
    top = np.argpartition(p,-n)[-n:]
    used = []
    a = total/np.e
    for j in top[np.argsort(-p[top])]:
        if p[j]<=a:
            break
        total += p[j]
        used.append(j)
        a = total/(np.e+len(used))
    if not used:
        return {}
    return {int(j):max(0,int((p[j]/a-1)*(UNIT-2))) for j in used}


def certificate(row,t,lam):
    if not (row.dtype==np.float32 and row.ndim==1 and 2<=len(row)<=100000 and
            type(t) is int and 0<=t<len(row) and bool((np.abs(row)<2**22).all())):
        raise ValueError("input")
    if not all(type(j) is int and 0<=j<len(row) and j!=t and type(w) is int and w>=0
               for j,w in lam.items()) or sum(lam.values())>=ELOW:
        raise ValueError("witness")
    # Power-of-two scaling of the exact input words. Differences are rounded outwards.
    q = row.astype(np.float64)*BASE
    low = np.floor(q).astype(np.int64)
    high = np.ceil(q).astype(np.int64)
    up,down = bounds()
    left = np.clip(low.max()-high,0,CAP)
    right = high.max()-low
    total = int(up[left].sum())
    amount = int(up[left[t]])*log_lower(ELOW-sum(lam.values()),ELOW)
    for j,w in lam.items():
        if right[j]<=CAP:
            amount += down[int(right[j])]*log_lower(UNIT+w,UNIT)
    return max(0,amount//total)
