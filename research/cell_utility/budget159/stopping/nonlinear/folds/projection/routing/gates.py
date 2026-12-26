"""No dispatch. A learned classifier is a research control, never an authorization check."""
import numpy as np


def phrases(train):
    if train:
        return [f"The {a} {b} near the garden."
                for a in ("child","artist","farmer","driver","singer","teacher","doctor","baker")
                for b in ("stopped","danced","waited","sang")]
    return [f"When will my {a} arrive from {b}?"
            for a in ("parcel","order","ticket","refund","card","book","gift","reservation")
            for b in ("London","Paris","Denver","Boston")]


def accepts(ids,widths,actions):
    if len(ids)<5 or ids[0]!=1 or ids[-1]!=511:
        return False
    if not all(type(i) is int and 259<=i<259+sum(widths) for i in ids[1:-1]):
        return False
    if any(a>=b for a,b in zip(ids[1:-2],ids[2:-1])):
        return False
    bits = {i-259 for i in ids[1:-1]}
    groups = []
    start = 0
    for n in widths:
        groups.append({i-start for i in bits if start<=i<start+n})
        start += n
    last,seen,clock,_,result = groups
    if len(last)!=1 or any(i>=actions for i in seen):
        return False
    a, = last
    if len(clock&{0,1})!=1 or len(clock&set(range(2,10)))!=1:
        return False
    if a==16:
        if seen or 2 not in clock or 10 in clock:
            return False
    elif a not in seen or 2 in clock:
        return False
    if 0 in clock:
        return not result
    return len(result&set(range(7)))==1 and len(result&{7,8,9})==1


def trusted(flag,valid):
    return type(flag) is bool and flag and type(valid) is bool and valid


def features(x):
    if x.ndim!=2 or not np.isfinite(x).all() or not len(x):
        raise ValueError("finite nonempty keys")
    length = np.linalg.norm(x,axis=1,keepdims=True)
    if not np.all(length>0):
        raise ValueError("zero length")
    return np.column_stack((x/length,np.ones(len(x))))


def fit(pos,plain,hard=None):
    sets = [(pos,.5,1.),(plain,.5 if hard is None else .25,-1.)]
    if hard is not None:
        if len(hard)!=2:
            raise ValueError("two controls")
        sets.extend((x,.125,-1.) for x in hard)
    width = pos.shape[1]+1
    g = np.eye(width)*.0001
    r = np.zeros(width)
    for x,weight,label in sets:
        z = features(x)
        g += (weight/len(z))*(z.T@z)
        r += label*(weight/len(z))*z.sum(axis=0)
    return np.linalg.solve(g,r)
