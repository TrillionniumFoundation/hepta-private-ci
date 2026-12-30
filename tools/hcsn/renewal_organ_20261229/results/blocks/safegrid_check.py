"""Synthetic exhaustive boundary certificates for two Q8 old-joint gates."""
from pathlib import Path
import sys,json,math,itertools,random
from collections import Counter
from hashlib import sha256
from fractions import Fraction as Q
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import safegrid as sg
from safegrid_hia import native
def ring(plane):
    # For an old or new command that could hit a grid cell, only these offsets are possible.
    assert 118*15625-12>sg.R+1
    assert min(sg.Y-(-14)*sg.Q,65*sg.Q-sg.Y)-12>sg.R+1
    e=0 if plane else 12
    preset=[((max(0,15625*i-12))**2,(15625*i+12)**2)for i in range(118)]
    amb=[];counts=Counter();sep=[10**18,10**18]
    for p in range(-13,65):
        y=abs(46875*p-1200000)
        yl=(y-e)**2;yh=(y+e)**2
        for i,(li,ui) in enumerate(preset):
            for k,(lk,uk) in enumerate(preset):
                l=li+yl+lk-sg.R2;u=ui+yh+uk-sg.R2
                sep[0]=min(sep[0],abs(l));sep[1]=min(sep[1],abs(u))
                if l>0:counts['outside']+=1
                elif u<0:counts['inside']+=1
                else:
                    counts['ambiguous']+=1
                    for x,z in itertools.product({-i,i},{-k,k}):
                        d=(x*15625,p*46875-1200000,z*15625)
                        assert sg.sphere(d)
                        amb.append(d)
    assert min(sep)>sg.H
    meta=dict(unsigned=sum(counts.values()),counts=counts,signed_ambiguous=len(amb),min_abs_square_gap=sep,
              signature=sha256(json.dumps(sorted(amb)).encode()).hexdigest())
    return sorted(amb),meta
def witness(o,n,plane):
    # Vertices of the tolerance box clipped by a strict old-hit halfspace.
    eps=(12,0,12)if plane else(12,12,12)
    alpha=sg.M+3*sg.H
    beta=sg.M-2*sg.H
    for t in itertools.product(*[(-e,e)if e else (0,)for e in eps]):
        old=2*sum(x*y for x,y in zip(o,t));new=2*sum(x*y for x,y in zip(n,t))
        if old>=alpha and new<=beta:return tuple(map(Q,t))
        for j in range(3):
            if not eps[j]or not o[j]:continue
            num=alpha-old+2*o[j]*t[j]
            m=abs(o[j]);sgn=1 if o[j]>0 else -1
            if abs(num)>2*eps[j]*m:continue
            if (new-2*n[j]*t[j])*m+n[j]*num*sgn>beta*m:continue
            u=list(map(Q,t));u[j]=Q(num,2*o[j])
            return tuple(u)
    return None
def packet(o,n):
    x=(o[0]//15625)%3;z=(o[2]//15625)%3
    h=(x*sg.STEP,sg.Y,z*sg.STEP)
    def v(d):
        assert all((l+r)%sg.Q==0 for l,r in zip(d,h))
        return [2]+[(l+r)//sg.Q/256 for l,r in zip(d,h)]
    return v(o),v(n),h
def validate(run,old,new):
    result=sg.safegrid(old,new),sg.safeplane(old,new)
    assert result==run(old,new),(old,new,result,run(old,new))
    assert not result[0]or result[1]
    return result
def score(cmd,t,side=.1524):
    return math.dist(cmd[1:],t)/side<=1
def compare(plane,run):
    vectors,meta=ring(plane)
    allow=deny=0
    full_pass=0
    dual_example=None
    wrong_center=None
    for o,n in itertools.permutations(vectors,2):
        if any((x-y)%sg.Q for x,y in zip(o,n)):continue
        old,new,h=packet(o,n)
        full=validate(run,old,new)
        passone=sg.test_cell(o,n,plane)
        t=witness(o,n,plane)
        assert passone==(t is None)
        if passone:
            allow+=1
            full_pass+=int(full[plane])
            if full[plane]and dual_example is None:dual_example=dict(old=old,new=new,passes=full)
        else:
            deny+=1
            assert not full[plane]
            shift=tuple(v*Q(999999,1000000)for v in t)
            assert sum((j-k)**2 for j,k in zip(o,shift))<sg.R2-sg.H
            assert sum((j-k)**2 for j,k in zip(n,shift))>sg.R2+sg.H
            target=[float((l+r)/sg.D)for l,r in zip(h,shift)]
            assert score(old,target)and not score(new,target)
            if wrong_center is None and center_only(old,new):
                wrong_center=dict(old=old,new=new,target=target)
    return dict(ring=meta,dual=allow,witnesses=deny,whole_gate_passes=full_pass,
        strong_example=dual_example,naive_center_false=wrong_center)
def center_only(old,new):
    p=sg.encode(old)
    for i,j in sg.corners(p):
        center=(i/6,.1,j/6)
        if score(old,center)and not score(new,center):return False
    return True
def synthetic(run):
    seed=1273194
    rng=random.Random(seed)
    cnt=Counter()
    for j in range(12000):
        i,k=rng.randrange(-95,96),rng.randrange(-95,96)
        center=[i/6,.1,k/6]
        t=[v+rng.uniform(-.999999e-6,.999999e-6)for v in center]
        old=[7]+[round(256*c+rng.randrange(-40,41))/256 for c in center]
        new=[7]+[c+rng.randrange(-6,7)/256 for c in old[1:]]
        a,b=validate(run,old,new)
        cnt['total']+=1;cnt['allowed']+=a
        if score(old,t):
            cnt['old_hits']+=1
            if a:assert score(new,t);cnt['preserved']+=1
        t[1]=.1
        if b and score(old,t):assert score(new,t)
    for axis in range(3):
        old=[7,0.,26/256,0.]
        for r in range(-4096,4097):
            old[axis+1]=r/256
            new=[7,-8/256,26/256,0.]
            validate(run,old,new)
            cnt['axis_positions']+=1
    a=[0,21/256,26/256,0];b=[0,0,26/256,0]
    assert validate(run,a,b)==(False,False)
    t=(1/6,.1,0)
    assert score(a,t)and not score(b,t)
    assert validate(run,b,[0,-.125,26/256,0])==(True,True)
    assert score(b,t,.2)and not score([0,-.125,26/256,0],t,.2)
    assert validate(run,[0,0,16,0],[0,16,16,16])==(True,True)
    assert validate(run,a,a)==(True,True)
    for bad in [[1,*a[1:]],[0,.1,0,0],[0,math.nan,0,0],[0,17,0,0],['0',0,0,0]]:
        assert validate(run,a,bad)==(False,False)
    q=sg.encode([2,21/256,26/256,21/256])
    assert sum(sg.limits(sg.gap(q,j,k),False)[0]<=sg.R2+sg.H for j,k in sg.corners(q))==4
    return dict(seed=seed,counts=cnt)
def go(deps):
    with native(deps)as(info,run):
        return dict(source=sha256((HOME/'safegrid.py').read_bytes()).hexdigest(),native=info,
            grid=compare(False,run),plane=compare(True,run),checks=synthetic(run))
if __name__=='__main__':print(json.dumps(go(sys.argv[1]),sort_keys=True,indent=1))

