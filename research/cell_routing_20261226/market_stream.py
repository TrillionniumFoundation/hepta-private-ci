"""Fractional prefix disbursement bounds. No account management or payment effects."""
from dataclasses import dataclass
from fractions import Fraction as F
import json
import sys

from market_advance import BASE,GOOD,IDS,NAMES,PEOPLE,ROOT,STATES,blend,body,budget,certificates,require,validate


def verify(raw,v,f):
    require(type(raw) is dict and raw.keys()==set(GOOD),"coverage")
    tables={}
    for k in GOOD:
        first,combined=raw[k]
        a,b=[dict(zip(IDS,map(F,obj),strict=True)) for obj in (first,combined)]
        require(all(type(z) is str and str(F(z))==z for row in (first,combined) for z in row),"amount")
        c=F(budget(v[k]),2)
        validate(*blend(v,f,{k:1}),F(),a)
        validate(*blend(v,f,{k:1,BASE:c}),F(),b)
        require(all(b[i]>=a[i] for i in IDS),"prior good payment")
        tables[k]=(a,b)
    return tables


def load():
    v,f,_,original=certificates()
    pair=verify(json.loads((ROOT/"market_stream_basis.json").read_bytes()),v,f)
    for mode,(a,final) in original.items():
        require(all(x[i]>=a[i] for x in final.values() for i in IDS),"prior bad payment")
    return v,f,original,pair


def cap(w,mode,s):
    require(mode in ("fixed","joining") and type(s) is int and s in STATES,"setting")
    r=max(F(),-budget(w)/F(2))
    if s!=9:
        return w[s]
    first=w[13]-w[12]
    last=w[11]-w[3]
    if mode=="joining":
        return min(w[9],first+last)
    return min(w[9],first+r+last+r/2)


@dataclass(frozen=True)
class Portfolio:
    # Each entry is a nonnegative multiple of a single or a paired ray.
    # A pair is counted in units of its non-T type. The arrival order
    # matters for who has already been paid, not for the total left over.
    t:F
    good:dict
    early_t:dict
    late_t:dict

    @staticmethod
    def empty():
        return Portfolio(F(),*({k:F() for k in GOOD} for _ in range(3)))

    def extend(self,v,label,q):
        require(label in NAMES and type(q) in (int,F) and q>0,"increment")
        t=self.t
        a,b,c=self.good.copy(),self.early_t.copy(),self.late_t.copy()
        if label==BASE:
            t+=q
            for k in GOOD:
                cost=F(budget(v[k]),2)
                used=min(a[k],t/cost)
                a[k]-=used
                c[k]+=used
                t-=cost*used
        else:
            cost=F(budget(v[label]),2)
            used=min(F(q),t/cost)
            a[label]+=q-used
            b[label]+=used
            t-=cost*used
        return Portfolio(t,a,b,c)

    def compute(self,state,mode,amounts):
        v,f,original,pair=state
        require(mode in original and set(amounts)==set(NAMES),"scope")
        pre,finish=original[mode]
        w,h=blend(v,f,amounts)
        r=self.t
        require(r==max(F(),-budget(w)/F(2)) and r>=0,"unmatched")
        t=r
        paid={i:pre[i]*r for i in IDS}
        for k in GOOD:
            a,b,c=self.good[k],self.early_t[k],self.late_t[k]
            require(min(a,b,c)>=0 and a+b+c==amounts[k] and not (r and a),"partition")
            cost=F(budget(v[k]),2)
            t+=cost*(b+c)
            plain,combined=pair[k]
            for i in IDS:
                paid[i]+=a*plain[i]+b*cost*finish[k][i]+c*combined[i]
        require(t==amounts[BASE],"T balance")
        closing={i:paid[i]+r*(finish[BASE][i]-pre[i]) for i in IDS}
        validate(w,h,r,closing)
        require(all(0<=paid[i]<=closing[i] for i in IDS),"no clawback")
        for s in STATES:
            require(sum(paid[s,p] for p in PEOPLE if s&p)==cap(w,mode,s),"prefix optimum")
        return w,r,paid,closing


def stream(state,mode,start,steps):
    require(type(start) is int and start in STATES and mode in ("fixed","joining"),"start")
    pocket=Portfolio.empty()
    totals={k:F() for k in NAMES}
    s=start
    booked={p:F() for p in PEOPLE}
    previous={(g,p):F() for g,p in IDS}
    log=[]
    for kind,value in steps:
        if kind=="join":
            require(mode=="joining" and type(value) is int and value in PEOPLE and not value&s,"join")
            s|=value
        else:
            require(type(value) in (str,int,F),"units")
            q=F(value)
            pocket=pocket.extend(state[0],kind,q)
            totals[kind]+=q
        w,r,paid,closing=pocket.compute(state,mode,totals)
        require(all(paid[i]>=previous[i] for i in IDS),"history monotonicity")
        next_paid={p:paid.get((s,p),F()) for p in PEOPLE}
        delta=[next_paid[p]-booked[p] for p in PEOPLE]
        tail=[closing.get((s,p),F())-next_paid[p] for p in PEOPLE]
        require(min(delta+tail)>=0 and w[s]==sum(next_paid.values())+sum(tail),"flow")
        log.append(dict(active=s,worth=str(w[s]),loss=str(r),increment=list(map(str,delta)),
                        reserve=str(sum(tail)),if_stop=list(map(str,tail))))
        booked=next_paid
        previous=paid
    return log


if __name__=="__main__":
    model=load()
    sys.stdout.buffer.write(body([stream(model,*row) for row in json.load(sys.stdin)])+b"\n")
