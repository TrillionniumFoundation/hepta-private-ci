"""Continuum and adversarial observation guarantees for a fixed cubic controller."""
from fractions import Fraction as F
from math import isqrt
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r3_integer as c
RADII=(10,20,20,10,20,20)
def root(x):
    return F(isqrt(x.numerator*c.Q*c.Q//x.denominator)+1,c.Q)
def outward(interval):
    a,b=interval
    assert a<=b
    return [int((10**8*a)//1),-int((-10**8*b)//1)]

def chord(lo,hi,M):
    # min_{0<=t<=1} (1-t)lo+t*hi-M*t*(1-t)
    if not M:return min(lo,hi)
    t=min(F(1),max(F(0),(lo-hi+M)/(2*M)))
    return (1-t)*lo+t*hi-M*t*(1-t)

def envelope(n,left,right):
    a,b=F(left['p']),F(right['p'])
    assert 0<a<b<1
    L,R=c.bounds(left),c.bounds(right)
    v=min(a*(1-a),b*(1-b))
    d=F(n,32)*(b-a)**2/v**2
    assert 0<=d<1
    def prob(f):return max(f(X)for X in (L,R))/(1-d)
    H=min(1,prob(lambda X:X['damage'][1]+X['repair'][1]))
    loss=min(1,prob(lambda X:X['damage'][1]))
    M=root(2*n*(n-1)*H)*(b-a)**2/(2*v)
    lo=chord(L['net'][0],R['net'][0],M)
    hi=-chord(-L['net'][1],-R['net'][1],M)
    return max(lo,-loss),hi,loss

def adaptive_ok(law,b,e):
    # Predictable reliability, fixed hidden law and initial sign distribution.
    p=F(law[2],100)
    z=(1+e**2/(p*(1-p)))**law[1]-1
    L=b['damage'][1];H=L+b['repair'][1]
    return (b['net'][0]-root(z*H)>(F(1,20)if law[2]!=80 else -F(1,50))
            and L+root(z*L)<F(1,50))
def adaptive_radius(law,b):
    lo=0;hi=100000
    while lo+1<hi:
        z=(lo+hi)//2
        if adaptive_ok(law,b,F(z,10**6)):lo=z
        else:hi=z
    return lo

def summary(items,extra):
    result={}
    for j,(law,entry)in enumerate(zip(c.LAWS,items,strict=True)):
        name,n,q,_,_=law;p=F(q,100)
        r=F(RADII[j],1000)
        assert entry['law']==name and F(entry['radius'])==r
        nodes=[entry['nodes'][str(i)]for i in range(-2,3)]
        assert all(F(x['p'])==p+r*i/2 for x,i in zip(nodes,range(-2,3)))
        nominal=c.bounds(nodes[2])
        if j==3:
            assert [F(x['p'])for x in extra]==[F(58,100),F(237,400)]
            nodes=[extra[1]]+nodes[1:]
        terms=[envelope(n,x,y)for x,y in zip(nodes,nodes[1:])]
        lo=min(v[0]for v in terms);hi=max(v[1]for v in terms)
        loss=max(v[2]for v in terms)
        goal=F(1,20)if q!=80 else -F(1,50)
        assert nominal['net'][0]>goal and F(0)<nominal['damage'][0]<=nominal['damage'][1]<F(1,50)
        result[name]={'nominal_1e8':{k:outward(v)for k,v in nominal.items()},
            'reliability_bounds':[nodes[0]['p'],nodes[-1]['p']],
            'continuum_net_1e8':outward((lo,hi)),
            'continuum_damage_upper_1e8':outward((0,loss))[1],
            'both_gates':lo>goal and loss<F(1,50),
            'adaptive_sufficient_1e6':adaptive_radius(law,nominal)}
        if j==3:
            result[name]['failed_58_net_1e8']=outward(c.bounds(extra[0])['net'])
            result[name]['undecided_59_net_1e8']=outward(c.bounds(entry['nodes']['-2'])['net'])
            assert c.bounds(extra[0])['net'][1]<F(1,20)
    return result

def collect(f):
    items=[]
    for j,law in enumerate(c.LAWS):
        target={}
        radius=F(RADII[j],1000)
        for l in (0,-2,-1,1,2):
            p=F(law[2],100)+l*radius/2
            k,B=((16,768)if j in (0,3)else((16,512)if not l else(14,384)))
            target[str(l)]=c.integers(f,law,p,k,B)
        items.append(dict(law=law[0],nodes=target,radius=str(radius)))
    extra=[c.integers(f,c.LAWS[3],p,k,B)for p,k,B in [(F(58,100),16,768),(F(237,400),18,1536)]]
    return items,extra

def quick(f):
    out={}
    for j,law in enumerate(c.LAWS):
        k,B=(16,512)if j in (0,3)else(14,256)
        x=c.integers(f,law,F(law[2],100),k,B)
        b=c.bounds(x)
        assert b['net'][0]>(F(1,20)if law[2]!=80 else -F(1,50))
        assert F(0)<b['damage'][0]<=b['damage'][1]<F(1,50)
        out[law[0]]={k:outward(v)for k,v in b.items()}
    return out

def run(option):
    assert option in ('quick','read','full')
    if option=='quick':return quick(c.compile_kernel())
    items=json.loads((HERE/'r3_nodes.json').read_text())
    extra=json.loads((HERE/'r3_extra.json').read_text())
    if option=='full':assert (items,extra)==collect(c.compile_kernel())
    return summary(items,extra)

if __name__=='__main__':print(json.dumps(run(sys.argv[1]),indent=1,sort_keys=True))
