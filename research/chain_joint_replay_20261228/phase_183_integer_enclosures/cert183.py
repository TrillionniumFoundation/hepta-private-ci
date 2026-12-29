"""Finite, outward-rounded reproduction of a synthetic two-context process.
Integer intervals on decimal scale Q. No data, weights, production or network access.
"""
import json,random,struct,platform
from pathlib import Path
from math import comb
from hashlib import sha256
Q=10**80
K,S=2**64,10**12
H,T,B=64,60,2048
def need(v):
    if not v:raise ValueError("interval certificate")
def enc(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode("ascii")
def up(n,d):return -((-n)//d)
def rat(n,d=1):return (n*Q//d,up(n*Q,d))
zero=rat(0)
one=rat(1)
def add(a,b):return a[0]+b[0],a[1]+b[1]
def neg(a):return -a[1],-a[0]
def sub(a,b):return add(a,neg(b))
def scale(a,n,d=1):
    need(n>=0 and d>0)
    return (a[0]*n//d,up(a[1]*n,d))
def mul(a,b):
    p=(a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1])
    return min(p)//Q,up(max(p),Q)
def recip(a):
    need(a[0]>0)
    return (Q*Q//a[1],up(Q*Q,a[0]))
def div(a,b):return mul(a,recip(b))
def exp_point(n):
    if n<0:return recip(exp_point(-n))
    need(0<=n<=4*Q)
    # y=n/(16Q)<=1/4. Beyond power 56 the tail is <=2 times term 57.
    y=scale((n,n),1,16)
    a=term=one
    for j in range(1,57):
        term=scale(mul(term,y),1,j)
        a=add(a,term)
    a=add(a,(0,scale(mul(term,y),2,57)[1]))
    for _ in range(4):a=mul(a,a)
    return a
def exp(a):return (exp_point(a[0])[0],exp_point(a[1])[1])
def sigmoid(a):return recip(add(one,exp(neg(a))))
def logz(a):
    # ln(z) = 2 atanh((z-1)/(z+1)). z in (1,5) on all visited states.
    need(Q<a[0]<=a[1]<5*Q)
    u=div(sub(a,one),add(a,one))
    sq=mul(u,u)
    need(0<u[0]<=u[1] and sq[1]<Q//2)
    t=u
    v=zero
    for i in range(1,382,2):
        v=add(v,scale(t,1,i))
        t=mul(t,sq)
    return scale(add(v,(0,scale(t,2,383)[1])),2)
def even(n,d):
    a,b=divmod(n,d)
    return a+int(2*b>d or (2*b==d and a%2==1))
stats={}
def nearest(x,unit,name):
    lo,hi=x[0]*unit,x[1]*unit
    n=even(lo,Q)
    margin=Q-2*max(abs(lo-Q*n),abs(hi-Q*n))
    need(lo<=hi and margin>0)
    if name not in stats:stats[name]=[0,2*Q,0]
    row=stats[name]
    row[0]+=1
    row[1]=min(margin,row[1])
    row[2]=max(hi-lo,row[2])
    return n
def powers(p):
    v=[one]
    for i in range(H):v.append(mul(v[-1],p))
    return v
def cell(state,c):
    t=rat(state,S)
    p=sigmoid(add(t,rat(c,10)))
    a=sigmoid(add(t,rat(15+c,50)))
    b=sigmoid(add(neg(t),rat(c-70,100)))
    lower=scale(a,2,5)
    upper=scale(add(one,b),1,2)
    dl=mul(lower,sub(one,a))
    du=neg(scale(mul(b,sub(one,b)),1,2))
    u=powers(p)
    v=powers(sub(one,p))
    mass=z=zero
    rows=[]
    cuts=[]
    for k in range(H+1):
        prob=scale(mul(u[k],v[H-k]),comb(H,k))
        need(prob[0]>=0)
        mass=add(mass,prob)
        if k<H:cuts.append(nearest(mass,K,'cdf'))
        value=add(scale(lower,H-k,H),scale(upper,k,H))
        w=exp(scale(value,3,2))
        d=add(scale(dl,H-k,H),scale(du,k,H))
        score=scale(sub(rat(k),scale(p,H)),2,3)
        z=add(z,mul(prob,w))
        rows.append((w,d,score))
    need(mass[0]<=Q<=mass[1] and 0<=cuts[0]<=cuts[-1]<=K and sorted(cuts)==cuts)
    return cuts,rows,z
def trace(seed,full):
    rng=random.Random(seed)
    t=400000000000
    states=[t]
    costs=[]
    tape=sha256()
    hist=sha256()
    thresholds=sha256()
    gradients=[]
    moments=sha256()
    context=nearest(rat(3,10),K,'context')
    for j in range(T+1):
        parts=[cell(t,c)for c in (-8,6)]
        z=add(scale(parts[0][2],3,10),scale(parts[1][2],7,10))
        costs.append(nearest(scale(logz(z),2,3),S,'cost'))
        if j==T:break
        cuts=[p[0] for p in parts]
        thresholds.update(enc(cuts))
        freq=[[0]*(H+1)for _ in (0,1)]
        for _ in range(B):
            x=rng.getrandbits(64)
            y=rng.getrandbits(64)
            tape.update(x.to_bytes(8,'little')+y.to_bytes(8,'little'))
            i=int(x>=context)
            k=0
            for a in cuts[i]:
                if y<a:break
                k+=1
            freq[i][k]+=1
        for f in freq:hist.update(struct.pack('<65H',*f))
        num=den=zero
        for part,f in zip(parts,freq):
            for count,(w,d,s) in zip(f,part[1]):
                if not count:continue
                weight=scale(w,count)
                den=add(den,weight)
                num=add(num,mul(weight,add(d,s) if full else d))
        need(den[0]>=B*Q)
        moments.update(enc([nearest(num,S,'num'),nearest(den,S,'den')]))
        g=nearest(div(num,den),S,'gradient')
        gradients.append(g)
        t=max(-3*S,min(3*S,even(2*t-g,2)))
        states.append(t)
    return dict(seed=seed,full=full,tape=tape.hexdigest(),thresholds=thresholds.hexdigest(),
                histogram=hist.hexdigest(),moments=moments.hexdigest(),states=states,
                cost_ticks=costs,gradient_ticks=gradients)
def main():
    rows=[]
    for seed in range(281311,281315):
        for flag in (True,False):
            rows.append(trace(seed,flag))
    stats_checked={k:dict(count=v[0],min_twice_slack=v[1],max_width=v[2])for k,v in stats.items()}
    data=dict(profile='synthetic-two-context-64-v1',method='outward-integer-sums-1',scale=Q,
        stats=stats_checked,python=platform.python_version(),training_rows=0,production=False,
        traces=rows,traces_sha256=sha256(enc(rows)).hexdigest())
    body=enc(data)
    with Path('cert183.json').open('xb')as out:out.write(body)
    print('cert',len(body),sha256(body).hexdigest(),data['traces_sha256'])
if __name__=='__main__':main()
