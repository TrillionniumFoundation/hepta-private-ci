"""Brier sign stability in a finite joint-address TV ball. No stochastic coverage assumed."""
from fractions import Fraction as F
import json,sys
from pathlib import Path
from itertools import product

Q=1<<32
def need(x):
    if not x:
        raise ValueError('TV certificate')

def histogram(rows):
    v=[a for n,x,y in rows for a in [n-x,x-y,y]]
    need(min(v)>=0 and sum(v)>0)
    return [F(y,sum(v)) for y in v]

def unit(x):
    return [x.numerator,x.denominator,float(x)]

def tv(p,q):
    return sum(abs(x-y) for x,y in zip(p,q,strict=True))/2

def risk(p,d):
    return sum(x*y for x,y in zip(p,d,strict=True))

def shift(p,d,r):
    # Exact minimum over q>=0, sum q=1, TV(q,p)<=r.
    need(0<=r<=1 and len(d)==len(p) and sum(p)==1)
    dest=d.index(min(d))
    q=p[:]
    for i in sorted(range(len(d)),key=lambda i:-d[i]):
        if not r or d[i]==d[dest]:
            break
        take=min(q[i],r)
        q[i]-=take
        q[dest]+=take
        r-=take
    return q

def radius(p,d):
    # Distance to the closed halfspace E_q[d] <= 0 for positive E_p[d].
    delta=risk(p,d)
    if delta<=0:
        return F(0)
    if min(d)>0:
        return None
    mass=F(0)
    for i in sorted(range(len(d)),key=lambda i:-d[i]):
        gap=d[i]-min(d)
        if gap:
            step=min(p[i],delta/gap)
            mass+=step
            delta-=gap*step
            if delta==0:
                need(risk(shift(p,d,mass),d)==0)
                if mass>0:
                    need(risk(shift(p,d,mass*F(999,1000)),d)>0)
                return mass
    raise ValueError('unreachable')

def differences(a,b,h):
    return [(u[h]-Q*y)**2-(v[h]-Q*y)**2
            for u,v in zip(a,b,strict=True) for y in [0,int(h==0),1]]

def preflight(history,forecast):
    states=[histogram(w['full']) for w in history[2:]]
    r=max(tv(u,v) for u,v in zip(states,states[1:]))
    p=states[-1]
    audit={}
    for k in ('source','adaptive','transfer'):
        for ref in ('carry','fixed8'):
            parts=[]
            for h in range(2):
                d=differences(forecast[k],forecast[ref],h)
                sign=1 if risk(p,d)>0 else -1
                margin=radius(p,[sign*z for z in d])
                bottom=risk(shift(p,d,r),d)
                top=risk(shift(p,[-z for z in d],r),d)
                need(bottom<=risk(p,d)<=top)
                parts.append(dict(mean=unit(risk(p,d)/(Q*Q)),lower=unit(bottom/(Q*Q)),
                    upper=unit(top/(Q*Q)),cross=None if margin is None else unit(margin),
                    verdict='reject' if bottom>0 else 'improve' if top<0 else 'undetermined'))
            audit[k+'-'+ref]=parts
    return dict(radius=unit(r),tests=audit)

def evaluate(data,forecast):
    book=preflight(data['train'],forecast)
    # Do not pass any validation row to preflight.
    p=histogram(data['train'][-1]['full'])
    result={}
    for name in ['primary','unseen','overlap','ssa','va','studentaid']:
        docs=[r for r in data['documents'] if r['domain']!='dmv' and
            (name in ('primary',r['domain']) or (name=='unseen' and not r['seen']) or
             (name=='overlap' and r['seen']))]
        rows=[[sum(r['full'][i][j] for r in docs) for j in range(3)] for i in range(64)]
        q=histogram(rows)
        gap=tv(p,q)
        within=gap<=F(*book['radius'][:2])
        checks={}
        for kind,t in book['tests'].items():
            a,b=kind.split('-')
            values=[]
            for h,v in enumerate(t):
                d=differences(forecast[a],forecast[b],h)
                actual=risk(q,d)/(Q*Q)
                if within:
                    need(F(*v['lower'][:2])<=actual<=F(*v['upper'][:2]))
                values.append(unit(actual))
            checks[kind]=values
        result[name]=dict(variation=unit(gap),within=within,checks=checks)
    return dict(training=book,held=result)

def controls():
    # Exhaust every three-atom histogram on a four-sample grid; LP optima occur on that grid.
    grid=[[F(x,4) for x in a] for a in product(range(5),repeat=3) if sum(a)==4]
    examples=0
    for p in grid:
        for n in range(5):
            r=F(n,4)
            feasible=[q for q in grid if tv(q,p)<=r]
            for d in product((-1,0,2),repeat=3):
                q=shift(p,d,r)
                need(tv(q,p)<=r and risk(q,d)==min(risk(z,d) for z in feasible))
                radius(p,d)
                examples+=1
    return examples

if __name__=='__main__':
    obj=json.load(sys.stdin)
    v=evaluate(obj['counts'],obj['predictions'])
    v['controls']=controls()
    print(json.dumps(v,sort_keys=True,separators=(',',':')))
