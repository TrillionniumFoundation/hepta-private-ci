"""Check all decisions against the exact binary64 coefficients and integer inputs."""
from pathlib import Path
import sys

import numpy as np

from talk_circuit_run import inputs
from talk_compact import assess
from talk_cover import OPTIONS
from talk_data import need
from talk_fit import wire
from talk_native import BITS,cover,separation
from talk_words import joint,system


def fractions(w):
    need(np.isfinite(w).all())
    pairs = [float(x).as_integer_ratio() for x in w.ravel()]
    divisor = max(d for _,d in pairs)
    need((divisor&(divisor-1))==0)
    values = [n*(divisor//d) for n,d in pairs]
    return np.array(values,dtype=object).reshape(w.shape),divisor


def exact(z,w,table):
    big,den = fractions(w)
    sets = [np.flatnonzero(col).tolist() for col in table.T]
    result = []
    ties = [0,0]
    for i in range(z.shape[0]):
        sl = slice(z.indptr[i],z.indptr[i+1])
        row = np.zeros(w.shape[1],dtype=object)
        for j,c in zip(z.indices[sl],z.data[sl]):
            need(int(c)==c)
            row += int(c)*big[j]
        scores = row.tolist()
        budgets = [sum(scores[j] for j in ks) for ks in sets]
        choices = []
        for h,v in enumerate((scores,budgets)):
            leader = max(v)
            ties[h] += int(v.count(leader)>1)
            choices.append(v.index(leader))
        result.append(choices)
    return np.array(result).T,den.bit_length()-1,ties


def certify(s,gap,l1):
    chosen = s.argmax(axis=1)
    rows = np.arange(len(s))
    ok = 2*(s[rows,chosen,None]-s)>l1[:,None]*gap[chosen]
    ok[rows,chosen] = True
    return chosen,ok.all(axis=1),np.sum(~ok,axis=1)


def audit(x,y,source,z,truth):
    g,b,active = system(x,y)
    w = joint(g,b,64)
    table = cover(active)
    ref,exp,ties = exact(z,w,table)
    zint = z.astype(np.int64)
    l1 = abs(zint).sum(axis=1).A1
    check = (separation(np.eye(len(active),dtype=np.int64)),separation(table))
    stats = {}
    remaining = np.ones_like(ref,dtype=bool)
    for bits in BITS:
        q = np.rint(w*(1<<bits)).astype(np.int64)
        score = zint@q
        rows = []
        for j,s in enumerate((score,score@table)):
            best,qualified,rivals = certify(s,check[j],l1)
            wrong = ref[j]!=best
            need(not np.any(wrong&qualified))
            rows.append(dict(accepted=int(qualified.sum()),different=int(wrong.sum()),
                             available=int(remaining[j].sum()),resolved=int((qualified&remaining[j]).sum()),
                             rivals=int(rivals.sum()),maximum=int(rivals.max())))
            remaining[j] &= ~qualified
        stats[str(bits)] = rows
    return dict(exponent=exp,ties=ties,levels=stats,unresolved=remaining.sum(axis=1).tolist(),
                unresolved_rows=int(remaining.any(axis=0).sum()),
                exact=assess((active[ref[0]],OPTIONS[4][ref[1]]),truth))


if __name__=="__main__":
    print(wire(audit(*inputs(*sys.argv[1:3]))),end="")
