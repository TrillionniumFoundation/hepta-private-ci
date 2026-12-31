"""Independent box certificate. Check every published rounded envelope step and
every primal/dual witness by exact integers against the native frozen front end.
"""
from decimal import Decimal,localcontext
from fractions import Fraction as F
import numpy as np
from lease_setup import need
from lease_clock_core import A,binary
from lease_theta import exact,S,exp_floor

def scaled(a):
    return np.array([binary(x) for x in a.flat],dtype=object).reshape(a.shape)
def exponent(r,t):
    with localcontext() as c:
        c.prec=110
        return float((-Decimal.from_float(float(r))*Decimal.from_float(float(t))).exp())
def make(m,samples,a,b):
    d=np.array([max(0.,exponent(z,b)-1e-14)for z in m.rates])
    e=np.array([min(1.,exponent(z,a)+1e-14)for z in m.rates])
    D=scaled(d);E=scaled(e)
    def ds(t):
        x=F(str(t))*S
        need(x.denominator==1,'clock endpoints')
        return x.numerator
    for r,l,h in zip(m.rates,D,E):
        w=exact(r)
        lo,_=exp_floor(-w*max(ds(b),exact(b)))
        _,hi=exp_floor(-w*min(ds(a),exact(a)))
        need(l*S<=A*max(0,lo) and h*S>=A*min(S,hi),'exp enclosure')
    alpha=scaled(m.memory_weights)
    half=np.full((4,15),.5)
    values={():[(half,scaled(half))]*2}
    boxes=[]
    pads=[A*A,A*A]
    for h,trace,target in samples:
        # Only two new steps on top of the already-checked prefix.
        state=values[trace[:-2]]
        for u in trace[-2:]:
            X=np.array(u,dtype=object)[:,None]
            x=np.array([float(v/A) for v in u])[:,None]
            need((X==scaled(x)).all(),'dyadic')
            nxt=[]
            for sign,(y,Y) in zip((-1,1),state):
                choose=np.minimum if sign<0 else np.maximum
                z=x+choose((y-x)*d,(y-x)*e)+sign*1e-11
                Z=scaled(z)
                real=X*A+choose((Y-X)*D,(Y-X)*E)
                pads[0]=min(pads[0],int(np.min(sign*(Z*A-real))))
                need(np.all(Z>A//100) and np.all(Z<A*99//100),'interior')
                nxt.append((z,Z))
            state=nxt
        need(trace not in values,'ambiguous drive')
        values[trace]=state
        pair=[]
        for sign,(y,Y) in zip((-1,1),state):
            Z=scaled(2*(y@m.memory_weights-.5)+sign*1e-11)
            real=2*(Y@alpha)-A*A
            pads[1]=min(pads[1],int(np.min(sign*(Z*A-real))))
            pair.append(h+tuple(Z)+(0,A,A))
        boxes.append((pair[0],pair[1],target))
    need(pads[0]*10**14>201*A*A and pads[1]*10**14>1*A*A,'box reserve')
    return boxes,pads

def lower(rows,w,j):
    W=list(map(binary,w))
    nz=[(k,v)for k,v in enumerate(W)if v]
    n=sum(map(abs,W[:-1]))
    val=min(sum(t[j]*v*(l[k] if t[j]*v>=0 else h[k]) for k,v in nz)for l,h,t in rows)
    dot=sum(abs(v)*max(max(abs(l[k]),abs(h[k])) for l,h,t in rows)for k,v in nz)
    guard=F(dot,A*A)*F(142,2**53-142)+F(1000,2**1022)
    return (F(val,A*A)-guard)*F(A,n)
def upper(rows,mix,j):
    # Equivalent centered interval dual. Units: signed output per unit L1.
    offsets=[];parts=[]
    for i,v in mix.items():
        l,h,t=rows[int(i)]
        weight=F(v)
        need(weight>0,'dual sign')
        offsets.append((weight,t[j]))
        parts.append((weight,t[j],l,h))
    need(sum(a for a,_ in offsets)==1 and sum(a*t for a,t in offsets)==0,'affine cancellation')
    def cap(k):
        center=sum(a*t*(l[k]+h[k]) for a,t,l,h in parts)
        radius=sum(a*(h[k]-l[k]) for a,t,l,h in parts)
        return (abs(center)-radius)/(2*A)
    return max(F(0),max(map(cap,range(68))))
def replay_boxes(m,samples,reference,archive):
    out=[]
    for item in archive:
        a,b=item['range']
        rows,pads=make(m,samples,a,b)
        new=[]
        for j,obj in enumerate(item['solved']):
            own=lower(rows,obj['weights'],j)
            lim=upper(rows,obj['dual'],j)
            old=lower(rows,reference['projections']['joint'][j]['weights'],j)
            need(float(old)==item['old'][j] and own==F(obj['lower']) and lim==F(obj['upper']) and
                 0<own<=lim,'box fractions')
            new.append(dict(lower=float(own),upper=float(lim),nominal=float(old)))
        out.append(dict(range=[a,b],minimum_padding=[float(v/(A*A)) for v in pads],both_heads=new))
    return dict(intervals=len(out),exact_lower_upper_pairs=2*len(out),nominal_float_matches=2*len(out),
                per_side_mode_updates=2*len(samples)*60*len(out),results=out)
