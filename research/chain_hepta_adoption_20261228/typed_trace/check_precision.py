"""Recompute HTE4 fixtures and certify the first visible step for the slowest rate."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
from hashlib import sha256
from math import factorial
from pathlib import Path
import json
import re

HERE=Path(__file__).resolve().parent
KERNEL='ffe5a1d455901fb40c14037b555a82b59dd01cd94356c3897defd221c458c3d5'
OLD_VECTORS='78a71a5d9f76c7b164dd0a710cb37ccb5f0d8a26072c507fee1b2e2b5b0f332d'
S=1<<102
Q=1<<24
U=1<<48
T=Q*U


def check(ok,why):
    if not ok:raise ArithmeticError(why)


def coeff(r,dt,bits):
    check(0<=r<2**128 and 0<dt<2**64,'rate and time')
    x=F(r*dt,S)
    if x>64:return 0
    scale=1<<bits
    shift=8 if bits==62 else next(j for j in range(9)if x*4<=2**j)
    z=F(round(scale*x/2**shift),scale)
    a=scale
    for j in range(14 if bits==62 else 20,0,-1):
        a=round(scale-z*a/j)
    for _ in range(shift):
        a=round(F(a*a,scale))
    check(0<=a<=scale,'coefficient')
    return a


def step(x,drive,r,dt,bits=102):
    s=1<<bits
    a=coeff(r,dt,bits)
    return round(F(x*a+drive*U*(s-a),s))


def q24(x):
    return round(F(x,U))


def numbers(raw,name):
    m=re.search(r'const '+name+r': \[(?:u128|i128|i64); 151\] = \[([\s\d,]+)\];',raw)
    check(m,'fixed table '+name)
    row=list(map(int,re.findall(r'\d+',m[1])))
    check(len(row)==151,'width')
    return row


def analytic_bound():
    delta=F(1,2*S)
    residual=F(1,4**21*factorial(21))
    core=256*(F(7,3)*delta+residual)+255*delta
    # e^64 > this positive partial sum.
    cut=1/sum(F(64**j,factorial(j)) for j in range(201))
    check(0<core<cut<F(161,10**30),'uniform certificate')
    return core,cut


def check_slow(r,core):
    limit=U//2
    check(coeff(r,1,62)==1<<62 and coeff(r,1,102)==S-r,'unit coefficients')
    change=lambda x:F((T-x)*r,S)
    inc=round(change(0))
    check(F(2*inc-1,2)<change(limit)<=change(0)<F(2*inc+1,2),'same integer increment')
    count=limit//inc+1
    check((count-1)*inc<=limit<count*inc,'repeated crossing')
    check(q24((count-1)*inc)==0 and q24(count*inc)==1,'displayed repeated')
    check(step(0,Q,r,1)==205 and step(205,Q,r,1)==410,'slow positive update')
    check(step(0,Q,1,1)==0 and coeff(1,1,102)<S,'retention motion without state motion')
    # A direct call covers one interval n times as long. Its true unit-step
    # response T*(1-exp(-x)) lies in these alternating-series bounds.
    def bounds(n):
        x=F(n*r,S)
        check(0<=x<=F(1,4),'small direct time')
        base=x-x*x/2
        return (T*(base-core)-F(1,2), T*(base+x**3/6+core)+F(1,2))
    lo,hi=0,count
    while hi-lo>1:
        mid=(lo+hi)//2
        if bounds(mid)[0]>limit:hi=mid
        else:lo=mid
    check(bounds(lo)[1]<limit<bounds(hi)[0],'direct threshold separated')
    y0,y1=step(0,Q,r,lo),step(0,Q,r,hi)
    check(q24(y0)==0 and q24(y1)==1,'displayed direct')
    return dict(rate_q102=r,first_two_hidden=[205,410],first_two_shown=[0,0],
                repeated_first_q24_tick=count,direct_first_q24_us=hi,
                difference_us=count-hi,halfway=limit,
                repeated_bracket=[(count-1)*inc,count*inc],direct_bracket=[y0,y1])


def run():
    raw=(HERE/'temporal_trace_precise.rs').read_bytes()
    check(sha256(raw).hexdigest()==KERNEL,'HTE4 identity')
    text=raw.decode('ascii')
    rates=numbers(text,'RATES')
    check(all(a<b for a,b in zip(rates,rates[1:])),'rate order')
    old=dict(rates=rates,outputs=[])
    grid=[]
    for i,dt in enumerate((1000,1000000,86400000000)):
        x=[step(0,Q,r,dt) for r in rates]
        y=list(map(q24,x))
        check(x==numbers(text,'SCALED_'+str(i)) and y==numbers(text,'READOUT_'+str(i)),'exact outputs')
        prior=[step(0,Q,r,dt,62) for r in rates]
        prior_y=list(map(q24,prior))
        old['outputs'].append(dict(dt=dt,internal=prior,projected=prior_y))
        grid.append(dict(dt=dt,hidden_changed=sum(a!=b for a,b in zip(x,prior)),
                         q24_changed=sum(a!=b for a,b in zip(y,prior_y)),
                         nonzero_shown_as_zero=sum(a!=0 and b==0 for a,b in zip(x,y)),
                         max_abs_hidden_delta=max(abs(a-b)for a,b in zip(x,prior)),
                         hidden_sum=sum(x),q24_sum=sum(y)))
    check(sha256(json.dumps(old,indent=1,sort_keys=True).encode()+b'\n').hexdigest()==OLD_VECTORS,'HTE3 grid')
    owner=[]
    x=0
    for i in range(3):
        d=Q+q24(x)
        x=step(x,d,rates[100],10) if i else d*U
        owner.append([d,x,q24(x)])
    check(owner==[[Q,T,Q],[2*Q,5891738786960918495882,20931661],
                  [37708877,7061111092421412054618,25086106]],'owner feedback')
    check(step(-8*T,8*Q,S,1)==9982747179359807624274,'negative prior')
    check(step(8*T,-8*Q,S,1)==-9982747179359807624274,'negative drive')
    check(step(3*U,-4,S,1)==-401057906890198 and step(-3*U,4,S,1)==401057906890198,'signed')
    core,cut=analytic_bound()
    with localcontext()as ctx:
        ctx.prec=18
        ctx.rounding='ROUND_CEILING'
        upper=lambda x:str(Decimal(x.numerator)/Decimal(x.denominator))
        return dict(kernel=KERNEL,legacy_grid=OLD_VECTORS,grid=grid,matched=453,
                    core_bound=upper(core),global_bound=upper(cut),
                    one_step_hidden_bound=upper((1<<76)*cut+F(1,2)),
                    slow=check_slow(rates[0],core),owner=owner)


if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
