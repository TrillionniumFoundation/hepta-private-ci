"""Post hoc finite-roster audit. No user inputs, labels or row-level predictions."""
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
from math import isqrt
from itertools import product
import hashlib
import json
import sys

HOME=Path(__file__).resolve().parent
SOURCE='8f8b79f48ebbc3ff42b5f2a0dfdbffdabbeb39aa88263a8496f6f379e6b22d01'
def must(cond,note):
    if not cond:raise ValueError(note)
def digest(b):
    return hashlib.sha256(b).hexdigest()
def extract(path):
    src=Path(path).read_bytes()
    must(digest(src)==SOURCE,'source identity')
    raw=json.loads(src)
    must(raw['split']=='train','split')
    out={}
    for arm,s in raw['summary'].items():
        x=out[arm]={k:s['rows'][k]for k in ('n','joint','clear','collision')}
        x['chain']={k:s['chain'][k]for k in ('worlds','all_steps')}
        if arm!='field':
            x['pairs']={k:{i:s['pairs'][k][i]for i in ('won','lost','both','positive','negative')}
                        for k in ('joint','clear')}
            x['fixed']=raw['info'][arm]['status']['fixed']
            x['old_joint_changed']=raw['info'][arm]['audit']['old_joint_changed']
    return dict(split='train',source_sha256=SOURCE,arms=out)
# State order F (miss), B (joint but blocked), A (joint and clear).
# Arcs are old state then new state. Absent transitions cannot receive mass.
O={'F':Q(-1),'B':Q(-1,2),'A':Q(0)}
ARCS='FF FB FA BF BB BA AA'.split()
RADIX=1<<90
def sign(x):return int(x>0)-int(x<0)
def sqrt_bound(x):
    n=isqrt((x.numerator<<180)//x.denominator)
    lo=Q(n,RADIX);hi=lo if lo*lo==x else lo+Q(1,RADIX)
    must(lo*lo<=x<=hi*hi,'radical')
    return lo,hi
def norm(c):
    total=sum(c.values())
    must(total>0 and min(c.values())>=0 and set(c)<=set(ARCS),'support')
    return {k:Q(v,total)for k,v in c.items()if v}
def moments(p):
    m=[]
    for side in (0,1):
        a=sum(O[k[side]]*u for k,u in p.items())
        b=sum(O[k[side]]**2*u for k,u in p.items())-a*a
        must(-1<=a<=0 and 0<=b<=Q(1,4),'domain')
        m.append((a,1+b))
    return m[1][0]-m[0][0],m[1][1],m[0][1]
def certified_sign(m,a,b):
    # Sign of m + (sqrt(b)-sqrt(a))/2, with no floating comparison.
    if m<0:return -certified_sign(-m,b,a)
    rhs=a-b-4*m*m
    return 1 if rhs<0 else sign(16*m*m*b-rhs*rhs)
def interval(p):
    m,a,b=moments(p)
    la,ua=sqrt_bound(a);lb,ub=sqrt_bound(b)
    return m+(lb-ua)/2,m+(ub-la)/2
def feasible(old,arm):
    n,j,c=(old[i] for i in ('n','joint','clear'))
    w,l=(arm['pairs']['joint'][i]for i in ('won','lost'))
    g=arm['pairs']['clear']['won']
    must(arm['n']==n and n>=j>=c>=0 and arm['pairs']['clear']['lost']==0,'nested outcomes')
    must(arm['pairs']['joint']['both']==j-l and arm['pairs']['clear']['both']==c,'both')
    must(arm['joint']==j-l+w and arm['clear']==c+g,'margins')
    for t in range(max(0,g-j+c+l),min(w,g)+1):
        cell=dict(FF=n-j-w,FB=w-t,FA=t,BF=l,BB=j-c-l-g+t,BA=g-t,AA=c)
        must(min(cell.values())>=0 and sum(cell.values())==n,'transition table')
        yield cell
def pos(p):
    return sum((p.get(k,Q(0))for k in ('FA','FB','BA')),Q(0))
def witness(p,r):
    must(0<=r<=pos(p)<=Q(1,50)and abs(moments(p)[0])<=Q(1,50),'local order domain')
    dest='BF'if p.get('BF')else 'FF'
    must(p.get(dest,0)>0,'recipient')
    q=p.copy();left=r
    for k in ('FA','FB','BA'):
        if k in q:
            h=min(left,q[k])
            q[k]-=h;q[dest]+=h;left-=h
    must(left==0 and sum(q.values())==1 and min(q.values())>=0 and
         sum(abs(q[k]-p[k])for k in p)==2*r,'TV')
    return q
def boundary(p):
    # Positive iff TV radius is strictly below the first break.
    hi=pos(p)
    must(certified_sign(*moments(p))>0 and certified_sign(*moments(witness(p,hi)))<=0,'break')
    if not p.get('BF'):return hi,hi
    lo=Q(0)
    for _ in range(52):
        x=(lo+hi)/2
        if certified_sign(*moments(witness(p,x)))>0:lo=x
        else:hi=x
    return lo,hi
def check_independent():
    # All probability vectors reachable by <= 4 integer transfers on each toy table.
    tests=0
    for base in [(239,1,1,1,3,2,3),(240,1,1,0,3,2,3),(239,0,2,1,3,2,3)]:
        d=dict(zip(ARCS,base));p=norm(d);keys=sorted(p)
        start=tuple(d[k]for k in keys)
        all_states={start}
        for t in range(5):
            if t:
                more=set()
                for a in all_states:
                    for i,j in product(range(len(a)),repeat=2):
                        if i!=j and a[i]>0:
                            b=list(a);b[i]-=1;b[j]+=1;more.add(tuple(b))
                all_states.update(more)
            z=witness(p,Q(t,sum(base)))
            pred=interval(z)
            seen=False
            for a in all_states:
                w={k:Q(x,sum(base))for k,x in zip(keys,a)}
                v=interval(w)
                # Overlapping last bits are ties at this resolution.
                must(v[1]>=pred[0],'grid conflict')
                if w==z:seen=True
                tests+=1
            must(seen,'missing vertex')
    return tests
def roster(rows):
    # This is a support-sensitivity audit of a fixed training roster only.
    old=rows['field'];out={}
    for a,x in rows.items():
        if a=='field':continue
        tables=list(feasible(old,x));ps=list(map(norm,tables));p=ps[-1]
        must(len(ps)>0 and all(moments(q)==moments(p)for q in ps),'unshifted equality')
        n=x['n'];w,l=[x['pairs']['joint'][k]for k in ('won','lost')]
        # Pure binary joint score is strictly increasing in success probability.
        jr=Q(w-l,2*n)if l else Q(w,n)
        cut=[boundary(q)for q in ps]
        nom=interval(p)
        zs={}
        for r in (Q(1,2000),Q(1,1000),Q(1,200),Q(1,100)):
            # Stop after removing every win. Past that point there is already a nonpositive witness.
            b=[interval(witness(q,min(r,pos(q))))for q in ps]
            zs[str(r)]=dict(minimum_or_failure_witness=(min(x for x,y in b),min(y for x,y in b)),
                 exact_minimum=not l or max(pos(q)for q in ps)>=r and all(r<=pos(q)for q in ps))
        # Unknown operating costs. Only for hypothetical predeclared units in [0,1/32].
        must(nom[0]>0 and nom[1]<Q(1,32),'fee test')
        chain=x['chain']['all_steps']-old['chain']['all_steps']
        out[a]=dict(joint_wins=w,joint_losses=l,joint_TV_break=jr,chain_all_steps_change=chain,
              eligible_tables=len(ps),direct_clear_table=tables[-1],
              combined_fee_break=nom,combined_zero_fee_gain=tuple(z/2 for z in nom),
              combined_uniform_robust_TV_break=[min(z[j]for z in cut)for j in range(2)],
              combined_most_favorable_TV_break=[max(z[j]for z in cut)for j in range(2)],
              direct_clear_TV_break=cut[-1],stress=zs,fee_unmeasured_decision='reject')
    return out
def run():
    dat=extract(sys.argv[1]if len(sys.argv)>1 else HOME.parent/'blocks'/'landing'/'landing_train.json')
    return dict(target='post_hoc_train_only_equal_rows',input=dat,grid_vectors=check_independent(),
                results=roster(dat['arms']))
if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,default=str,indent=1))
