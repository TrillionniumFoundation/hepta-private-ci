"""Exact finite uniform ranks. No sampling is performed at import. The CLI
uses only exhaustive synthetic checks and does not access real inputs."""
from pathlib import Path
from math import comb
from itertools import combinations
from hashlib import sha256
from collections import Counter
import os,json,secrets
FULL=1536
SIZE=768
def need(x):
    if not x:raise ValueError('draw consistency check failed')
def encode(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')
def unrank(n,k,r):
    total=comb(n,k)
    need(type(r)is int and 0<=k<=n and 0<=r<total)
    ans=[]
    for j in range(n):
        if k==0:break
        included=total*k//(n-j)
        if r<included:
            ans.append(j);total=included;k-=1
        else:r-=included;total-=included
    need(k==0 and r==0)
    return ans
def once(p,producer):
    # Reserve the fixed name BEFORE requesting entropy. A partial write or
    # failure is a hard stop, never an excuse to reroll.
    if p.exists():
        need(p.is_file()and not p.is_symlink())
        return p.read_bytes()
    with p.open('xb')as f:
        b=producer()
        f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(p.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    need(p.read_bytes()==b)
    return b
def draw_bound(path,tag,limits):
    need(all(type(n)is int and n>0 for n in limits))
    lock=sha256(encode([tag,limits])).hexdigest()
    def produce():
        # randbelow uses rejection with unbiased OS randomness. No rank is
        # obtained by truncating a continuous float or taking a remainder.
        return encode({'commitment':lock,'tape':[secrets.randbelow(v)for v in limits]})
    raw=once(path,produce)
    record=json.loads(raw);need(raw==encode(record)and record['commitment']==lock)
    tape=record['tape']
    need(len(tape)==len(limits)and all(type(x)is int and 0<=x<n for x,n in zip(tape,limits,strict=True)))
    return tape
def calibration(owner,commitment):
    r=draw_bound(owner/'row_rank.json',['MetaQA5-rows-once-v1',commitment],[comb(FULL,SIZE)])[0]
    return unrank(FULL,SIZE,r)
def test():
    total=0
    for n in range(1,12):
        for k in range(n+1):
            for i,v in enumerate(combinations(range(n),k)):
                need(tuple(unrank(n,k,i))==v);total+=1
    pop=12;size=6;segment=set(range(7));error={0,1,3}
    empirical=Counter()
    for r in range(comb(pop,size)):
        seen=set(unrank(pop,size,r))
        empirical[len(seen&segment),len(seen&error)]+=1
    for m in range(size+1):
        for e in range(min(m,len(error))+1):
            multiplicity=comb(len(error),e)*comb(len(segment-error),m-e)*comb(pop-len(segment),size-m)
            need(multiplicity==empirical[m,e])
    need(unrank(FULL,SIZE,0)==list(range(SIZE)))
    need(unrank(FULL,SIZE,comb(FULL,SIZE)-1)==list(range(FULL-SIZE,FULL)))
    return dict(code=sha256(Path(__file__).read_bytes()).hexdigest(),synthetic=True,
            small_subsets=total,hypergeometric_subsets=comb(pop,size),large_boundary_ranks=2)
if __name__=='__main__':print(json.dumps(test(),sort_keys=True,indent=2))
