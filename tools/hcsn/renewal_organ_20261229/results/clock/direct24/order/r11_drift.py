"""Moment transport for every center and every adaptive kernel in a continuous box."""
from pathlib import Path
import sys
from functools import lru_cache
from math import ceil,floor
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r8_moment as m
from r11_box import N,S,BOX,need,certificate,controls,poly
D=m.D
T=m.T
def exact_grid(x):
    need(x*D==int(x*D),'ppm resolution')
    return int(x*D)
@lru_cache(None)
def moment(box,rate,k,reverse):
    need(type(rate)is int and 0<=rate<10000,'rate')
    M=1
    for times,values in zip((N,N-1),box):
        w=max(m.worst(exact_grid(x),rate,k,reverse)for x in values)
        M*=w**times
    return m.up(M,T**(2*N-2))
def adjust(p,box,rate,k,upper):
    need(0<=p<=S,'probability')
    M=moment(box,rate,k,not upper)
    if upper:
        a=M*S*p**(k-1)
        z=0 if not a else min(S,1+m.root((a-1)//T,k))
        need(z==S or z**k*T>=a,'upper')
    else:
        a=T*p**k
        z=m.root(a//(S*M),k-1)
        need(z**(k-1)*S*M<=a,'lower')
    return z
def best(p,box,rate,upper):
    ks=(192,320,480,640,800,1024)
    candidates=[(adjust(p,box,rate,k,upper),k)for k in ks]
    return (min if upper else max)(candidates)
def robust(q,box=BOX,rate=192):
    r=q['repair_upper']
    u=q['damage']
    need(4*max(r,u)<=S,'monotone difference')
    a,kr=best(r,box,rate,False)
    b,kd=best(u,box,rate,True)
    parent,kp=best(q['parent'],box,rate,False)
    net=q['net'][0]-(r-a)-(b-u)
    return dict(rate=rate,net_lower=net,parent_lower=parent,damage_upper=b,
            conditional_upper=m.up(b*S,parent),orders=[kr,kd,kp],
            repair_penalty=r-a,damage_penalty=b-u,passed=net>0 and 1000*b<parent)
def enclose(z,box=BOX,rate=192):
    T0=poly(z)
    q=certificate(T0,box)
    up=[[x+y for x,y in zip(u,v)]for u,v in zip(z['repair'],z['extra_repair'])]
    q['repair_upper']=ceil(S*max(map(max,controls(up,box))))
    q['drift']=robust(q,box,rate)
    return q
