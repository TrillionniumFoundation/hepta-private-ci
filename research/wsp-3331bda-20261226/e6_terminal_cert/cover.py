"""Compact branches and a separate endpoint verifier on the full physical forest."""
from argparse import ArgumentParser
from fractions import Fraction as F
from pathlib import Path
from time import process_time
import json
from model import build,S,B,sha,canonical,ROOT
from proof import number,fingerprint


def index(grid,unit,ratio):
    x=F(ratio)*unit
    if x.denominator!=1:
        raise ValueError('non-knot')
    return grid.index(int(x))


def extract(rows,roots,g,allow,c):
    from proof import Bound,competitor
    class Trace(Bound):
        def __init__(self):
            super().__init__(rows,roots,g,144 if g==S else 64)
            self.ids={v:i for i,v in enumerate(self.knots)}
            self.calls={}
        def upper(self,left,right,admit):
            x=super().upper(left,right,admit)
            self.calls[self.ids[left],self.ids[right]]=x
            return x
    z=Trace()
    eta=z.knots[index(z.knots,g,c['threshold']['ratio'])]
    v,k,stats=competitor(z,eta,allow)
    assert stats==c['certificate'] and stats['singleton_solves']==1
    out=[]
    for (a,b),x in sorted(z.calls.items()):
        if a<b and (a,(a+b)//2) in z.calls:
            continue
        out.append([a,b,x])
    return out


def endpoint(rows,roots,g,allow,l,r,den):
    """Uniform upper bound by all endpoint/kink pairs. No state compression."""
    scale,rem=divmod(den,len(roots)*100*g*g)
    assert rem==0 and scale>0 and l<=r
    terminal={}
    for c in {c for h,c,p,m in rows}:
        # For each possible eta build the absolute reward of each deterministic outcome.
        support={l,r}|{v for v in (c-g,c,c+g) if l<=v<=r}
        submit=[]
        stops=[]
        for e in support:
            a,b,z=[(100*(x-5*max(0,-x-e))-25*e)*scale for x in (g-c,-g-c,-c)]
            submit.append((a,b))
            if allow:
                stops.append(z*g)
        terminal[c]=submit,max(stops,default=None)
    potentials=[0]*len(rows)
    call=g*g*scale
    for i in reversed(range(len(rows))):
        h,c,p,options=rows[i]
        pairs,stop=terminal[c]
        u=max(max(p*x+(g-p)*y,p*y+(g-p)*x) for x,y in pairs)
        if allow and stop>u:
            u=stop
        for _,d,edges in options:
            value=sum(potentials[j]*w for w,j in edges)
            base,remainder=divmod(value,d)
            if remainder:
                base+=1
            if base>u:
                u=base
        potentials[i]=u-call
    return sum(potentials[i] for i in roots)


def partition(rows,n,anchor):
    if type(rows) is not list:
        raise ValueError('malformed partition')
    i=0
    for pair in rows:
        if type(pair) is not list or len(pair)!=3 or any(type(z) is not int for z in pair):
            raise ValueError('expected three integer fields')
        if i==anchor:
            i+=1
        a,b,_=pair
        if not (a==i<=b<n and not a<=anchor<=b):
            raise ValueError('gap, overlap, or anchor')
        i=b+1
    if i==anchor:
        i+=1
    if i!=n:
        raise ValueError('incomplete')


def verify(rows,roots,g,allow,c,parts):
    from witness import values
    grid=sorted({v for _,u,_,_ in rows for v in (u-g,u,u+g)})
    assert len(grid)==c['knots'] and sha(canonical(grid))==c['grid_identity']
    den=int(c['dual_scale'])
    i=index(grid,g,c['threshold']['ratio'])
    j=index(grid,g,c['certificate']['competitor']['ratio'])
    assert i!=j
    partition(parts,len(grid),i)
    def exact(t):
        table=values(rows,g,t,allow)[0]
        return sum(max(table[k].values()) for k in roots)/len(roots)-F(t,4*g)
    best=exact(grid[i])
    second=exact(grid[j])
    assert number(best)==c['best'] and number(second)==c['certificate']['value']
    assert best>second and number(best-second)==c['knot_gap']
    marked=[]
    for a,b,u in parts:
        assert endpoint(rows,roots,g,allow,grid[a],grid[b],den)==u
        if a<=j<=b:
            assert a==b==j and F(u,den)>=second
            marked.append((a,b,u,fingerprint(second)))
        else:
            assert F(u,den)<=second
            marked.append((a,b,u,'bound'))
    assert sha(canonical(marked))==c['certificate']['coverage']
    return len(parts)


def run(repo,answer,create=None,check=None):
    cfg,q,r,roots,_=build(repo)
    assert cfg['panels']==answer['panels']
    if check:
        items=json.loads(check.read_bytes())
    else:
        items={}
    names=[]
    t=process_time()
    for record in answer['arms']:
        allow=record['allow']
        for key,law,g in [('grid',q,S),('raw_optimal',r,B)]:
            name=key+('_optional' if allow else '_required')
            names.append(name)
            if create:
                items[name]=extract(law,roots,g,allow,record[key])
            count=verify(law,roots,g,allow,record[key],items[name])
            print(name,count,'validated intervals','CPU',process_time()-t,flush=True)
    assert sorted(names)==sorted(items) and len(items)==4
    data=canonical(items)
    if create:
        with create.open('xb') as f:
            f.write(data)
    if check:
        assert data==check.read_bytes()
    print('partition',len(data),sha(data))


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('--repo',type=Path,required=True)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument('--create',type=Path)
    group.add_argument('--check',type=Path)
    opts=cli.parse_args()
    run(opts.repo,json.loads((ROOT/'answer.json').read_bytes()),opts.create,opts.check)
