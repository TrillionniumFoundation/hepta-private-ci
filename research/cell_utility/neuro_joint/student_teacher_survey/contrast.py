"""Find the least possible range of a one-step score with two pairs of equal means."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_reserve import mass

HERE=Path(__file__).parent
m,check,t=mass.m,mass.check,mass.t
K,U=1070,65535
FILES=("PLAN.md","__init__.py","contrast.py","test_contrast.py","../student_teacher_ambiguous/verify.py",
       "../student_teacher_duo/selection.json","../student_teacher_slope/selection.json",
       "../student_teacher_slope/verified.json","../student_teacher_pilot/price.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def verify_inputs(raw,packet):
    _,weights,_,_=m.audit.read(raw,packet)
    check(m.KINDS==("hidden","one","independent","sizes"))
    check(all(sum(row)==m.T and len(row)==2*K+1 and min(row)>=0 for row in weights))
    return weights


def normal(weights):
    # c + u*a + v*b is the dual reduced cost. Its sum over the support is zero.
    return [(h-i,h-o,i-s) for h,o,i,s in zip(*weights,strict=True)]


def contacts(items,i):
    # Along the ith line the dual objective is one half the sum of absolute
    # values of affine terms. Minimize exactly by a weighted median.
    c,a,b=items[i]
    cross=[]
    for j,(z,d,e) in enumerate(items):
        det=a*e-b*d
        if det:
            # If a=0 use u as the free variable, otherwise v.
            root=Q((c*d-z*a) if a else (z*b-c*e),det)
            cross.append((root,j,abs(det)))
    if not cross:
        return
    cross.sort()
    total=sum(w for _,_,w in cross)
    cumulative=0
    left=right=None
    for x,j,w in cross:
        cumulative+=w
        if left is None and 2*cumulative>=total:
            left=x
        if 2*cumulative>total:
            right=x
            break
    for root,j,_ in cross:
        if root==left or root==right:
            yield j


def recover(items,i,j):
    c,a,b=items[i]
    z,d,e=items[j]
    den=a*e-b*d
    check(den!=0)
    u,v=z*b-c*e,c*d-z*a
    signs=[(f*den+x*u+y*v)*(1 if den>0 else -1) for f,x,y in items]
    check(signs[i]==signs[j]==0)
    on=[k for k,v0 in enumerate(signs) if v0>0]
    ax=-sum(items[k][1] for k in on)
    bx=-sum(items[k][2] for k in on)
    first,second=Q(ax*e-bx*d,den),Q(a*bx-b*ax,den)
    if not (0<=first<=1 and 0<=second<=1):
        return
    law=[int(x>0) for x in signs]
    law[i],law[j]=first,second
    check(all(sum(w*entry[k] for w,entry in zip(law,items,strict=True))==0 for k in (1,2)))
    amount=sum(w*entry[0] for w,entry in zip(law,items,strict=True))
    check(amount==Q(sum(signs[k] for k in on),abs(den)))
    return law,(Q(u,den),Q(v,den)),(i,j)


def solve(weights):
    entries=normal(weights)
    considered=set()
    for i in sorted(range(len(entries)),key=lambda z:-sum(abs(u) for u in entries[z][1:])):
        if not any(entries[i][1:]):
            break
        for j in contacts(entries,i):
            key=min(i,j),max(i,j)
            if key in considered:
                continue
            considered.add(key)
            choice=recover(entries,*key)
            if choice is not None:
                return (*choice,len(considered))
    raise ArithmeticError("could not certify a two-contact solution")


def means(law,weights):
    return [sum(w*n for w,n in zip(law,row,strict=True))/Q(sum(row)) for row in weights]


def integer(v):
    return int((2*U*v+1)//2)


def encode(law,a,b,pair):
    # Packed unit-valued atoms, two explicit corrections, fixed centers.
    check(len(law)==2*K+1 and 0<=pair[0]<pair[1]<=2*K and 0<=b<a<=1)
    atoms=[integer(x) for x in law]
    mask=sum(1<<j for j,y in enumerate(atoms) if y==U and j not in pair)
    values=[integer(a),integer(b),pair[0],atoms[pair[0]],pair[1],atoms[pair[1]]]
    return mask.to_bytes(268,"little")+b"".join(x.to_bytes(2,"little") for x in values)


def decode(raw):
    check(type(raw) is bytes and len(raw)==280)
    mask=int.from_bytes(raw[:268],"little")
    a,b,i,x,j,y=[int.from_bytes(raw[t:t+2],"little") for t in range(268,280,2)]
    check(0<=b<a<=U and i<j<=2*K and mask.bit_length()<=2*K+1 and not (mask>>i&1 or mask>>j&1))
    law=[U*int(mask>>k&1) for k in range(2*K+1)]
    law[i],law[j]=x,y
    return law,a,b


def case_values(weights,atoms,a,b):
    known=means(atoms,weights)
    check(a>b and min(atoms)==0 and max(atoms)>0)
    corners=[(a-x)*(y-b) for x in (0,max(atoms)) for y in (0,max(atoms))]
    lower,upper=min(corners),max(corners)
    delta=2*m.E*(upper-lower)
    paths={}
    for i,v in enumerate(known):
        for j,w in enumerate(known):
            if i!=j and i//2==j//2:
                continue
            point=(a-v)*(w-b)
            key=m.KINDS[i]+"_"+m.KINDS[j]
            paths[key]=dict(positive=i>=2 and j<2,point=str(point),
                            low=str(max(lower,point-delta)),high=str(min(upper,point+delta)))
    check(len(paths)==12)
    return dict(centers=[a,b],expectations=list(map(str,known)),unit=(a-b)**2,limits=[lower,upper],
                errors=str(delta),paths=paths)


def run(raw,packet):
    stamp=t.start()
    files=identity()
    check(m.audit.a.v.v.E==m.E)
    weights=verify_inputs(raw,packet)
    setup=t.elapsed(stamp)
    law,dual,pair,n=solve(weights)
    h,o,i,s=means(law,weights)
    check(h==o and i==s and h>i and min(law)==0 and max(law)==1)
    packed=encode(law,h,i,pair)
    fixed,a,b=decode(packed)
    check(fixed==[integer(x) for x in law] and (a,b)==(integer(h),integer(i)))
    exact=case_values(weights,fixed,a,b)
    control=case_values(weights,[int(j>K) for j in range(2*K+1)],1,0)
    verified=json.loads((HERE/"../student_teacher_slope/verified.json").read_bytes())
    check(verified["source"]==files["../student_teacher_slope/selection.json"] and identity()==files)
    return dict(files=files,mass=str(m.T),variation=str(m.E),dual=list(map(str,dual)),tested=n,
                fraction=[[j,str(law[j])] for j in pair],centers=[str(h),str(i)],range=str(1/(h-i)),
                packet=packed.hex(),digest=sha256(packed).hexdigest(),bytes=len(packed),positive=control,
                calibrated=exact),dict(prepare=setup,total=t.elapsed(stamp))


if __name__=="__main__":
    result,time=run(*(Path(p).read_bytes() for p in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(time,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
