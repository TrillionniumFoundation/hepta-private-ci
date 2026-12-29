"""Exact rational distribution from observed suffixes and Q48 HCSN table masses."""
from pathlib import Path
from dataclasses import dataclass
from bisect import bisect_right
from itertools import accumulate
from types import MappingProxyType
import math,random,sys,argparse,json,struct
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/('causal_'+k+'_20261229')) for k in ('lexical','lex_exact')]
import exact
from runtime import Head,load_table,sha,mass,GAIN,Q,LIMIT,check,SIZES
check(exact.GAIN==GAIN and exact.Q==Q,'incompatible kernel')


def base(folder,size):
    f,t=load_table(folder,size)
    return f,tuple(tuple(map(int,mass(row))) for row in t)


def context(head,ctx):
    check(type(ctx)==bytes and len(ctx)>0,'context')
    entries=[]
    for k in range(1,min(len(ctx),5)+1):
        counts=head.v.get(ctx[-k:])
        if counts:
            row=dict(counts)
            n=sum(row.values())
            check(0<n<=head.steps<=LIMIT,'count')
            entries.append((GAIN[k-1],MappingProxyType(row),n))
    return tuple(entries)


@dataclass(frozen=True)
class Dist:
    # All keys and counts are frozen before the target is read.
    masses:tuple
    levels:tuple

    def target(self,y,op):
        check(type(y)==int and 0<=y<256,'byte')
        m=self.masses[y]
        layers=[(g,row.get(y,0),n) for g,row,n in self.levels]
        a,b=exact.reference(m,layers)
        if op:
            u,v=op(m,layers)
            check((u,v)==(a,b),'HIA drift')
            return u,v
        return a,b

    def all(self,op=None):
        # Collapse the dense update into a base scale and nonnegative sparse corrections.
        scale,den,delta=1,Q,{}
        for g,row,n in self.levels:
            scale*=g
            delta={y:g*v for y,v in delta.items()}
            for y,c in row.items():delta[y]=delta.get(y,0)+c*den
            den*=g+n
        nums=tuple(scale*v+delta.get(y,0) for y,v in enumerate(self.masses))
        check(sum(nums)==den and min(nums)>0,'distribution')
        if op:
            for y,v in enumerate(nums):
                check(self.target(y,op)==(v,den),'full HIA')
        return nums,den


def evaluate(f,table,head,query,op):
    check(2<=len(query)<=LIMIT+1-head.steps,'query')
    keys=f.encode(query[:-1])
    losses,original=[],[]
    hits=parent=0
    for j,key in enumerate(keys,1):
        ctx=query[max(0,j-5):j]
        dist=Dist(table[key],context(head,ctx))
        nums,b=dist.all()
        y=query[j]
        a,d=dist.target(y,op)
        check((nums[y],b)==(a,d),'target law')
        hits+=int(nums.index(max(nums))==y)
        parent+=int(dist.masses.index(max(dist.masses))==y)
        losses.append(exact.nll(a,b))
        original.append(exact.nll(dist.masses[y],Q))
        head.learned(ctx,y)
    return dict(targets=len(keys),top1=hits,frozen_top1=parent,edited_nll=math.fsum(losses)/len(keys),
                frozen_nll=math.fsum(original)/len(keys),maximum_nll=max(losses))


def generate(f,table,head,prompt,steps,seed,op):
    check(1<=len(prompt)<=2048 and 1<=steps<=256 and len(prompt)-1+steps+head.steps<=LIMIT,'prompt')
    rng=random.Random(seed)
    head.support(prompt)
    seq=prompt
    for _ in range(steps):
        i=f.encode(seq)[-1]
        nums,den=Dist(table[i],context(head,seq[-5:])).all(op)
        y=bisect_right(tuple(accumulate(nums)),rng.randrange(den))
        head.learned(seq[-5:],y)
        seq+=bytes([y])
    raw=seq[len(prompt):]
    return dict(sample_hex=raw.hex(),text=raw.decode(errors='replace'),
                valid_utf8=raw.decode(errors='replace').encode()==raw)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('tables',type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('--support',type=Path)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--query',type=Path)
    g.add_argument('--prompt',default='The sun rose above ')
    p.add_argument('--steps',type=int,default=64)
    p.add_argument('--seed',type=int,default=291229)
    p.add_argument('--hia',action='store_true')
    a=p.parse_args()
    f,t=base(a.tables,a.size)
    op=exact.Kernel() if a.hia else None
    h=Head()
    if a.support:
        with a.support.open('rb') as r:h.support(r.read(LIMIT+2))
    if a.query:
        with a.query.open('rb') as r:result=evaluate(f,t,h,r.read(LIMIT+2),op)
    else:
        result=generate(f,t,h,a.prompt.encode(),a.steps,a.seed,op)
    result.update(size=a.size,weight_bytes=len(h.pack()),external_actions=0,authority='DENY_ALL',
                  arithmetic='integer posterior given Q48 prior',hia_calls=op.calls if op else 0)
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':main()
