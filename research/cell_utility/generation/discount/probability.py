"""Non-additive continuation counts built from an additive top-order table."""
import numpy as np
from ..data import require
from ..suffix import combine,lookup,suffix,merge,ORDERS

def levels(table,kn=True):
    ids,n = table
    out = {5:table}
    for j in reversed(range(5)):
        if kn:
            full = out[j+1][0]
            out[j] = combine(suffix(full,j),np.ones_like(full))
        else:
            out[j] = combine(suffix(ids,j),n)
    return out


def build(rows):
    order = {}
    for j in ORDERS:
        k,v = rows[j]
        h,total = combine(k>>9,v)
        p,l = combine(k>>9,np.ones_like(v))
        require(np.array_equal(h,p) and np.all(l<=total),"support")
        order[j] = k,v,h,total,l
    order[0] = np.zeros(257,dtype=np.int64)
    order[0][rows[0][0]] = rows[0][1]
    return order


def layout_size(table):
    return table[0].nbytes+sum(x.nbytes for j in ORDERS for x in table[j])


def evaluate(table,queries,discount):
    prior = table[0]
    p = (prior[queries&511]+1/256)/(prior.sum()+257/256)
    def step(u,a,b,t):
        if discount is None:
            return np.where(b>0,(a+t*u)/np.maximum(b+t,1),u)
        require(0<discount<1,"discount")
        return np.where(b>0,(np.maximum(a-discount,0)+discount*t*u)/np.maximum(b,1),u)
    for j in ORDERS:
        k,v,h,total,l = table[j]
        key = suffix(queries,j)
        a,b,t = lookup(k,v,key),lookup(h,total,key>>9),lookup(h,l,key>>9)
        p = step(p,a,b,t)
        if j==2:
            short = p
    skip = step(short,a,b,t)
    return p,.5*(skip+p)


def nonadditive(parts,joined):
    subset = [levels(v) for v in parts]
    pooled = levels(joined)
    return {j:sum(int(x[j][1].sum()) for x in subset)-int(pooled[j][1].sum())
            for j in range(6)}


def removed(parts,joined,index):
    alone = merge(parts[:index]+parts[index+1:])
    other = merge([joined,parts[index]],[1,-1])
    expected,actual = levels(alone),levels(other)
    for j in expected:
        require(all(np.array_equal(a,b) for a,b in zip(expected[j],actual[j],strict=True)),"withdrawal")
    return int(other[1].sum())
