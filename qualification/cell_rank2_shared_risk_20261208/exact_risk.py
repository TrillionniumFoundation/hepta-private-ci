"""Independent stdlib arithmetic replay of the fixed-rank Gaussian calculation; no fits or random draws."""
import json, math, time, hashlib, sys, os, platform
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D, localcontext
from statistics import NormalDist

def cdf(x,nu):
    assert nu%2==0
    z=x/2
    return max(D(0),1-(-z).exp()*sum(z**j/D(math.factorial(j)) for j in range(nu//2)))
def inv(p,nu):
    lo,hi=D(0),D(200)
    for _ in range(190):
        mid=(lo+hi)/2
        if cdf(mid,nu)<p:lo=mid
        else:hi=mid
    return (lo+hi)/2
def simpson(f,lo,hi,N):
    assert N%2==0
    step=(hi-lo)/N
    return (step/3)*(f(lo)+f(hi)+4*sum(f(lo+j*step) for j in range(1,N,2))+2*sum(f(lo+j*step) for j in range(2,N,2)))
def main(root):
    t,cpu=time.perf_counter_ns(),time.process_time_ns()
    p=json.loads((root/'PLAN.json').read_text())
    nu,n,k=14,16,2
    alpha=D('0.05');old=D('0.2')
    with localcontext() as ctx:
        ctx.prec=65
        q=inv(alpha,nu); rows=[];grid=[];check=[]
        for cc in p['budgets']:
            C=D(str(cc));tc=C*q/n
            rows.append(dict(C=cc,certified_cutoff=float(tc),old_worst=float(cdf(n*old/C,nu))))
            for ss in p['ratios']:
                s=D(str(ss)); a=cdf(q/s,nu); b=min(D(1),s**(D(nu+1)/2)); j=a*b
                assert j<=alpha+D('1e-45')
                if ss==1:assert abs(j-alpha)<D('1e-45')
                grid.append(dict(C=cc,v_over_C=ss,accept=float(a),conditional_exceedance=float(b),joint=float(j)))
        for r in [0.05,0.25,0.5,0.75,1.0,2.,5.]:
            x=float(q)/r
            df=nu//2
            f=lambda z: z**(df-1)*math.exp(-z/2)/(2**df*math.factorial(df-1))
            c=simpson(f,0.,x,16384)
            power=(nu+1)/2
            # Substitute u=1/(1+B) on the upper beta-prime tail, yielding a beta density.
            tail=simpson(lambda u: power*u**(power-1),0.,min(1.,r),4096)
            pred=float(cdf(q/D(str(r)),nu))*min(1.,r**power)
            err=abs(c*tail-pred)
            assert err<=1e-10,(r,err)
            check.append(dict(v_over_C=r,joint_integrated=c*tail,joint_analytic=pred,absolute_difference=err))
    fee,saving=81947620,45435-16511
    res=dict(plan_sha256=hashlib.sha256((root/'PLAN.json').read_bytes()).hexdigest(),code_sha256=hashlib.sha256((root/'exact_risk.py').read_bytes()).hexdigest(),python=platform.python_version(),chi_square_14_lower_05=float(q),budgets=rows,grid=grid,numerical_integral=check,exact_risks=dict(shared_slope=str(F(15,13)),shared_intercept=str(F(1,650)),private_mean=str(F(3,4)+F(16,4700)),threshold=str((F(3,4)+F(16,4700)-F(1,650))*F(13,15))),amortization=dict(saving=saving,startup=fee,breakeven=(fee+saving-1)//saving,unamortized_at24=fee-24*saving),model_calls=0,random_draws=0,fitted_models=0,wall_ns=time.perf_counter_ns()-t,cpu_ns=time.process_time_ns()-cpu)
    assert len(grid)==84 and len(check)==7
    with (root/'RESULT.json').open('x') as f: json.dump(res,f,indent=2,allow_nan=False)
    print(json.dumps({k:res[k] for k in ['chi_square_14_lower_05','budgets','exact_risks','amortization','model_calls','wall_ns','cpu_ns']},allow_nan=False))
if __name__=='__main__': main(Path(__file__).parent)
