"""Independent per-block check by streaming every 10! permutation once.

Each of the 24 score tables (12 original / 6 selective / 6 dual review)
is evaluated for every matching. This does not enumerate their product.
"""
from itertools import permutations, islice
from math import factorial
import numpy as np


def audit(blocks,local_dp):
    n=10
    basis=np.array([1,11,121,1331],dtype=np.int32)
    packed=blocks.astype(np.int32)@basis
    totals=np.zeros((len(blocks),11**4),dtype=np.int64)
    count=0
    source=permutations(range(n))
    rows=np.arange(n)
    while count<factorial(n):
        chunk=min(32768,factorial(n)-count)
        p=np.fromiter(islice(source,chunk),dtype=np.dtype(("u1",(n,))),count=chunk)
        for i,weights in enumerate(packed):
            labels=weights[rows,p].sum(axis=1,dtype=np.int32)
            totals[i]+=np.bincount(labels,minlength=11**4)
        count+=chunk
    if next(source,None) is not None or not np.all(totals.sum(axis=1)==factorial(n)):
        raise ArithmeticError("enumeration failed")
    keys=0
    for i,table in enumerate(blocks):
        summary={}
        for code in np.flatnonzero(totals[i]):
            m,u,z,c=(int(code//b)%11 for b in basis)
            num=int(totals[i,code])
            row=summary.setdefault((m,u,z),[n+1,-1,0,0])
            row[0]=min(row[0],c)
            row[1]=max(row[1],c)
            row[2]+=num
            row[3]+=num*c
        if summary!={k:v[:4] for k,v in local_dp(table).items()}:
            raise ArithmeticError("independent exhaustive enumeration disagrees")
        keys+=len(summary)
    return dict(tables=len(blocks),permutations_each=count,
                table_permutation_pairs=count*len(blocks),verified_summary_cells=keys)
