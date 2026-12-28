"""Distributionally robust stopping and independent reconstruction of the compiled policy."""
from hashlib import sha256
from math import comb
from pathlib import Path
import json
import sys

from lineage_source import check,digest,wire
from reg59_trial import load

LIMIT=64
PRICES=(15,16,17,18,19)
Q=1<<32
M=1<<28
UNIT=56*Q*Q*128
FULL=UNIT*2*(128**LIMIT)
PREC=10**24
ROOT=Path(__file__).resolve().parent


def rd(x,y):
    return (2*x+y)//(2*y)


def value(x,y=FULL):
    return str(rd(PREC*x,y))


def generate():
    # Direct joint calculation over the hidden initial bit and next transition.
    for mask in range(8):
        a,b,c=mask>>2,(mask>>1)&1,mask&1
        weight_d=(3 if a!=b else 5)*(3 if c!=b else 5)
        weight_s=[3**sum(y==x for y in (a,b,c)) for x in (0,1)]
        success_d=weight_d*(35 if c else 21)
        success_s=weight_s[0]*14+weight_s[1]*42
        yield weight_d,sum(weight_s),success_d,success_s


def terminal(i,j,k,h,table,step,read):
    d,s=50**i*18**j*60**k,56**i*24**j*48**k
    w,z=d*(16-h)+s*h,d*h+s*(16-h)
    prior=rd(w*M,w+z)
    e0=e1=f0=f1=0
    changed=0
    for index,(a,b,c,t) in enumerate(table):
        q=rd(Q*(w*c+z*t),56*(w*a+z*b))
        next_p=step(prior,index)
        check(next_p==rd(M*prior*a,prior*a+(M-prior)*b))
        v=read(next_p,index)
        check(v==rd(Q*(next_p*b*c+(M-next_p)*a*t),56*a*b*M))
        changed+=int(v!=q)
        # Brier contribution under the two possible regimes.
        def both(y):
            l=y*y
            r=(Q-y)**2-l
            ld=56*a*l+c*r
            ls=56*b*l+t*r
            return d*ld+s*ls,s*ld+d*ls
        x,y=both(q)
        e0+=x
        e1+=y
        x,y=both(v)
        f0+=x
        f1+=y
    return d+s,e0,e1,f0,f1,changed


def solve(h,step,read,old):
    table=list(generate())
    frontier={}
    flags={}
    curve=[]
    changed=0
    for n in reversed(range(LIMIT+1)):
        current={}
        factor=128**(LIMIT-n)
        losses=[0,0,0,0]
        for i in range(n+1):
            for j in range(n+1-i):
                count=comb(n,i)*comb(n-i,j)
                mass,a,b,c,d,er=terminal(i,j,n-i-j,h,table,step,read)
                changed+=er
                a,b,c,d=(v*factor for v in (a,b,c,d))
                for m,l in enumerate((a,b,c,d)):
                    losses[m]+=l*count
                if n<LIMIT:
                    continuation=[sum(t) for t in zip(frontier[i+1,j],frontier[i,j+1],frontier[i,j],strict=True)]
                row=[]
                action=[]
                for x,y in ((a,b),(c,d)):
                    for price in PRICES:
                        take=0
                        if n<LIMIT:
                            at=len(row)
                            fee=(factor*mass*UNIT*3)>>price
                            dx=continuation[at]+fee
                            dy=continuation[at+1]+fee
                            q=continuation[at+2]+3*factor*mass*UNIT
                            take=int((16-h)*(dx-x)+h*(dy-y)<0)
                        row.extend((dx,dy,q) if take else (x,y,0))
                        action.append(take)
                flags[n,i,j]=action
                current[i,j]=row
        frontier=current
        curve.append([n,*losses])
    limits=frontier[0,0]
    r0=curve[-1][1]
    check(curve[-1][2]==r0)
    def blend(x,y):
        return (16-h)*x+h*y
    entries=[]
    for ix,price in enumerate(PRICES):
        a,b,qty=limits[3*ix:3*ix+3]
        c,d,use=limits[3*(ix+5):3*(ix+6)]
        low=blend(a,b)
        up=max(c*16,blend(c,d))
        fixed,num=min((blend(l,m)+16*3*n*(FULL>>price),n) for n,l,m,_,_ in curve)
        check(b>=a and low<=fixed<=16*r0 and low<=up)
        check(up-low<=16*(FULL>>52))
        if h==0:
            ref=old["prices"][ix]
            check((rd(c*10**15,FULL),rd(d*10**15,FULL),rd(use*10**15,FULL))==
                  (ref["cost"],ref["opposite"],ref["labels"]))
        if h==8:
            check(qty==use==0 and low==16*r0)
        entries.append(dict(power=price,steps=value(qty),hia_steps=value(use),fixed_n=num,
                            same=value(a),opposite=value(b),optimal=value(low,16*FULL),
                            hia_worst=value(up,16*FULL),fixed=value(fixed,16*FULL),
                            hia_gap=value(up-low,16*FULL),advantage=value(16*r0-low,16*FULL),
                            policy_changes=sum(v[ix]!=v[ix+5] for v in flags.values())))
    seq=sorted(flags.items())
    hia=digest([[*k,v[5:]] for k,v in seq])
    if h==0:
        check(hia==old["flags"])
    return dict(p16=h,prices=entries,reset=value(r0),states=len(flags),changed=changed,
                hia=hia,direct=digest([[*k,v[:5]] for k,v in seq]),
                fixed=digest(curve),root=digest(limits))


def run(folder):
    raw=(ROOT/"reg61_stop.json").read_bytes()
    check(sha256(raw).hexdigest()=="d372fd6206ba03f8ef98c22fd599be7da0c7aa3293ec2f48adebdc0ebbd63745")
    old=json.loads(raw)
    owned,step,read=load(folder)
    check(owned)
    return dict(scale=str(PREC),cases=[solve(h,step,read,old) for h in (0,1,2,4,8)])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
