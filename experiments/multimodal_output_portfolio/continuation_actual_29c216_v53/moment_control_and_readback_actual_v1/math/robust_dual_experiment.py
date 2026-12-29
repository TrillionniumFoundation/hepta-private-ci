"""Bounded synthetic checks for the two proved duals and a concave portfolio actor.

Only generated rational cases are inputs. Independent scalar minimization uses
neither closed-form adversarial optimizer. This is a numerical investigation,
not a model-training result or a proof of floating-point error bounds.
"""
import decimal
from decimal import Decimal as D
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import time

START = time.monotonic()
END = START + 240
decimal.getcontext().prec = 70
ZERO, ONE, TWO = D(0), D(1), D(2)

def guard():
    if time.monotonic() >= END:
        raise TimeoutError('240 second numerical work budget')

def lc(x):
    a = abs(x)
    return a + (ONE + (-TWO*a).exp()).ln() - TWO.ln()

def tanh(x):
    e = (TWO*x).exp()
    return (e-ONE)/(e+ONE)

def entropy(s):
    assert -ONE <= s <= ONE
    terms = [ONE+s, ONE-s]
    return sum((x*x.ln() if x else ZERO) for x in terms)/TWO

def scalar_min(f, lo, hi, steps=180):
    """Golden-section bounded minimization, with both endpoints retained."""
    if lo == hi:
        return lo, f(lo), ZERO
    ratio = (D(5).sqrt()-ONE)/TWO
    a, b = lo, hi
    c, d = b-ratio*(b-a), a+ratio*(b-a)
    fc, fd = f(c), f(d)
    for _ in range(steps):
        guard()
        if fc <= fd:
            b,d,fd = d,c,fc
            c=b-ratio*(b-a);fc=f(c)
        else:
            a,c,fc = c,d,fd
            d=a+ratio*(b-a);fd=f(d)
    points = [(lo,f(lo)),(hi,f(hi)),(c,fc),(d,fd)]
    x,y=min(points,key=lambda row:row[1])
    return x,y,b-a

def primal_root(p,v,h,beta,rho,lam,reward):
    m=sum(pi*vi for pi,vi in zip(p,v))
    variance=sum(pi*(vi-m)**2 for pi,vi in zip(p,v))
    # Stable primal form is distinct from the dual objective.
    rhs=m-beta*variance/((ONE+variance/h).sqrt()+ONE)+h*reward
    lo,hi=D(-4),ZERO
    def residual(u):
        return (ONE+h*rho)*u+h*lam*lc(u)-rhs
    assert residual(lo) <= 0 <= residual(hi)
    for _ in range(210):
        mid=(lo+hi)/TWO
        if residual(mid)>0:hi=mid
        else:lo=mid
    return (lo+hi)/TWO,m,variance,rhs

def binary_cases():
    result=[]
    # Unequal counts, an endpoint value, equal values, and a zero support atom.
    for counts,v in [([1,1],[D(-2),ZERO]),([1,9],[D('-1.7'),D('-.2')]),
                     ([37,63],[D('-.9'),D('-.9')]),([0,7],[D(-2),D('-.4')])]:
        p=[D(x)/D(sum(counts)) for x in counts]
        for h in [D('.001'),D('.1'),D(2)]:
            for beta in [ZERO,D('.25'),D('.5')]:
                guard()
                rho,lam,reward=ONE,D('.25'),D('-.1')
                u,m,var,rhs=primal_root(p,v,h,beta,rho,lam,reward)
                def pen(x):
                    if beta==0:return ZERO
                    if not p[0] or not p[1]:return ZERO
                    chi=(x-p[0])**2/(p[0]*p[1])
                    rad=beta**2-chi/h
                    assert rad>=D('-1e-60')
                    return h*(beta-max(ZERO,rad).sqrt())
                radius=beta*(h*p[0]*p[1]).sqrt()
                lo,hi=max(ZERO,p[0]-radius),min(ONE,p[0]+radius)
                if beta==0 or not p[0] or not p[1]:lo=hi=p[0]
                qnum,gnum,qwidth=scalar_min(lambda x:x*v[0]+(ONE-x)*v[1]+pen(x),lo,hi)
                dnum,unum,dwidth=scalar_min(
                    lambda d:(gnum+h*reward+h*lam*entropy(d/lam))/(ONE+h*(rho+d)), -lam,lam)
                den=(ONE+var/h).sqrt()
                qs=[pi*(ONE-beta*(vi-m)/den) for pi,vi in zip(p,v)]
                chi=sum((qi-pi)**2/pi for pi,qi in zip(p,qs) if pi)
                raw_g=m-beta*var/(den+ONE)
                qformula_error=abs(qnum-qs[0]);dual_error=abs(unum-u)
                row={'counts':counts,'values':list(map(str,v)),'h':str(h),'beta':str(beta),
                     'primal_u':str(u),'independent_dual_u':str(unum),'u_abs_error':str(dual_error),
                     'primal_g':str(raw_g),'independent_dual_g':str(gnum),'g_abs_error':str(abs(gnum-raw_g)),
                     'q_closed':list(map(str,qs)),'q_numerical_first':str(qnum),
                     'q_abs_error':str(qformula_error),'d_closed':str(lam*tanh(u)),
                     'd_numerical':str(dnum),'d_abs_error':str(abs(dnum-lam*tanh(u))),
                     'chi_square':str(chi),'chi_square_radius':str(beta*beta*h),
                     'sum_q_minus_one':str(sum(qs)-ONE),'q_min':str(min(qs)),
                     'q_search_final_width':str(qwidth),'d_search_final_width':str(dwidth)}
                assert dual_error<D('1e-32') and abs(gnum-raw_g)<D('1e-32')
                assert min(qs)>=0 and abs(sum(qs)-ONE)<D('1e-60')
                assert chi<=beta*beta*h+D('1e-60')
                result.append(row)
    # Positive support with zero lambda: the discount minimization is a singleton.
    p=[D(1)/D(4),D(3)/D(4)];v=[D(-2),D('-.2')]
    u,m,s,rhs=primal_root(p,v,D('.2'),D('.5'),ONE,ZERO,D('-.1'))
    assert abs(u-rhs/(ONE+D('.2')))<D('1e-60')
    return {'cases':result,'zero_lambda_singleton':{'passed':True,'u':str(u)}}

def continuous_cases():
    rng=random.Random(962216)
    rows=[]
    for beta in [0.0,.1,1.0,4.0]:
        for lam in [0.0,.25,2.0]:
            for y in [-3.0,-.2,0.0,1.1]:
                z=[rng.uniform(-2,2) for _ in range(3)]
                norm2=sum(x*x for x in z);den=math.sqrt(1+norm2)
                nu=[-beta*x/den for x in z];d=lam*math.tanh(y)
                def penalty_n(v):return beta-math.sqrt(max(0.0,beta*beta-sum(x*x for x in v)))
                def penalty_d(s):
                    if lam==0:return 0.0
                    a=s/lam
                    return lam*.5*sum(x*math.log(x) if x else 0.0 for x in (1+a,1-a))
                primal=-lam*math.log(math.cosh(y))-beta*(den-1)
                dual=-d*y+sum(a*b for a,b in zip(nu,z))+penalty_d(d)+penalty_n(nu)
                minimum_sample_margin=math.inf
                for _ in range(60):
                    trial=[rng.gauss(0,1) for _ in z];n=math.sqrt(sum(x*x for x in trial))
                    trial=[x*beta*rng.random()**(1/3)/n for x in trial]
                    td=rng.uniform(-lam,lam)
                    val=-td*y+sum(a*b for a,b in zip(trial,z))+penalty_d(td)+penalty_n(trial)
                    minimum_sample_margin=min(minimum_sample_margin,val-primal)
                assert abs(dual-primal)<2e-12 and minimum_sample_margin>=-2e-12
                rows.append({'beta':beta,'lambda':lam,'y':y,'z':z,'value_error':dual-primal,
                             'minimum_of_60_adversary_margins':minimum_sample_margin})
    return rows

def project_simplex(y):
    ordered=sorted(y,reverse=True);total=0.0;theta=0.0
    for j,v in enumerate(ordered,1):
        total+=v;t=(total-1)/j
        if v-t>0:theta=t
    return [max(0.0,x-theta) for x in y]

def actor_cases():
    rng=random.Random(281216);rows=[]
    for case in range(4):
        # One-dimensional state, two Brownian coordinates, three resource shares.
        # Every covariance term includes both coordinates and cross-share terms.
        p=rng.uniform(-1,1);X=-rng.uniform(.2,1.5);beta=.7
        b=[rng.uniform(-1,1) for _ in range(3)]
        sigma=[[rng.uniform(-.8,.8) for _ in range(2)] for _ in range(3)]
        rewards=[rng.uniform(-.8,0) for _ in range(3)];eta=.35
        def value(w):
            sig=[sum(w[j]*sigma[j][k] for j in range(3)) for k in range(2)]
            norm2=sum(x*x for x in sig)
            return sum(w[j]*(p*b[j]+rewards[j]) for j in range(3)) \
                +.5*X*norm2-.5*eta*sum(x*x for x in w)-beta*(math.sqrt(1+p*p*norm2)-1)
        def grad(w):
            sig=[sum(w[j]*sigma[j][k] for j in range(3)) for k in range(2)]
            den=math.sqrt(1+p*p*sum(x*x for x in sig))
            return [p*b[j]+rewards[j]-eta*w[j]+X*sum(sigma[j][k]*sig[k] for k in range(2))
                    -beta*p*p*sum(sigma[j][k]*sig[k] for k in range(2))/den for j in range(3)]
        w=[1/3]*3;initial=value(w);history=[]
        for it in range(4000):
            guard();g=grad(w);gap=max(g)-sum(g[j]*w[j] for j in range(3))
            if it in (0,1,4,9,24,49,99,199) or gap<=1e-11:history.append({'iteration':it,'value':value(w),'gap':gap})
            if gap<=1e-11:break
            candidate=project_simplex([w[j]+.15*g[j] for j in range(3)])
            assert value(candidate)>=value(w)-1e-14
            w=candidate
        final=value(w);g=grad(w);gap=max(g)-sum(g[j]*w[j] for j in range(3))
        # Independent finite grid lower bound on the optimum; no gradient used.
        grid_n=240;best_grid=-math.inf;best_w=None
        for i in range(grid_n+1):
            guard()
            for j in range(grid_n+1-i):
                u=[i/grid_n,j/grid_n,1-(i+j)/grid_n];score=value(u)
                if score>best_grid:best_grid,best_w=score,u
        eps=1e-5;max_grad_error=0.0
        for j in range(3):
            wp=list(w);wm=list(w);wp[j]+=eps;wm[j]-=eps
            fd=(value(wp)-value(wm))/(2*eps)
            max_grad_error=max(max_grad_error,abs(fd-g[j]))
        assert abs(sum(w)-1)<1e-12 and min(w)>=0
        assert final+gap>=best_grid-1e-12 and final>=initial-1e-12
        assert max_grad_error<1e-8
        rows.append({'case':case,'parameters':{'p':p,'X':X,'beta':beta,'b':b,'sigma':sigma,'rewards':rewards,'eta':eta},
                     'initial_value':initial,'final_value':final,'w':w,'iterations':it,'frank_wolfe_gap':gap,
                     'grid_resolution':grid_n,'grid_points':(grid_n+1)*(grid_n+2)//2,
                     'independent_grid_best':best_grid,'grid_best_w':best_w,
                     'grid_minus_actor':best_grid-final,'finite_difference_gradient_max_error':max_grad_error,
                     'progress':history,'machine_error_bound_proved':False})
    return rows

def counterexamples():
    sq2=TWO.sqrt();sq3=D(3).sqrt()
    signed_g=ONE-TWO*sq2;probability_g=-sq3
    assert probability_g>signed_g and (ONE-sq2)/TWO<0
    horizon=D(2);continuation=-ONE+D('.5')*(-horizon).exp()
    true_stop=D('-.5');incorrect_absorbing_stop=-D('.5')*(-horizon).exp()
    assert continuation<true_stop<incorrect_absorbing_stop
    return {'outside_box':{'p':['.5','.5'],'v':['-2','0'],'h':'1','beta':'2',
             'signed_q_second':str((ONE-sq2)/TWO),'original_G':str(signed_g),
             'probability_constrained_G':str(probability_g),'strict_difference':str(probability_g-signed_g)},
            'stopping':{'rho':'1','lambda':'0','beta':'0','reward':'-1','terminal':'-.5','T_minus_t':'2',
              'fixed_T_continue':str(continuation),'immediate_Stop':str(true_stop),
              'incorrect_zero_reward_until_T':str(incorrect_absorbing_stop)}}

def main():
    report={'schema':'ndu.moment-dual.synthetic-experiment.v1','decimal_precision':70,
            'inputs':'fixed rational and seeded synthetic; no private model or dataset',
            'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'python':sys.version,'binary_dual':binary_cases(),'continuous_dual':continuous_cases(),
            'concave_actor':actor_cases(),'counterexamples':counterexamples(),
            'actual_model_training':None,'ordinary_B_comparison':None,'HIA_execution':None,
            'proof_of_machine_rounding_error':False,'wall_seconds':time.monotonic()-START,'passed':True}
    raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    path=Path('ROBUST_DUAL_ACTUAL.json')
    with path.open('xb') as stream:stream.write(raw)
    receipt={'passed':True,'artifact':{'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
             'binary_cases':len(report['binary_dual']['cases']),'continuous_cases':len(report['continuous_dual']),
             'actor_cases':len(report['concave_actor']),'wall_seconds':report['wall_seconds']}
    print(json.dumps(receipt,sort_keys=True))

if __name__=='__main__':
    main()
