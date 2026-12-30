"""Dev-only exhaustive maximum coverage under the serial two-fresh-trajectory constraint."""
import sys
from pathlib import Path
from itertools import permutations
from collections import Counter
import run as R
from editor import budget,masks,powers
def check(root):
    _,D,y,*_=R.read_dev(root)
    names,obs,bits,before=D
    columns,_=masks(bits,range(len(obs)))
    c=sum(1<<j for j,v in enumerate(before) if v>0 and y[j]>0)
    b=sum(1<<j for j,v in enumerate(before) if v>0 and y[j]<0)
    robust=lambda u:len({obs[j][2] for j in powers(u)})>=2
    possible=[v for v in budget(names,columns,c,b,'triplet') if robust(v)]
    limits=R.load('SUPPORT.json')['families']['triplet']['2']
    assert len(possible)==limits['patterns']==4
    cache={}
    for k in range(5):
        hist=Counter()
        for order in permutations(possible,k):
            covered=0
            for item in order:
                if not robust(item&~covered):break
                covered|=item
            else:hist[covered.bit_count()]+=1
        cache[str(k)]={str(n):c for n,c in hist.items()}
    print(R.pack(dict(union=limits['union'],exact_length=cache,greedy=R.load('DEV.json')['stats']['triplet']['averted'],
                        optimum=max(int(n) for z in cache.values() for n in z))).decode())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    check(Path(sys.argv[1]).resolve())
