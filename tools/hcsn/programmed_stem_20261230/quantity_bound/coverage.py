"""Supplemental post-score diagnostic. Exact expectation for uniform reference permutations."""
from pathlib import Path
import sys,json
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import load,show,verify,N

def values(numbers):
    if len(numbers)==1:return {numbers[0]}
    # Break mirror symmetry at the final node by keeping the first leaf on the left.
    out=set()
    for k in range(0,len(numbers)-1):
        for ix in combinations(range(1,len(numbers)),k):
            a=values(tuple(numbers[i] for i in (0,)+ix))
            b=values(tuple(numbers[i] for i in range(1,len(numbers)) if i not in ix))
            for x in a:
                for y in b:
                    out.update((x+y,abs(x-y),x*y))
                    if y:out.add(x/y)
                    if x:out.add(y/x)
    return out

def option_sets(inv,mode):
    required=inv['X' if mode=='X_all' else 'W']
    optional=inv['U'][len(required):] if mode=='W_all_unit_subset' else ()
    cum=set()
    for k in range(1,4):
        extra=k+1-len(required)
        if 0<=extra<=len(optional):
            for add in combinations(optional,extra):
                cum.update(values(required+add))
        yield set(cum)

def quantile(data,q):
    return sorted(data)[int((len(data)-1)*q)]

def evaluate(path):
    frozen=verify()
    inventories,refs,_=load(path,True)
    freq=Counter(refs)
    nested=json.loads((Path(__file__).resolve().parent/'RESULTS.json').read_bytes())['actual']
    answer={}
    for mode,base in [('X_all','X'),('W_all','W'),('W_all_unit_subset','U')]:
        counts=[]
        for row,ref in zip(inventories,refs,strict=True):
            current=[]
            for v in option_sets(row,mode):
                hits=sum(freq[x] for x in v)
                n_integer=sum(x.denominator==1 for x in v)
                current.append((int(ref in v),hits,len(v),n_integer))
            counts.append(current)
        rows=[]
        for i,level in enumerate(zip(*counts,strict=True)):
            match,hits,sizes,integral=zip(*level,strict=True)
            n=sum(match)
            assert n<=nested[base]['once']['cumulative'][i]
            active=[k for k in sizes if k]
            # Exact average over permutations or over all fixed-point-free permutations.
            m=F(sum(hits),N)
            b=F(sum(hits)-n,N-1)
            def quantiles(x):
                return [quantile(x,t) for t in (0,.5,.9,1)]
            rows.append(dict(k=i+1,nonempty=len(active),right_if_chosen_by_oracle=n,
                         uniform_permutation_expected=str(m),no_fixed_index_expected=str(b),
                         no_fixed_index_difference=str(n-b),
                         candidate_quantiles_nonempty=quantiles(active),
                         integer_candidates_nonempty=quantiles([n for k,n in zip(sizes,integral) if k]),
                         only_one=sum(x==1 for x in sizes),
                         success_and_ambiguous=sum(v and n>1 for v,n in zip(match,sizes)),
                         success_multiple_integers=sum(v and n>1 for v,n in zip(match,integral))))
        answer[mode]=rows
    return dict(original_freeze=frozen,n=N,supplemental=True,curves=answer,
        more_than_four_leaves={m:sum(len(inv[m])>4 for inv in inventories) for m in ('X','W')})
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    assert values((F(8),F(2)))=={F(10),F(6),F(16),F(4),F(1,4)}
    assert F(21) in values(tuple(map(F,[2,3,4,5])))
    show(evaluate(Path(sys.argv[1])))
