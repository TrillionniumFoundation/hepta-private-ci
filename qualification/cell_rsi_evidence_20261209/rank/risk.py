"""Numerical check of the fixed, independent Gaussian k-dimensional shared-head gate."""
import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path

TINY=1e-290

def gamma_p(a,x):
    if x<=0: return 0.0
    if x<a+1:
        term=1/a
        total=term
        for j in range(1,1000):
            term*=x/(a+j)
            total+=term
            if term<total*2e-16: break
        else: raise ValueError('gamma series')
        return math.exp(-x+a*math.log(x)-math.lgamma(a))*total
    b=x+1-a
    c=1/TINY
    d=1/b
    h=d
    for j in range(1,1000):
        num=-j*(j-a)
        b+=2
        d=num*d+b
        if abs(d)<TINY:d=TINY
        c=b+num/c
        if abs(c)<TINY:c=TINY
        d=1/d
        delta=d*c
        h*=delta
        if abs(delta-1)<4e-15:break
    else:raise ValueError('gamma fraction')
    return 1-math.exp(-x+a*math.log(x)-math.lgamma(a))*h

def beta_fraction(a,b,x):
    c=1.0
    d=1-(a+b)*x/(a+1)
    if abs(d)<TINY:d=TINY
    d=1/d
    h=d
    for m in range(1,1000):
        for num in (m*(b-m)*x/((a+2*m-1)*(a+2*m)),
                    -(a+m)*(a+b+m)*x/((a+2*m)*(a+2*m+1))):
            d=1+num*d
            if abs(d)<TINY:d=TINY
            c=1+num/c
            if abs(c)<TINY:c=TINY
            d=1/d
            delta=d*c
            h*=delta
        if abs(delta-1)<4e-15:return h
    raise ValueError('beta fraction')

def beta_cdf(a,b,x):
    if x<=0:return 0.0
    if x>=1:return 1.0
    front=math.exp(math.lgamma(a+b)-math.lgamma(a)-math.lgamma(b)+a*math.log(x)+b*math.log1p(-x))
    if x<(a+1)/(a+b+2):return front*beta_fraction(a,b,x)/a
    return 1-front*beta_fraction(b,a,1-x)/b

def maximum(n,k,y):
    c=(n-k)/2
    a=k/2
    b=c+0.5
    def state(s):
        z=1/s
        x=y*s/2
        F=gamma_p(c,x)
        Q=beta_cdf(b,a,z)
        left=math.exp(c*math.log(x)-x-math.lgamma(c))/F
        if z==1:right=0.0
        else:right=math.exp(b*math.log(z)+(a-1)*math.log1p(-z)+math.lgamma(a+b)-math.lgamma(a)-math.lgamma(b))/Q
        return F*Q,left-right
    if k<=2:return dict(probability=gamma_p(c,y/2),ratio_C_over_v=1.0)
    lo=1.0
    hi=2.0
    while state(hi)[1]>0:hi*=2
    for _ in range(65):
        mid=(lo+hi)/2
        if state(mid)[1]>0:lo=mid
        else:hi=mid
    s=(lo+hi)/2
    return dict(probability=state(s)[0],ratio_C_over_v=s)

def lower_quantile(fn,p):
    lo,hi=0.0,1.0
    while fn(hi)<p:hi*=2
    for _ in range(65):
        m=(lo+hi)/2
        if fn(m)<p:lo=m
        else:hi=m
    return (lo+hi)/2

def beta_sine_simpson(a,b,z,steps=1024):
    end=math.asin(math.sqrt(z))
    def f(t):
        return (2*math.sin(t)**round(2*a-1)*math.cos(t)**round(2*b-1)
                 * math.exp(math.lgamma(a+b)-math.lgamma(a)-math.lgamma(b)))
    h=end/steps
    return h/3*(f(0)+f(end)+sum((4 if j%2 else 2)*f(j*h) for j in range(1,steps)))

def gamma_radius_simpson(c,x,steps=1024):
    end=math.sqrt(x)
    def f(t):return 2*math.exp(-t*t-math.lgamma(c))*t**round(2*c-1)
    h=end/steps
    return h/3*(f(0)+f(end)+sum((4 if j%2 else 2)*f(j*h) for j in range(1,steps)))

def run(plan):
    rows=[]
    grid_error=integral_error=0.0
    for n,k in plan['pairs']:
        c=(n-k)/2
        for alpha in plan['alphas']:
            naive=lower_quantile(lambda x:gamma_p(c,x/2),alpha)
            safe=lower_quantile(lambda x:maximum(n,k,x)['probability'],alpha)
            op=maximum(n,k,safe)
            bad=maximum(n,k,naive)
            assert abs(op['probability']-alpha)<4e-13
            if k<=2:assert abs(naive-safe)<2e-12 and op['ratio_C_over_v']==1
            else:assert 0<safe<naive and bad['probability']>alpha and op['ratio_C_over_v']>1
            s=op['ratio_C_over_v']
            for q in (1.0, max(1,s*0.98),s,s*1.02,s*1.5,4*s):
                bta=beta_cdf(c+.5,k/2,1/q)
                gam=gamma_p(c,safe*q/2)
                val=bta*gam
                grid_error=max(grid_error,val-alpha)
                assert val<=alpha+2e-12
                i1=beta_sine_simpson(c+.5,k/2,1/q)
                i2=gamma_radius_simpson(c,safe*q/2)
                integral_error=max(integral_error,abs(bta-i1),abs(gam-i2))
            rows.append(dict(n=n,k=k,alpha=alpha,safe_threshold_over_C=safe/n,
               naive_threshold_over_C=naive/n,naive_worst_joint=bad['probability'],
               worst_v_over_C=1/s,worst_s_for_naive=bad['ratio_C_over_v']))
    assert integral_error<2e-9
    return {'rows':rows,'grid_max_excess':grid_error,'max_quadrature_error':integral_error,
            'model_fits':0,'rng_draws':0,'task_effectiveness_measured':False}

if __name__=='__main__':
    root=Path(__file__).resolve().parent
    t,c=time.perf_counter_ns(),time.process_time_ns()
    plan=json.loads((root/'PLAN.json').read_bytes())
    result=run(plan)
    result.update(python=platform.python_version(),program_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  plan_sha256=hashlib.sha256((root/'PLAN.json').read_bytes()).hexdigest(),
                  wall_ns=time.perf_counter_ns()-t,cpu_ns=time.process_time_ns()-c)
    with (root/'RESULT.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({'cases':len(result['rows']),'max_quadrature_error':result['max_quadrature_error'],'wall_ns':result['wall_ns']}))
