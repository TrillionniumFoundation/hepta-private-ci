"""Six bounded, deterministic scientific experiments. Runtime and assets use Python's standard library."""
import base64
import copy
from dataclasses import replace
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import statistics

try:
    from ._native_prices import Parameters, RolloverCell
except ImportError:
    from _native_prices import Parameters, RolloverCell


def num(default,lo,hi,kind='float'):
    return dict(type=kind,default=default,min=lo,max=hi)


def enum(default,*choices):
    return dict(type='enum',default=default,choices=list(choices))


_CATALOG={
    'moving_wall':dict(question='When does carrying a survivor distribution improve a two-stage threshold prediction and its gradient?',params=dict(margin=num(.24,.05,.50),jump=num(.15,-.25,.30),sigma_first=num(.23,.15,.45),sigma_second=num(.30,.15,.45),drift=num(.03,-.12,.12),split=num(.45,.25,.75),paths=num(3500,512,10000,'int'))),
    'refractory_reset':dict(question='Can equal present prices distinguish active and refractory resetting populations?',params=dict(margin=num(.12,.035,.32),reset_margin=num(.085,.035,.25),refractory=num(.12,.04,.30),remaining_fraction=num(.85,.1,1.),drift=num(-.06,-.22,.17),sigma=num(.27,.18,.40),horizon=num(.7,.3,1.4),paths=num(2500,512,6500,'int'))),
    'two_censor':dict(question='How does censor-clock separation affect identifiability and finite-sample inverse error?',params=dict(distance=num(.75,.35,1.5),toward_drift=num(.8,.2,1.6),rate=num(.45,.15,.9),ratio=num(3.,1.001,8.),trials_per_clock=num(200,24,1200,'int'),repeats=num(70,16,120,'int'))),
    'protected_edit':dict(question='When do protected near-aliased edit keys amplify parameter and target errors?',params=dict(angle_deg={**num(15.,0.,85.),'minimum_positive':.001},protected_overlap=num(.65,.1,1.5),target_one=num(.18,-.45,.45),target_two=num(-.08,-.45,.45),key_noise=num(.004,.0001,.04))),
    'two_price':dict(question='Can a recovery edit and a margin edit independently steer two genuine He–Xiong continuation prices?',params=dict(margin=num(.30,.08,.70),recovery=num(.60,.35,.80),premium=num(.025,.005,.07),equity_move=num(.001,-.003,.003),loss_move=num(-.0007,-.003,.003))),
    'photo_retrieval':dict(question='Which paired per-photo effects survive when the retrieval direction, comparator and dependence assumptions change?',params=dict(control=enum('noprice','noprice','lif','attention'),direction=enum('all','all','it','ti','ia','ai','at','ta'),confidence=enum('95','90','95','99'),draws=num(500,200,1200,'int'))),
}


def catalog():
    return copy.deepcopy(_CATALOG)


def _params(kind,params):
    if not isinstance(kind,str) or kind not in _CATALOG:raise ValueError('unknown probe kind')
    if params is None:params={}
    specs=_CATALOG[kind]['params']
    if type(params) is not dict or set(params)-set(specs):raise ValueError('unknown parameter(s) or params is not a dictionary')
    ret={}
    for key,s in specs.items():
        v=params.get(key,s['default'])
        if s['type']=='enum':
            if type(v) is not str or v not in s['choices']:raise ValueError(key+' must be one of the registered choices')
        else:
            valid=type(v) is int if s['type']=='int' else type(v) in (float,int)
            if not valid or not s['min']<=v<=s['max'] or not math.isfinite(v):raise ValueError(key+' outside permitted finite range/type')
            v=int(v) if s['type']=='int' else float(v)
            if 'minimum_positive' in s and 0<v<s['minimum_positive']:raise ValueError(key+' must be zero or at least '+str(s['minimum_positive']))
        ret[key]=v
    return ret


def _phi(z):return .5*math.erfc(-z/math.sqrt(2.))


def _density(z):return math.exp(-z*z/2)/math.sqrt(2*math.pi)


def _hit(x,t,mu,sig):
    if x<=0:return 1.
    if t<=0:return 0.
    w=sig*math.sqrt(t);a=(-x-mu*t)/w;b=(-x+mu*t)/w
    return min(1.,max(0.,_phi(a)+math.exp(-2*mu*x/(sig*sig))*_phi(b)))


def _dhit(x,t,mu,sig):
    w=sig*math.sqrt(t);a=(-x-mu*t)/w;b=(-x+mu*t)/w;e=math.exp(-2*mu*x/(sig*sig))
    return -_density(a)/w+e*(-2*mu*_phi(b)/(sig*sig)-_density(b)/w)


def _simpson(f,a,b,n=384):
    h=(b-a)/n
    return h*(f(a)+f(b)+4*math.fsum(f(a+(2*k+1)*h) for k in range(n//2))+2*math.fsum(f(a+2*k*h) for k in range(1,n//2)))/3


def _moving(p,rng):
    x,jump,s1,s2,mu,t1,n=(p[k] for k in ('margin','jump','sigma_first','sigma_second','drift','split','paths'));t2=1-t1;v=s1*s1*t1;w1=math.sqrt(v);w2=s2*math.sqrt(t2)
    def kernel(y):
        return _density((y-x-mu*t1)/w1)/w1*(-math.expm1(-2*x*y/v))
    def bound(j):return max(0,j,x+mu*t1)+12*w1
    def prob(j,k=384):
        return 1-_simpson(lambda y:kernel(y)*(1-_hit(y-j,t2,mu,s2)),max(j,0.),bound(j),k)
    q=prob(jump);hi=prob(jump,768);sl=_simpson(lambda y:kernel(y)*(-_dhit(y-jump,t2,mu,s2)),max(jump,0.),bound(jump),768)
    h=1e-5;fd=(prob(jump+h,768)-prob(jump-h,768))/(2*h)
    m1=_simpson(kernel,0,bound(0.),768);m1ref=1-_hit(x,t1,mu,s1)
    naive=1-m1ref*(1-_hit(x-jump,t2,mu,s2));samples=[]
    for _ in range(n):
        y=x+mu*t1+w1*rng.gauss(0,1);z=y-jump+mu*t2+w2*rng.gauss(0,1)
        survive=(-math.expm1(-2*x*y/v)*-math.expm1(-2*(y-jump)*z/(w2*w2))) if min(y,y-jump,z)>0 else 0.
        samples.append(1-survive)
    mc=statistics.fmean(samples);se=statistics.stdev(samples)/math.sqrt(n)
    return dict(comparison='Propagated killed density versus restarting survivors at their initial margin; independent bridge Monte Carlo.',metrics=dict(hit_probability=hi,naive_probability=naive,naive_minus_exact=naive-hi,bridge_probability=mc,bridge_se=se,d_hit_d_wall_log_shift=sl,first_stage_survival=m1ref),checks=dict(quadrature_refinement_abs=abs(hi-q),first_stage_mass_abs=abs(m1-m1ref),derivative_fd_abs=abs(fd-sl),bridge_abs=abs(mc-hi),bridge_in_5se=abs(mc-hi)<=5*se+1e-12),units='Probability over two stages of total duration 1; derivative per unit log-boundary shift.',scope='Exogenous one-jump barrier; independent Brownian increments and constant drifts per interval.')


def _positive_ig(distance,toward,sigma,rng):
    # Conditional finite-time first passage; away drift contributes a defective mass.
    if toward<0 and rng.random()>math.exp(2*toward*distance/(sigma*sigma)):return math.inf
    k=abs(toward)
    if k<1e-9:
        z=rng.gauss(0,1);return distance**2/(sigma*sigma*z*z) if z else math.inf
    mean=distance/k;lam=(distance/sigma)**2;z=rng.gauss(0,1);a=mean*z*z/(2*lam);small=mean/(1+a+math.sqrt(a*(2+a)))
    return small if rng.random()<=mean/(mean+small) else mean*mean/small


def _refractory(p,rng):
    x,b,d,frac,mu,sig,t,n=(p[k] for k in ('margin','reset_margin','refractory','remaining_fraction','drift','sigma','horizon','paths'))
    lag=d*frac
    def count_moments(h):
        tail=[_hit(x+k*b,h-k*d,mu,sig) for k in range(1+math.floor(h/d))] if h>0 else []
        e=math.fsum(tail);var=math.fsum((2*k+1)*v for k,v in enumerate(tail))-e*e
        return e,max(var,0.)
    exact=[count_moments(t-l) for l in (0,lag)];observed=[];ses=[]
    for wait in (0.,lag):
        vals=[]
        for _ in range(n):
            elapsed=wait+_positive_ig(x,-mu,sig,rng);count=0
            while elapsed<=t:
                count+=1;elapsed+=d+_positive_ig(b,-mu,sig,rng)
            vals.append(count)
        observed.append(statistics.fmean(vals));ses.append(statistics.stdev(vals)/math.sqrt(n))
    a,r=exact[0][0],exact[1][0];pooled=(a+r)/2;one=_hit(x,t,mu,sig)
    return dict(comparison='Same active/reset margin with two different remaining refractory ages versus a single price-only calibration.',metrics=dict(active_expected_count=a,refractory_expected_count=r,price_only_mean=pooled,irreducible_group_mean_mse=(a-r)**2/4,one_shot_probability=one,active_minus_one_shot=a-one,active_variance=exact[0][1],refractory_variance=exact[1][1],mc_group_counts=observed,mc_group_se=ses),checks=dict(delay_monotone=r<=a+1e-12,counts_at_least_first_event=a>=one-1e-12,independent_mc_abs=[abs(a-observed[0]),abs(r-observed[1])],both_mc_in_5se=all(abs(v[0]-m)<=5*se+1e-9 for v,m,se in zip(exact,observed,ses))),units='Counts per neuron within horizon; squared differences between conditional mean counts.',scope='Independent passage times after fixed positive reset; the delayed group has absolute refractoriness with the same prospective activation margin.')


def _quantile(xs,q):
    vals=sorted(xs);pos=(len(vals)-1)*q;i=math.floor(pos);j=math.ceil(pos)
    return vals[i]+(vals[j]-vals[i])*(pos-i)


def _clock_probability(u,v,r):
    return math.exp(-u*2*r/(math.sqrt(v*v+2*r)+v))


def _invert(q1,q2,r1,r2):
    a,b=-math.log(q1),-math.log(q2)
    if b<=a or min(a,b)<=0:return None
    slope=(r2/b-r1/a)/(b-a)
    if slope<=0:return None
    u=1/math.sqrt(2*slope);v=u*(r1/a-a*slope)
    if not (math.isfinite(u) and math.isfinite(v)) or v<=0:return None
    return u,v


def _censor(p,rng):
    u,v,r,ratio,n,reps=(p[k] for k in ('distance','toward_drift','rate','ratio','trials_per_clock','repeats'));r2=r*ratio
    p1,p2=(_clock_probability(u,v,z) for z in (r,r2));truth=_invert(p1,p2,r,r2)
    def trial(rates):
        ps=[_clock_probability(u,v,k) for k in rates];errors=[];correct=0;held=[]
        for _ in range(reps):
            obs=[(sum(rng.random()<q for _ in range(n))+.5)/(n+1) for q in ps]
            fit=_invert(*obs,*rates)
            if fit is None:continue
            du,dv=math.log(fit[0]/u),math.log(fit[1]/v)
            errors.append(math.hypot(du,dv));correct+=max(abs(du),abs(dv))<=math.log(1.25)
            held.append(abs(_clock_probability(*fit,2*r)-_clock_probability(u,v,2*r)))
        out=dict(valid_replicates=len(errors),invalid_replicates=reps-len(errors),all_replicate_25pct_success=correct/reps)
        if errors:out.update(median_log_parameter_error_valid=_quantile(errors,.5),median_held_clock_probability_error_valid=_quantile(held,.5))
        return out
    requested=trial((r,r2));control_ratio=6. if ratio<4.5 else 1.1;control=trial((r,r*control_ratio))
    # Independent Wald hitting-time and exponential-censor generator; no use of analytic probability in draws.
    nm=2400;observed=[]
    for clock in (r,r2):
        yes=sum(_positive_ig(u,v,1.,rng)<=rng.expovariate(clock) for _ in range(nm));observed.append(yes/nm)
    two=[(a,b,_invert(_clock_probability(a,b,r),_clock_probability(a,b,r2),r,r2)) for a,b in ((.6,1.2),(1.14,.55),(u,v))]
    maxerr=max(max(abs(a-kk[0]),abs(b-kk[1])) for a,b,kk in two)
    return dict(comparison='Two independent binary exponentially censored cohorts versus a reference clock separation at the same two-cohort trial budget.',metrics=dict(event_probabilities=[p1,p2],true_parameter_solution=list(truth),requested_design=requested,control_ratio=control_ratio,control_design=control,mc_censor_probabilities=observed,mc_trials_per_clock=nm,probability_separation=p1-p2),checks=dict(max_dimensionless_multi_case_inverse_abs=maxerr,mc_abs=[abs(x-y) for x,y in zip(observed,(p1,p2))],mc_in_5se=all(abs(o-q)<=5*math.sqrt(q*(1-q)/nm) for o,q in zip(observed,(p1,p2)))),units='Dimensionless distance/sigma and drift/sigma under unit diffusion; probabilities are per independent binary censor trial.',scope='Positive toward drift and known independent exponential clocks; exact equations identify normalized distance/drift only. Half-count smoothing; invalid noisy inversions remain in the success denominator.')


def _dot(a,b):return math.fsum(x*y for x,y in zip(a,b))


def _norm(v):return math.sqrt(_dot(v,v))


def _protected(p,rng):
    angle,over,t0,t1,noise=(p[k] for k in ('angle_deg','protected_overlap','target_one','target_two','key_noise'));a=math.radians(angle);c=math.cos(a);s=math.sin(a)
    keys=((over,1.,0.),(-.5*over,c,s));targets=(t0,t1);protect=(1.,0.,0.)
    if angle==0:edit=(0.,(t0+t1)/2.,0.);rank=1
    else:edit=(0.,t0,(t1-c*t0)/s);rank=2
    aa=_dot(keys[0],keys[0]);bb=_dot(keys[1],keys[1]);ab=_dot(*keys);det=aa*bb-ab*ab
    a0=(bb*t0-ab*t1)/det;a1=(aa*t1-ab*t0)/det;free=tuple(a0*x+a1*y for x,y in zip(*keys))
    res=[_dot(edit,k)-t for k,t in zip(keys,targets)];norm=_norm(edit)
    displaced=[]
    for _ in range(120):
        z=[rng.gauss(0,1) for _ in range(3)];n=_norm(z)
        displaced.append(abs(_dot(edit,[j*noise/n for j in z])))
    # Independent normal-equation optimality on the protected subspace.
    normal=[sum(res[i]*keys[i][j] for i in range(2)) for j in (1,2)]
    sigma_min=math.sqrt(2)*math.sin(a/2);optimal=abs(t0-t1)/math.sqrt(2) if angle==0 else 0.
    return dict(comparison='Minimum protected least-squares edit, unconstrained exact update and perturbed query-key test.',metrics=dict(projection_rank=rank,smallest_projected_singular_value=sigma_min,protected_update=edit,protected_weight_norm=norm,target_residual_l2=_norm(res),protected_drift=abs(_dot(edit,protect)),unprotected_target_residual_l2=_norm([_dot(free,k)-t for k,t in zip(keys,targets)]),unprotected_protected_drift=abs(_dot(free,protect)),unprotected_weight_norm=_norm(free),noise_worst_case_output_bound=noise*norm,noise_sample_p95=_quantile(displaced,.95)),checks=dict(projected_normal_equation_residual=_norm(normal),closed_form_min_residual_abs=abs(_norm(res)-optimal),all_noise_samples_in_bound=max(displaced)<=noise*norm+1e-10),units='Feature coordinate, Euclidean update norm, and preactivation shift (log-margin units).',scope='Frozen local linear features with one exactly protected key and two edit targets. Angle zero deliberately creates aliasing.')


def _two_price(p,rng):
    x,alpha,prem,de,dl=(p[k] for k in ('margin','recovery','premium','equity_move','loss_move'))
    base=replace(Parameters(),premium=prem)
    def pricing(x,a):
        cell=RolloverCell(replace(base,recovery=a));loss=(cell.amortized+cell.terminal-cell.bond(x))/cell.face
        return (cell.equity(x)/cell.boundary,loss),cell
    def jac(z,h):
        x,a=z
        px,pa=pricing(x+h,a)[0],pricing(x,a+h)[0];mx,ma=pricing(x-h,a)[0],pricing(x,a-h)[0]
        return tuple(((px[i]-mx[i])/(2*h),(pa[i]-ma[i])/(2*h)) for i in (0,1))
    def solve(j,b):
        (a,c),(d,e)=j;det=a*e-c*d
        if abs(det)<1e-14:return None
        return (e*b[0]-c*b[1])/det,(a*b[1]-d*b[0])/det
    center,cell=pricing(x,alpha);j=jac((x,alpha),1e-5);j2=jac((x,alpha),5e-6)
    det=j[0][0]*j[1][1]-j[0][1]*j[1][0];frob=sum(v*v for row in j for v in row);smax=math.sqrt((frob+math.sqrt(max(0.,frob*frob-4*det*det)))/2);smin=abs(det)/smax
    target=(center[0]+de,center[1]+dl);z=(x,alpha);line_search_stalled=False
    for _ in range(10):
        val=pricing(*z)[0];gap=[t-v for t,v in zip(target,val)]
        if _norm(gap)<2e-12:break
        delta=solve(jac(z,1e-5),gap)
        if delta is None:line_search_stalled=True;break
        scale=1.;accepted=False
        for _ in range(16):
            trial=(z[0]+scale*delta[0],z[1]+scale*delta[1])
            if .002<=trial[0]<=1.2 and .05<=trial[1]<=.98:
                rem=[t-v for t,v in zip(target,pricing(*trial)[0])]
                if _norm(rem)<_norm(gap):z=trial;accepted=True;break
            scale*=.5
        if not accepted:line_search_stalled=True;break
    value,updated=pricing(*z)
    # Single-margin nonlinear control via independently minimizing the same two-output squared residual.
    lo,hi=.002,1.2
    def objective(xx):return _norm([a-b for a,b in zip(pricing(xx,alpha)[0],target)])
    for _ in range(58):
        l=(2*lo+hi)/3;r=(lo+2*hi)/3
        if objective(l)<objective(r):hi=r
        else:lo=l
    single=min(objective((lo+hi)/2),objective(x))
    residual=_norm([a-b for a,b in zip(value,target)])
    return dict(comparison='Two economic inputs (margin and recovery, endogenous boundary recomputed) versus a one-margin nonlinear fit to a proposed pair of normalized native prices.',metrics=dict(base_prices=center,target_prices=target,edited_prices=value,old_boundary=cell.boundary,new_boundary=updated.boundary,end_margin_recovery=z,jacobian_rows=j,determinant=det,min_singular_value=smin,max_singular_value=smax,two_input_residual_l2=residual,one_margin_search_residual_l2=single,line_search_stalled=line_search_stalled),checks=dict(jacobian_different_step_max_abs=max(abs(v-w) for a,b in zip(j,j2) for v,w in zip(a,b)),equity_closed_form_slope_abs=abs(j[0][0]-cell.equity_gradient(x)/cell.boundary),boundary_equity=abs(cell.equity(0.)),wall_right_slope_abs=abs(cell.equity_gradient(1e-8)/cell.boundary),two_input_target_attained=residual<1e-7),units='Equity normalized by endogenous boundary and debt shortfall normalized by face; recovery fraction and log-margin input.',scope='Fixed Table-I coupon/principal with recalculated endogenous boundary. Interior native prices; the credit shortfall need not separately satisfy smooth pasting. One-margin comparison is a bounded numerical search.')


def _photo(p,rng):
    control,which,conf,n=(p[k] for k in ('control','direction','confidence','draws'));path=Path(__file__).with_name('flickr_r10.json.gz');raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!='a4e8d0c61b3276cb596695b9f6679112b26b07b0ff98f312021095675d3ffc7b':raise ValueError('Flickr data digest failed')
    frozen=json.loads(gzip.decompress(raw));assert frozen['verification_sha256']=='7013dd1640e1d417f37758600975f71770cefe8815b9ff341d638368f0ea1521'
    roles=('it','ti','ia','ai','at','ta') if which=='all' else (which,);vectors=[];fmeans=[];cmeans=[]
    for s in (1543,1559,1571):
        for role in roles:
            def get(arm):
                row=base64.b64decode(frozen['arms'][f'{s}-{arm}']['r10_fifths'][role],validate=True)
                if len(row)!=1000 or max(row)>5:raise ValueError('uncalibrated photo payload')
                return row
            f,c=get('full'),get(control);fmeans.append(20*statistics.fmean(f));cmeans.append(20*statistics.fmean(c));vectors.append([20*(x-y) for x,y in zip(f,c)])
    effect=[statistics.fmean(z) for z in zip(*vectors)];m=statistics.fmean(effect)
    # Photos remain the independent resampling unit. No splitting directions or seeds within a photo.
    draws=[];index=range(len(effect))
    for _ in range(n):
        draws.append(math.fsum(effect[i] for i in rng.choices(index,k=len(effect)))/len(effect))
    alpha=(1-int(conf)/100)/2;true_se=statistics.stdev(effect)/math.sqrt(len(effect));flatten=[v for arr in vectors for v in arr]
    pseudo_se=statistics.stdev(flatten)/math.sqrt(len(flatten));ci=(_quantile(draws,alpha),_quantile(draws,1-alpha))
    return dict(comparison='Price-enabled measured retrieval arm against selected frozen control; photo-cluster paired interval versus treating seed/direction rows as independent.',metrics=dict(full_r10_percent=statistics.fmean(fmeans),control_r10_percent=statistics.fmean(cmeans),paired_difference_percentage_points=m,photo_paired_se_points=true_se,pseudo_independent_se_points=pseudo_se,paired_photo_bootstrap_interval_points=ci,photos=1000,trained_seeds=3,directions=len(roles),photo_advantage_fraction=sum(a>0 for a in effect)/len(effect),photo_disadvantage_fraction=sum(a<0 for a in effect)/len(effect)),checks=dict(independent_aggregation_abs=abs(m-(statistics.fmean(fmeans)-statistics.fmean(cmeans))),zero_in_interval=ci[0]<=0<=ci[1],asset_sha256=hashlib.sha256(raw).hexdigest(),original_seal_sha256=frozen['verification_sha256']),units='Recall-at-10 (%) and paired differences in percentage points across the same 1,000 held photos.',scope='Flickr8k 6,120 optimizer-seconds per seed and arm. Seeds fixed; exploring archived directions is post hoc. Intervals are unadjusted, conditional on selected direction, and exclude retraining variability.')


_FUNCTIONS={'moving_wall':_moving,'refractory_reset':_refractory,'two_censor':_censor,'protected_edit':_protected,'two_price':_two_price,'photo_retrieval':_photo}


def run_probe(kind,params=None,seed=0):
    if type(seed) is not int or not 0<=seed<=2**32-1:raise ValueError('seed must be a 32-bit nonnegative integer')
    validated=_params(kind,params);record=dict(kind=kind,params=validated,seed=seed)
    record.update(_FUNCTIONS[kind](validated,random.Random(seed)))
    # JSON round-trip prevents stray implementation types and nonfinite output from escaping.
    return json.loads(json.dumps(record,allow_nan=False,separators=(',',':')))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('kind',nargs='?',default='catalog');parser.add_argument('--params',default='{}');parser.add_argument('--seed',type=int,default=0)
    args=parser.parse_args();print(json.dumps(catalog() if args.kind=='catalog' else run_probe(args.kind,json.loads(args.params),args.seed),indent=2,allow_nan=False))
