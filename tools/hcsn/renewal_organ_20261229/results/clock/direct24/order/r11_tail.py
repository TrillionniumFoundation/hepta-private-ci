"""Separate the last hidden-state transition from the first 62, no parameter fitting."""
from pathlib import Path
from fractions import Fraction as F
from math import ceil,floor
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_case import KEYS,mass,raw,need,sha,calculate
from r11_box import BOX,S,at,poly,controls
from r11_drift import robust
SELECT=[59134,60026,62974,68085,68217,68485,69502,73205,73333,73337,73422,88565,206211,223237]
def collect(A,T,j):
    common={}
    out=[[0]*4 for _ in (0,1)]
    for i,u,g,b,w,e,unknown in T:
        key=(u,g,e)
        if key not in common:
            c,r,first=mass.a.key(e,j);x=y=0
            for (cnt,changes,last),(v,z)in A.items():
                if cnt+c==u and mass.a.d.group(u,changes+r+int(j!=0 and first!=last))==g:x+=v;y+=z
            common[key]=mass.suffix(x,y,e,j)
        x,y=mass.suffix(*common[key],w>>1,15)
        for k,(a,t)in enumerate(((x,y),(y,x))):
            final=mass.transit(a,t,w&1,True)
            out[k][2*unknown]+=final[b]
            out[k][2*unknown+1]+=final[1-b]
    return out
def layers(ids,before,depth=8):
    selected=mass.support(depth,ids,before)
    wanted={v[1]for group in selected for v in group}
    A={(0,0,0):(1,1)}
    out=[[0]*4 for i in (0,1)]
    for j in range(48):
        B={}
        keep={q for q in range(j+2)if any(q<=h<=q+47-j for h in wanted)}
        for (q,t,last),(x,y)in A.items():
            for obs in (0,1):
                if q+obs not in keep:continue
                u,v=mass.transit(x,y,obs,j==0)
                key=(q+obs,min(27,t+int(bool(j)and last!=obs)),obs)
                s,r=B.get(key,(0,0));B[key]=s+u,r+v
        A=B
        k=47-j
        if k<=depth and selected[k]:
            for s,row in enumerate(collect(A,selected[k],k)):
                for t,z in enumerate(row):out[s][t]+=z
    low,high=out
    nominal={k:mass.unpack(a+(b<<mass.K))for k,a,b in zip(KEYS,low,high)}
    expected=calculate(ids,before,depth)[1]
    need(expected==nominal,'last step identity')
    elevated=[{k:mass.unpack(x+(x<<mass.K))for k,x in zip(KEYS,row)}for row in out]
    return nominal,*elevated
def transform(data,box):
    g,_,d,_=poly(data)
    r=[[x+y for x,y in zip(u,v)]for u,v in zip(data['repair'],data['extra_repair'])]
    return [[v for row in controls(A,box)for v in row]for A in (g,d,r)]
def batch(z,box):
    B,X,Y=[transform(data,box)for data in z]
    return [(a,[y-x for y,x in zip(c,b)])for a,b,c in zip(B,X,Y)]
def check(layers,box,delta,rate=192):
    (p0,p1),(h0,h1)=box
    mn=lambda a,t:min(v-delta*abs(w)for v,w in zip(a,t))
    mx=lambda a,t:max(v+delta*abs(w)for v,w in zip(a,t))
    q=dict(net=[floor(S*mn(*layers[0]))],damage=ceil(S*mx(*layers[1])),
           repair_upper=ceil(S*mx(*layers[2])),parent=floor(S*min(h0-delta,1-p1)))
    if not rate:return q
    return q|dict(drift=robust(q,((p0,p1),(h0-delta,h1+delta)),rate))
def sample(z):
    p=F(4,5);h=F(9,50)
    for name,q in zip(('normal','fixed','forced'),z):
        U,V=poly(q)[:2]
        print(name,[float(at(A,p,h))*1e6 for A in (U,V)],flush=True)
def pilot():
    for ids,before in raw(SELECT):
        z=layers(ids,before)
        sample(z)
        G=batch(z,BOX)
        for x in (0,10,20,30,40,50):
            print(len(ids),x,check(G,BOX,F(x,1000),0),flush=True)
if __name__=='__main__':pilot()
