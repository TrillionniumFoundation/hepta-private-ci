"""Read a locked synthetic scalar proposal. No fitting, selection or holdout access."""
from pathlib import Path
import hashlib,math,json,runpy,sys
from fractions import Fraction as Q
from decimal import Decimal as D, localcontext
P=Path(__file__).resolve().parent
source=P/'spectrum.json'
def h(x):return hashlib.sha256(x).hexdigest()
raw=source.read_bytes()
if h(raw)!='cd0be8399cf754a635297cfd3e28aa11e2278282a2a8c95177caf42aa0a44750':raise ValueError('spectral inputs')
s=json.loads(raw)
rates=list(map(Q.from_float,s['rates']))
weight=list(map(Q.from_float,s['weights']))
if len(rates)!=151 or len(weight)!=151 or any(a>=b for a,b in zip(rates,rates[1:])):raise ArithmeticError
if [j for j,z in enumerate(weight) if z<0]!=[149,150]:raise ArithmeticError
tau=[max(1,min(86400000000,round(10**6/r))) for r in rates]
encoded=[round(r*(1<<102)/10**6) for r in rates]
if not all(0<r<1<<128 for r in encoded):raise ArithmeticError
coef=runpy.run_path(str(P/'euler377.py'))['coef']
S=2**62
def dec(x):return D(x.numerator)/x.denominator
def dot(w,x):return sum(a*b for a,b in zip(w,x))
def expm(r):return (-r).exp() if r<256 else D(0)
def convert(v):return [float(x) for x in v]

def audit():
    # Move negative mass at the two fastest rates to two slower adjacent ones.
    adjusted=weight.copy()
    flows=[]
    for j in (150,149):
        for i in (148,147):
            shift=min(-adjusted[j],adjusted[i])
            if shift:
                adjusted[i]-=shift
                adjusted[j]+=shift
                flows.append((i,j,shift))
    if min(adjusted)<0 or sum(adjusted)!=sum(weight):raise ArithmeticError
    total_bound=D(0)
    for i,j,m in flows:
        q=dec(rates[j]/rates[i])
        total_bound+=dec(m)*(1-1/q)*(-q.ln()/(q-1)).exp()
    a,b=list(map(dec,weight)),list(map(dec,adjusted))
    entries=[]
    coef_err=D(0)
    zero=0
    max_rate_err=max(abs(dec(r)/1000000-D(u)/(1<<102)) for r,u in zip(rates,encoded))
    for t in [1,10,100,1000,10**4,100000,200000,10**6,10**7,10**8,10**9,86400000000]:
        orig=[expm(dec(r)*t/1000000) for r in rates]
        mapped=[expm(D(t)/x) for x in tau]
        euler=[D(x)/(x+t) for x in tau]
        fast=[D(coef(u,t))/S for u in encoded]
        projected=[D(round(Q(coef(u,t)*2**24,S)))/(1<<24) for u in encoded]
        coef_err=max(coef_err,max(abs(x-y)for x,y in zip(orig,fast)))
        zero+=sum(a1==1 for a1 in fast)
        y=dot(a,orig)
        if not D('-1e-60')<=y-dot(b,orig)<=total_bound+D('1e-60'):raise ArithmeticError
        entries.append(dict(dt_us=t,reference=float(y),remap_abs=float(abs(dot(a,mapped)-y)),
                     euler_abs=float(abs(dot(a,euler)-y)),direct_abs=float(abs(dot(a,fast)-y)),
                     direct_q24_abs=float(abs(dot(a,projected)-y)),positive_drift=float(y-dot(b,orig))))
    k=1000
    typed=[round(Q(round(Q(2**72*k,k+u)),2**48)) for u in tau]
    packed=h(b''.join(n.to_bytes(8,'big',signed=True)for n in typed))
    if packed!='6e89496c41a5d656e4aee27b3c2d8d2ac71f5f651395067edea2a8ecb71ddbdb':raise ArithmeticError
    return dict(source=h(raw),selection=s["selection"],l1=float(sum(map(abs,weight))),
                tau_distinct=len(set(tau)),low=sum(x==1 for x in tau),high=sum(x==86400000000 for x in tau),
                q24_151_sha=packed,nonnegative_tail_moves=[[i,j,float(m)] for i,j,m in flows],
                moved_bound=float(total_bound),coefficient_max_abs=float(coef_err),rate_max_abs=float(max_rate_err),
                rounded_unity=zero,grid=entries)
if __name__=='__main__':
    with localcontext() as ctx:
        ctx.prec=76
        print(json.dumps(audit(),sort_keys=True,indent=1))
