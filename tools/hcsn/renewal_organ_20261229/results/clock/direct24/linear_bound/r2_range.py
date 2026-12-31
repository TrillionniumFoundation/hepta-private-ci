"""Exact rational interpolation and verification. No empirical benchmark."""
from fractions import Fraction as F
from math import comb,isqrt
from functools import lru_cache
import json,sys,time,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r2_integer as c
NODES=tuple(F(j,2)for j in range(-2,3))
RADII=(40,30,30,20,30,25)

def basis(omit=None):
    poly=[F(1)]
    for t in NODES:
        if t==omit:continue
        a=F(1) if omit is None else F(1)/(omit-t)
        z=[F(0)]*(len(poly)+1)
        for j,p in enumerate(poly):
            z[j]-=t*p*a
            z[j+1]+=p*a
        poly=z
    return poly

def bern(poly,a,b,d=5):
    tmp=[sum((poly[j]*comb(j,h)*a**(j-h)*(b-a)**h for j in range(h,len(poly))),F(0))for h in range(d+1)]
    return [sum(F(comb(i,h),comb(d,h))*tmp[h]for h in range(i+1))for i in range(d+1)]

@lru_cache(4)
def basis_table(M):
    assert M%4==0
    table=[]
    for j in range(M):
        a=F(2*j-M,M);b=F(2*j+2-M,M)
        c=[bern(basis(t),a,b)for t in NODES]
        w=bern(basis(),a,b)
        assert all(v>=0 for v in w)or all(v<=0 for v in w)
        table.extend((tuple(v[i]for v in c),abs(w[i]))for i in range(6))
    return table

def enclose(n,p,r,y,metric,skip=0):
    # f^{(5)}/5! bounded by sqrt(comb(n,5)/[p(1-p)]^5).
    m=min(v*(1-v)for v in (p-r,p+r))
    V=F(comb(n,5))*r**10/m**5
    C=F(isqrt(V.numerator*c.Q**2//V.denominator)+1,c.Q)
    low=F(1);high=F(-1)
    for L,rem in basis_table(32)[skip*6:]:
        lo,hi=-rem*C,rem*C
        for (u,v),a in zip([t[metric]for t in y],L):
            lo+=a*(u if a>=0 else v)
            hi+=a*(v if a>=0 else u)
        low=min(lo,low);high=max(hi,high)
    return low,high

def outward(interval):
    a,b=interval
    assert a<=b
    # Signed integers, unit 1e-8. Spans rounded outwards.
    return [int((10**8*a)//1),-int((-10**8*b)//1)]

def extras(f):
    items={}
    for j in (0,3):
        law=c.LAWS[j]
        p=F(law[2],100);r=F(RADII[j],1000)
        row=[]
        for i in range(1,4):
            k,B=((16,768)if j==0 else (17,1024))if i==1 else ((15,512)if j==0 else (16,768))
            row.append(c.integers(f,law,p-r+i*r/8,k,B))
        items[law[0]]=row
    return items

def lower_chord(n,a,b,u,v):
    """Linear interpolation minus M (p-a)(b-p)/2; u,v are certified lower endpoints."""
    m=min(a*(1-a),b*(1-b))
    M=(isqrt(2*n*(n-1))+1)/m
    D=M*(b-a)**2/2
    t=min(F(1),max(F(0),(u-v+D)/(2*D)))
    return min(u,v,(1-t)*u+t*v-D*t*(1-t))

def refined(n,p,r,y,extra):
    row=[y[0]['net'][0]]+[c.bounds(v)['net'][0]for v in extra]+[y[1]['net'][0]]
    assert len(extra)==3 and all(F(node['p'])==p-r+i*r/8 for i,node in enumerate(extra,1))
    lo=min(lower_chord(n,p-r+i*r/8,p-r+(i+1)*r/8,row[i],row[i+1])for i in range(4))
    return min(lo,enclose(n,p,r,y,'net',skip=8)[0])

def summary(items,extra):
    out={}
    for j,(law,res)in enumerate(zip(c.LAWS,items,strict=True)):
        name,n,q,h,sw=law
        p=F(q,100);r=F(res['radius'])
        assert res['law']==name and r==F(RADII[j],1000)
        nodes=res['nodes']
        y=[]
        for i in range(-2,3):
            at=nodes[str(i)]
            assert F(at['p'])==p+r*i/2
            y.append(c.bounds(at))
        env={k:enclose(n,p,r,y,k)for k in ('net','damage')}
        if name in extra:env['net']=(max(env['net'][0],refined(n,p,r,y,extra[name])),env['net'][1])
        env['damage']=(max(0,env['damage'][0]),min(1,env['damage'][1]))
        delta=env['net'];loss=env['damage']
        out[name]={'nominal_q8':{k:outward(v)for k,v in y[2].items()},
            'radius':str(r),'uniform_q8':{k:outward(v)for k,v in env.items()},
            'uniform_profit':delta[0]>(F(1,20)if q!=80 else -F(1,50)),
            'uniform_damage_direction':loss[0]>F(1,50) if h else loss[1]<F(1,50),
            'uniform_delta_sign':delta[0]>0 if q!=80 else delta[1]<0}
        if j==3:
            assert F(nodes['9']['p'])==F(57,100)
            out[name]['shift_57_net_q8']=outward(c.bounds(nodes['9'])['net'])
    return out

def settings(j,l):
    if l==0:return 16,512
    if l==-2 and j==0:return 16,768
    if l==-2 and j==3:return 18,1536
    if l in (-1,1,2,9) and j==3:return 16,768
    return 14,384

def collect(f):
    results=[]
    for j,law in enumerate(c.LAWS):
        r=F(RADII[j],1000)
        q=F(law[2],100)
        items={}
        for l in (0,-2,-1,1,2,9):
            if l==9 and j!=3:continue
            p=q+l*r/2 if l!=9 else F(57,100)
            items[str(l)]=c.integers(f,law,p,*settings(j,l))
        results.append(dict(law=law[0],radius=str(r),nodes=items))
    return results

def quick(f):
    out={}
    for j,law in enumerate(c.LAWS):
        x=c.integers(f,law,F(law[2],100),13,128)
        b=c.bounds(x)
        assert b['net'][0]>(F(1,20) if law[2]!=80 else -F(1,50))
        assert (b['damage'][0]>F(1,50)) if law[3] else (b['damage'][1]<F(1,50))
        assert b['damage'][0]>0
        out[law[0]]={k:outward(v)for k,v in b.items()}
    return out

def compute(option):
    assert option in ('quick','read','full')
    if option=='quick':return quick(c.compile_kernel())
    items=json.loads((HERE/'r2_nodes.json').read_text())
    extra=json.loads((HERE/'r2_refine.json').read_text())
    if option=='full':
        f=c.compile_kernel()
        assert items==collect(f) and extra==extras(f)
    return summary(items,extra)

if __name__=='__main__':
    results=compute(sys.argv[1])
    print(json.dumps(results,indent=1,sort_keys=True))
