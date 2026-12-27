"""Exact sparse byte suffix counts on the original projection, with no row export."""
import numpy as np

from .data import require,stream,BOS,END,SLOTS

ORDERS = range(1,6)


def keys(p):
    n = int(len(p.answer))
    a = np.zeros(n,dtype=np.int64)
    lengths = np.arange(n)-np.repeat(np.cumsum(p.size)-p.size,p.size)
    for i in reversed(range(1,6)):
        previous = np.roll(p.answer,i)
        previous[lengths<i] = BOS
        a = (a<<9)|previous
    return (a<<9)|p.answer


def combine(k,v):
    require(k.shape==v.shape and k.ndim==1 and k.dtype==v.dtype==np.int64 and len(k)>0,"size")
    order = np.argsort(k,kind="stable")
    ordered = k[order]
    start = np.r_[0,np.flatnonzero(ordered[1:]!=ordered[:-1])+1]
    out = np.add.reduceat(v[order],start)
    require(np.all((out>=0)&(out<2**31)),"counts")
    keep = out!=0
    return ordered[start[keep]],out[keep]


def merge(chunks,signs=None):
    if signs is None:
        signs = [1]*len(chunks)
    ids = np.concatenate([k for k,_ in chunks])
    weight = np.concatenate([s*v for (_,v),s in zip(chunks,signs,strict=True)])
    return combine(ids,weight)


def fit_sparse(repo):
    parts = [[] for _ in range(8)]
    known = set()
    for i,p in stream(repo,"train"):
        all_ids = keys(p)
        parts[i%8].append(np.unique(all_ids,return_counts=True))
        known.update(p.strings)
    owners = [merge(chunks) for chunks in parts]
    total = merge(owners)
    reverse = merge(owners[::-1])
    deleted = merge([total,owners[3]],[1,-1])
    held = merge([m for j,m in enumerate(owners) if j!=3])
    for a,b in [(total,reverse),(deleted,held),(total,merge([deleted,owners[3]]))]:
        require(all(np.array_equal(x,y) for x,y in zip(a,b)),"nonreversible")
    require(int(total[1].sum())==9885096,"targets")
    return owners,total,known


def hash_codes(full):
    s = full>>9
    a,b,c,d,e = [(s>>(9*j))&511 for j in (4,3,2,1,0)]
    two = (d*263+e)%SLOTS
    five = ((((a*263+b)*263+c)*263+d)*263+e)%SLOTS
    return {2:(two<<9)|(full&511),5:(five<<9)|(full&511)}


def suffix(full,k):
    return full&((1<<(9*(k+1)))-1)


def lookup(keys,counts,query):
    ix = np.searchsorted(keys,query)
    alive = ix!=len(keys)
    ix[~alive] = 0
    return np.where(alive&(keys[ix]==query),counts[ix],0)


def counts_by_order(table):
    ids,weight = table
    result = {}
    for i in ORDERS:
        k,v = combine(suffix(ids,i),weight) if i<5 else table
        j,z = combine(k>>9,v)
        result[i] = k,v,j,z
    for i,hashed in hash_codes(ids).items():
        k,v = combine(hashed,weight)
        j,z = combine(k>>9,v)
        result[-i] = k,v,j,z
    result[0] = np.bincount(ids&511,weights=weight,minlength=257)
    require(int(result[0][END])>0 and len(result[0])==257,"targets")
    return result


def predictions(table,query,n):
    v = table[0]
    zero = (v[query&511]+1/256)/(v.sum()+257/256)
    hashes = hash_codes(query)
    nums = {}
    for i in (*ORDERS,-2,-5):
        k,v,j,z = table[i]
        q = suffix(query,i) if i>0 else hashes[-i]
        nums[i] = lookup(k,v,q),lookup(j,z,q>>9)
    def add(prev,i,a=16):
        c,total = nums[i]
        return (c+a*prev)/(total+a)
    one = add(zero,1)
    two = add(one,2)
    old = add(one,-2)
    return dict(hashed=add(old,-5),scaled=add(add(one,-2,16*n),-5,16*n),
          exact_two=add(two,-5),skip=add(two,5),primary=add(add(add(two,3),4),5))
