"""Exact Bernstein enclosure for all points in an emissions by hazard rectangle."""
from pathlib import Path
from fractions import Fraction as F
from functools import lru_cache
from math import comb,lcm,floor,ceil
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_plan import N,BOX,need,sha,DATA
import r11_mass as mass
S=10**12
DIGEST='c71f762d841b4288039c380cbc589029e89a2747232cebc7025afb0638080e8d'
def original():
    obj=mass.main()
    raw=(json.dumps(obj,separators=(',',':'),sort_keys=True)+'\n').encode()
    need(sha(raw)==DIGEST,'R10 mass')
    return obj
@lru_cache(None)
def basis(n,lo,hi):
    d=lcm(lo.denominator,hi.denominator)
    a=int(lo*d);b=int(hi*d)
    row=[]
    for t in range(n+1):
        g=[comb(t,i)*a**(t-i)*b**i for i in range(t+1)]
        h=[comb(n-t,i)*(d-a)**(n-t-i)*(d-b)**i for i in range(n-t+1)]
        v=[0]*(n+1)
        for i,x in enumerate(g):
            for j,y in enumerate(h):v[i+j]+=x*y
        row.append(v)
    return list(zip(*row)),[comb(n,t)*d**n for t in range(n+1)]
def left(B,A):
    vals=list(zip(*A))
    return [[sum(x*y for x,y in zip(b,v))for v in vals]for b in B]
def poly(q):
    A,B,C,D=[q[k]for k in ('repair','damage','extra_repair','extra_damage')]
    return [[[sum(v*x[i][j]for v,x in rule)for j in range(N)]for i in range(N+1)]for rule in
             (((1,A),(-1,B),(-1,D)),((1,A),(-1,B),(1,C)),((1,B),(1,D)),((1,A),(1,B),(1,C),(1,D)))]
def controls(T,box):
    (p0,p1),(h0,h1)=box
    E,u=basis(N,1-p0,1-p1)
    K,v=basis(N-1,h0,h1)
    values=list(zip(*left(K,list(zip(*left(E,T))))))
    return [[F(a,u[i]*v[j])for j,a in enumerate(r)]for i,r in enumerate(values)]
def at(T,p,h):
    e=[(1-p)**i*p**(N-i)for i in range(N+1)]
    k=[h**j*(1-h)**(N-1-j)for j in range(N)]
    return sum(e[i]*sum(t*y for t,y in zip(row,k))for i,row in enumerate(T))
def encode(x):return [x.numerator,x.denominator]
def certificate(T,box):
    g,y,d,count=T
    A,H,D,E=[controls(v,box)for v in T]
    (p0,p1),(h0,h1)=box
    corners=[]
    for i,p in ((0,p0),(N,p1)):
        for j,h in ((0,h0),(N-1,h1)):
            val=[v[i][j]for v in (A,H,D,E)]
            need(val==[at(v,p,h)for v in T],'corner')
            corners.append(dict(p=encode(p),h=encode(h),net=[floor(S*val[0]),ceil(S*val[1])],
                  damage=ceil(S*val[2]),changes=ceil(S*val[3])))
    low=min(map(min,A));high=max(map(max,H))
    harm=max(map(max,D))
    parent=min(h0,1-h1,p0,1-p1)
    need(parent>0,'interior')
    return dict(box=[[encode(x)for x in pair]for pair in box],net=[floor(S*low),ceil(S*high)],
        change_upper=ceil(S*max(map(max,E))),damage=ceil(S*harm),conditional=ceil(S*harm/parent),
        parent=floor(S*parent),corners=corners)
def main():
    z=original()
    T=poly(z)
    box=certificate(T,BOX)
    need(box['corners'][2]['net'][1]<0 and box['corners'][0]['net'][0]>0,'opposite signs')
    return dict(source=DATA,counts=DIGEST,scale=S,tree=z['counts'],prior=box)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
