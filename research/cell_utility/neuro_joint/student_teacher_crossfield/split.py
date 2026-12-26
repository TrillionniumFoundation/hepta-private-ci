"""Optimize partitions of the visible grammar signatures, keeping all action laws unchanged."""
from functools import lru_cache

from . import field as f

check=f.check


def partition(values):
    # For each number of nonempty symbols, fix the least index in the next block.
    # This enumerates every unlabeled set partition exactly once.
    @lru_cache(maxsize=None)
    def best(mask,count):
        if count==1:
            return values[mask],(mask,)
        first=mask&-mask
        choices=mask^first
        result=None
        left=choices
        while left:
            if left.bit_count()>=count-1:
                prev,parts=best(left,count-1)
                candidate=(prev+values[mask^left],(mask^left,*parts))
                if result is None or candidate>result:
                    result=candidate
            left=(left-1)&choices
        check(result is not None)
        return result
    all_bits=len(values)-1
    check(not all_bits&(all_bits+1))
    return [best(all_bits,m) for m in range(1,all_bits.bit_count()+1)]


def evaluate(atoms,keys,weights,total,grammar):
    table=f.ceiling(weights)
    full=len(table)-1
    masks=f.bits(atoms)
    results={}
    for j,name in enumerate(f.SLICES):
        vector=[v[j] for v in table]
        menu=partition(vector)
        check(menu[-1][0]==grammar[j])
        check(all(a[0]<=b[0] for a,b in zip(menu,menu[1:])))
        named={key:vector[code]+vector[full^code] for key,code in masks.items()}
        check(max(named.values())<=menu[1][0])
        result=dict(denominator=(4 if j==4 else 1)*total,base=vector[full],
                    grammar=grammar[j],named=named,partitions=menu,
                    symbols=next(i+1 for i,v in enumerate(menu) if v[0]==grammar[j]),
                    witness=f.witness(keys,weights,j))
        check((result["witness"] is None)==(result["base"]==result["grammar"]))
        results[name]=result
    return results
