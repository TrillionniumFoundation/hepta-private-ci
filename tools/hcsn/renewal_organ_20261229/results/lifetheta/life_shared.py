"""Exact costs for overlapping binary cue channels. No training or other data."""
from pathlib import Path
import json,sys,itertools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from life_capture import digest,setup,dot,E,L
from life_sharp import projection,optimum,domain_ok
from life_edit import Edited,synthetic

def permits(s,x,y,z,r,t):
    """s[i] is the sum of capacities for codes including mask i (1=D,2=R,4=M)."""
    _,u,v,dr,w,dm,rm,h=s
    if u<x or v<max(y,r)or w<max(z,t)or v+w-2*rm<r+t:return False
    p=max(0,y-v+2*dr)
    q=max(0,z-w+2*dm)
    return p+q-min(p,q,2*h)<=u-x

def capacity(signatures,weights):
    return tuple(sum(s for k,s in zip(signatures,weights)if k&i==i)for i in range(8))

def verify_small():
    # Compare to the Cartesian product of all integer E,L choices per coefficient.
    tests=0
    for width in (1,2,3):
        for sig in itertools.combinations(range(1,8),width):
            for sizes in itertools.product((1,2),repeat=width):
                s=capacity(sig,sizes)
                axes=tuple(tuple(int(bool(k&(1<<j)))for k in sig)for j in range(3))
                choices=[tuple(sum(i*v for i,v in zip(a,g))for a in axes)for g in
                         itertools.product(*(range(-m,m+1)for m in sizes))]
                for req in ((1,1,0,1,1),(2,1,-1,1,2),(3,1,1,2,1),(1,2,1,1,3)):
                    x,y,z,r,t=req
                    actual=any(d<=-x and b>=y and c>=z for d,b,c in choices) and \
                           any(b>=r and c<=-t for d,b,c in choices)
                    assert actual==permits(s,*req)
                    tests+=1
    return tests

def witness(src,online,width):
    # signatures encode membership in D=1, R=2, M=4, not the address sent to a head.
    law={
     (False,3):((3,5,6),(-11,-17,17),(9,-17,-3)),
     (False,4):((1,2,4,5),(-18,6,10,-10),(0,6,-10,-10)),
     (True,3):((3,5,6),(-2,-8,6),(4,-8,2)),
     (True,4):((2,3,5,6),(2,-3,-7,5),(2,3,-7,1))}
    if width==2:
        code=optimum(src)['chosen']
        sig=(5,6)
        u,v=code['E'],code['L']
    else:sig,u,v=law[online,width]
    costs=tuple(map(lambda a,b:max(abs(a),abs(b)),u,v))
    bits={k:sum(1<<j for j,m in enumerate(sig)if m&(1<<i))for i,k in enumerate('DRM')}
    out=dict(E=u,L=v,code=bits,classes=sig,shared=sum(costs),absolute=sum(map(abs,u+v)))
    for h in 'EL':
        for cue,rec in src[h].items():
            assert rec['sign']*dot(out[h],bits[cue])>=rec['required']
        assert all(dot(out[h],b)%2==0 for b in bits.values())
    return out

def exclude(width,limit,req):
    """All distinct signatures and positive integer capacities with sum <= limit."""
    visited=0
    feasible=0
    best=limit
    for sig in itertools.combinations(range(1,8),width):
        f=tuple(tuple(int((k&i)==i) for i in range(8))for k in sig)
        def check(m):
            nonlocal visited,best,feasible
            visited+=1
            # Bounds alone are exact by construction. No search over real data.
            if width==2:
                a,b=m
                s=tuple(a*i+b*j for i,j in zip(*f))
            else:
                a,b,c=m
                s=tuple(a*i+b*j+c*k for i,j,k in zip(*f))
            if permits(s,*req):
                feasible+=1
                best=min(sum(m),best)
        for a in range(1,limit):
            if width==2:
                for b in range(1,limit-a+1):check((a,b))
            else:
                for b in range(1,limit-a):
                    for c in range(1,limit-a-b+1):check((a,b,c))
    assert feasible and best==limit
    return dict(support=width,checked=visited,cap_optima=feasible,minimum=best)

def run(root):
    widths={}
    tests=verify_small()
    ctx=setup(root)
    # 2*(-e_D)+(e_R+e_M)+(l_R-l_M) <= 2*total shared cost.
    by_signature=[abs(-2*d+r+m)+abs(r-m)for d,r,m in itertools.product((0,1),repeat=3)]
    assert max(by_signature)==2
    for online in (True,False):
        spec=projection(online)
        req=tuple(spec[h][cue]['required']for h,cue in ('ED','ER','EM','LR','LM'))
        x,y,z,r,t=req
        global_bound=(2*x+y+z+r+t+1)//2
        solutions=[witness(spec,online,k)for k in (2,3,4)]
        assert global_bound==solutions[2]['shared']
        counts=[exclude(k,a['shared'],req)for k,a in enumerate(solutions[:2],2)]
        variants=[Edited(ctx,a)for a in solutions]
        records=0
        for j,h in enumerate('EL'):
            for tag,s in spec[h].items():
                for e in range(2048,4096):
                    if not domain_ok(h,tag,e,online):continue
                    for v in variants:
                        z1=int(ctx[-1][j][e])+int(v.side[j][2048+v.codes[tag]])
                        assert z1*s['sign']>=1 and z1%2
                    records+=1
        rec=dict(bounds=req,unrestricted_lower=global_bound,solutions=solutions,
                 counts=counts,records=records,gates=[v.notes for v in variants])
        if not online:
            example=synthetic(ctx,variants[1:])
            assert example==json.loads((HERE/'life_edit.json').read_bytes())['tests']
            rec['synthetic']=example['counts']
        widths['causal'if online else'both']=rec
    return dict(small=tests,by_mode=widths,
        files={n:digest((HERE/n).read_bytes())for n in
          ('life_shared.py','life_sharp.py','life_edit.py','life_edit.json')})
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
