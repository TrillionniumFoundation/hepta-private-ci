#!/usr/bin/env python3
"""Prospective fixed-gap law checks; retain original results and failures."""
from __future__ import annotations
import argparse,hashlib,importlib,itertools,json,math,platform,resource,time,traceback,warnings
from pathlib import Path
import mpmath as mp
import numpy as np
import scipy

GEOMETRIES=[(-.2,-.6,.7,.9,.8),(.15,0.,.7,.9,.8),
            (.2,.9,.7,.9,.8),(.899,-.6,.3,.9,.05)]
production=None
joint_ce_vjp=None
log_hit_survival=None
LEDGER=dict(production_quadrature_points=0,reference_quadrature_points=0,sampled_states=0)
GRID_CACHE={}


def write(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def mp_original_log_density(n,u,parameters):
    v,mu,sigma,b,t=parameters
    y=b-u;x=y+n*b;variance=sigma*sigma*t
    normal=lambda z:mp.exp(-z*z/(2*variance))/mp.sqrt(2*mp.pi*variance)
    upper=mp.exp(2*mu*((n+1)*b-v)/(sigma*sigma))*normal(y+v-(n+2)*b-mu*t)
    if n==0 or y>=0:
        density=normal(x-v-mu*t)-upper
    else:
        lower=mp.exp(2*mu*(n*b-v)/(sigma*sigma))*normal(y+v-n*b-mu*t)
        density=lower-upper
    if density<=0:raise ArithmeticError('MP reflected density not positive')
    return mp.log(density)


def point_checks(report,guard):
    mp.mp.dps=90
    for physical,n,fraction in itertools.product(GEOMETRIES,(0,1,3),(1e-10,.3,.9,1.1,3.)):
        guard();u=physical[3]*fraction
        got=production.gap_log_density_score(n,u,*physical)
        params=list(map(mp.mpf,physical));uu=mp.mpf(u)
        truth=mp_original_log_density(n,uu,params)
        reference=[];errors=[];step_differences=[]
        for j in range(5):
            derivatives=[]
            for h in (mp.mpf('1e-18'),mp.mpf('1e-22')):
                plus=params.copy();minus=params.copy();plus[j]+=h;minus[j]-=h
                derivatives.append((mp_original_log_density(n,uu,plus)-
                                    mp_original_log_density(n,uu,minus))/(2*h))
            reference.append([str(x) for x in derivatives])
            errors.append([abs(float(got['score'][j])-float(x)) for x in derivatives])
            step_differences.append(float(abs(derivatives[0]-derivatives[1])))
        density_error=abs(float(got['log_density'])-float(truth))
        passed=(density_error<=5e-11*(1+abs(float(truth))) and
            all(e<=5e-10*(1+abs(float(ref))) for er,rr in zip(errors,reference) for e,ref in zip(er,rr)) and
            all(e<=1e-24*(1+abs(float(row[-1]))) for e,row in zip(step_differences,reference)))
        report['points'].append(dict(physical=physical,count=n,gap=u,
            log_density=float(got['log_density']),reference_log_density=str(truth),
            log_density_error=density_error,score=got['score'].tolist(),
            mp_derivatives=reference,errors=errors,mp_step_differences=step_differences,passed=bool(passed)))
        if not passed:report['failures'].append(dict(section='points',index=len(report['points'])-1))


def boundary_checks(report,guard):
    physical=(.15,.2,.7,.9,.8);v,mu,sigma,b,t=physical
    variance=sigma*sigma*t;a=b-v
    coefficient=2*a/variance*math.exp(-(a-mu*t)**2/(2*variance))/math.sqrt(2*math.pi*variance)
    limit=1/a-(a-mu*t)/variance
    for power in range(2,11):
        guard();u=10.**(-power);got=production.gap_log_density_score(0,u,*physical,diagnostics=True)
        report['boundary'].append(dict(gap=u,density_ratio=math.exp(float(got['log_density']))/(coefficient*u),
            naive_scaled_score=u*float(got['fixed_voltage_barrier_score']),
            gap_score=float(got['score'][3]),gap_score_limit=limit))
    roots,weights=np.polynomial.legendre.leggauss(64)
    for power in range(2,10):
        lower,upper=10.**(-power),10.**(-power+1)
        u=(upper+lower)/2+(upper-lower)*roots/2;w=weights*(upper-lower)/2
        got=production.gap_log_density_score(np.zeros(64,dtype=np.int64),u,*physical,diagnostics=True)
        density=np.exp(got['log_density'])
        naive=float(np.sum(w*density*got['fixed_voltage_barrier_score']**2))
        gap=float(np.sum(w*density*got['score'][:,3]**2))
        report['annuli'].append(dict(lower=lower,upper=upper,naive_second_moment=naive,
            gap_second_moment=gap,naive_ratio=naive/(coefficient*math.log(10))))
    last=report['boundary'][-1];annulus=report['annuli'][-1]
    passed=(abs(last['density_ratio']-1)<=1e-7 and abs(last['naive_scaled_score']-1)<=1e-7
        and abs(last['gap_score']-limit)<=1e-6*(1+abs(limit))
        and abs(annulus['naive_ratio']-1)<=1e-6
        and annulus['gap_second_moment']<.02*report['annuli'][-2]['gap_second_moment'])
    if not passed:report['failures'].append(dict(section='boundary'))


def gauss_grid(order,left,right):
    roots,weights=np.polynomial.legendre.leggauss(order)
    return (right+left)/2+(right-left)*roots/2,weights*(right-left)/2


def gap_grid(physical,order):
    key=(tuple(physical),order)
    if key not in GRID_CACHE:
        b=physical[3]
        u1,w1=gauss_grid(order,0.,b);u2,w2=gauss_grid(order,b,b+8.)
        u=np.concatenate((u1,u2))[None,:]
        weights=np.concatenate((w1,w2))[None,:]
        n=np.arange(25,dtype=np.int64)[:,None]
        got=production.gap_log_density_score(n,u,*physical)
        pw=np.exp(got['log_density'])*weights
        GRID_CACHE[key]=(n,u,pw,got['score'])
        LEDGER['production_quadrature_points']+=pw.size
    return GRID_CACHE[key]


def nonlinear_reward(n,voltage):
    first=.55*np.exp(-(voltage-.2)**2)
    second=.45*np.exp(-.1*(n-1)**2-.3*(voltage+.1)**2)
    return first+second,-2*(voltage-.2)*first-.6*(voltage+.1)*second


def gap_quadrature(physical,eta,order,r=.35,q=.4,nonlinear=False):
    n,u,pw,score=gap_grid(physical,order);voltage=physical[3]-u
    if nonlinear:reward,dv=nonlinear_reward(n,voltage)
    else:reward=r*n+q*voltage;dv=np.full_like(reward,q)
    payoff=np.zeros(reward.shape+(5,));payoff[...,3]=dv
    score_mean=np.sum(pw[...,None]*score,axis=(0,1));mass=float(np.sum(pw))
    if eta==0:
        value=float(np.sum(pw*reward))
        gradient=np.sum(pw[...,None]*(payoff+reward[...,None]*score),axis=(0,1))
        extra=[float(np.sum(pw*n)),float(np.sum(pw*voltage)),
               -.5*(float(np.sum(pw*reward**2))-value*value)]
    else:
        h=np.exp(-eta*reward);kr=-np.expm1(-eta*reward)/eta
        moment=float(np.sum(pw*h));value=-math.log(moment)/eta
        gradient=np.sum(pw[...,None]*(h[...,None]*payoff+kr[...,None]*score),axis=(0,1))/moment
        extra=[float(np.sum(pw*h*n)/moment),float(np.sum(pw*h*voltage)/moment),
               (float(np.sum(pw*h*reward)/moment)-value)/eta]
    return dict(value=value,gradient=gradient.tolist() if nonlinear else [*gradient.tolist(),*extra],
        mass=mass,score_mean=score_mean.tolist(),order=order)


def linear_checks(report,guard):
    for v,mu,r,q,eta in itertools.product((-.2,.2),(-.6,.9),(-.25,.35),(-.4,.4),(0.,.7,3.)):
        guard();physical=(v,mu,.7,.9,.8)
        grids=[gap_quadrature(physical,eta,order,r,q) for order in (128,256)]
        oracle=joint_ce_vjp(*physical,r,q,eta)
        reference=np.asarray(oracle['gradient'])
        error=np.abs(np.asarray(grids[-1]['gradient'])-reference)
        change=np.abs(np.asarray(grids[-1]['gradient'])-grids[0]['gradient'])
        limit=2e-8*(1+np.abs(reference))
        value_error=abs(grids[-1]['value']-oracle['value'])
        value_change=abs(grids[-1]['value']-grids[0]['value'])
        passed=(np.all(error<=limit) and np.all(change<=limit) and
                max(value_error,value_change)<=2e-8*(1+abs(oracle['value'])))
        report['linear'].append(dict(physical=physical,r=r,q=q,eta=eta,grids=grids,
            reference_value=oracle['value'],reference_gradient=reference.tolist(),
            reference_truncation_bound=oracle['abs_truncation_bound'],errors=error.tolist(),
            changes=change.tolist(),value_error=value_error,value_change=value_change,passed=bool(passed)))
        if not passed:report['failures'].append(dict(section='linear',index=len(report['linear'])-1))


def original_nonlinear_value(physical,eta,order=256):
    v,mu,sigma,b,t=physical;variance=sigma*sigma*t
    y1,w1=gauss_grid(order,-8.,0.);y2,w2=gauss_grid(order,0.,b)
    y=np.concatenate((y1,y2))[None,:];weights=np.concatenate((w1,w2))[None,:]
    n=np.arange(25)[:,None];x=y+n*b
    lognormal=-.5*math.log(2*math.pi*variance)-(x-v-mu*t)**2/(2*variance)
    negative=(n>0)&(y<0)
    image=np.where(negative,2*b*(y-(n+1)*b+v)/variance,
                   2*((n+1)*b-v)*(y-b)/variance)
    lower=np.where(negative,2*(n*b-v)*y/variance,0.)
    pw=np.exp(lognormal+lower+np.log(-np.expm1(image)))*weights
    reward,_=nonlinear_reward(n,y)
    LEDGER['reference_quadrature_points']+=pw.size
    return float(np.sum(pw*reward)) if eta==0 else -math.log(float(np.sum(pw*np.exp(-eta*reward))))/eta


def nonlinear_checks(report,guard):
    for mu,eta in itertools.product((-.6,.9),(0.,.7,3.)):
        guard();physical=(.15,mu,.7,.9,.8)
        grids=[gap_quadrature(physical,eta,order,nonlinear=True) for order in (128,256)]
        references=[]
        for h in (1e-4,5e-5):
            row=[]
            for j in range(5):
                plus=list(physical);minus=list(physical);plus[j]+=h;minus[j]-=h
                row.append((original_nonlinear_value(plus,eta)-original_nonlinear_value(minus,eta))/(2*h))
            references.append(row)
        errors=np.abs(np.asarray(references)-grids[-1]['gradient'])
        change=np.abs(np.asarray(grids[-1]['gradient'])-grids[0]['gradient'])
        passed=(np.all(errors<=2e-6*(1+np.abs(references))) and
                np.all(change<=2e-8*(1+np.abs(references[-1]))))
        report['nonlinear'].append(dict(physical=physical,eta=eta,grids=grids,
            references=references,errors=errors.tolist(),changes=change.tolist(),passed=bool(passed)))
        if not passed:report['failures'].append(dict(section='nonlinear',index=len(report['nonlinear'])-1))


def sample_checks(report,guard,output):
    samples=65536
    for index,physical in enumerate(GEOMETRIES[:3]):
        guard();seed=902501+index
        draw=production.draw_joint(samples,seed,*physical)
        density=production.gap_log_density_score(draw['count'],draw['gap'],*physical,diagnostics=True)
        score=density['score'];LEDGER['sampled_states']+=samples
        np.savez_compressed(output/f'joint_draws_{seed}.npz',**draw,score=score)
        v,mu,sigma,b,t=physical
        hits=[1.]+[math.exp(log_hit_survival(n*b-v,mu,sigma,t)[0]) for n in range(1,9)]
        probability=np.asarray([hits[n]-hits[n+1] for n in range(8)]+[hits[8]])
        observed=np.bincount(np.minimum(draw['count'],8),minlength=9)/samples
        count_allowance=6*np.sqrt(probability*(1-probability)/samples)+2/samples
        score_mean=np.mean(score,axis=0);score_se=np.std(score,axis=0,ddof=1)/math.sqrt(samples)
        passed=bool(np.all(np.abs(observed-probability)<=count_allowance) and
                    np.all(np.abs(score_mean)<=6*score_se+1e-4))
        report['sample_geometries'].append(dict(physical=physical,seed=seed,samples=samples,
            probability=probability.tolist(),observed=observed.tolist(),
            count_allowance=count_allowance.tolist(),score_mean=score_mean.tolist(),
            score_standard_error=score_se.tolist(),
            empirical_fixed_voltage_barrier_second_moment=float(np.mean(density['fixed_voltage_barrier_score']**2)),
            empirical_gap_barrier_second_moment=float(np.mean(score[:,3]**2)),passed=passed))
        if not passed:report['failures'].append(dict(section='sampling_moments',index=index))
        reward=.35*draw['count']+.4*(b-draw['gap'])
        payoff=np.zeros((samples,5));payoff[:,3]=.4
        for eta in (0.,.7,3.):
            guard()
            estimate=production.entropic_score_estimate(reward,payoff,score,eta)
            oracle=joint_ce_vjp(*physical,.35,.4,eta)
            reference=np.asarray(oracle['gradient'][:5])
            error=np.abs(estimate['gradient']-reference)
            allowance=6*estimate['standard_error']+3e-4
            passed=bool(np.all(error<=allowance))
            safe={key:value.tolist() if isinstance(value,np.ndarray) else value
                  for key,value in estimate.items()}
            report['sampling'].append(dict(physical=physical,seed=seed,eta=eta,estimate=safe,
                reference=reference.tolist(),errors=error.tolist(),allowance=allowance.tolist(),passed=passed))
            if not passed:report['failures'].append(dict(section='sampling_gradients',index=len(report['sampling'])-1))
        write(output/'partial.json',report)


def contract_checks(report,guard):
    p=(.15,.2,.7,.9,.8)
    cases=[
        ('float_count',lambda:production.gap_log_density_score(.0,.2,*p)),
        ('negative_count',lambda:production.gap_log_density_score(-1,.2,*p)),
        ('inexact_count',lambda:production.gap_log_density_score(2**52+1,.2,*p)),
        ('zero_gap',lambda:production.gap_log_density_score(0,0.,*p)),
        ('negative_gap',lambda:production.gap_log_density_score(0,-.1,*p)),
        ('barrier_kink',lambda:production.gap_log_density_score(1,.9,*p)),
        ('zero_barrier',lambda:production.gap_log_density_score(0,.2,-.1,.2,.7,0.,.8)),
        ('initial_at_barrier',lambda:production.gap_log_density_score(0,.2,.9,.2,.7,.9,.8)),
        ('zero_sigma',lambda:production.gap_log_density_score(0,.2,.15,.2,0.,.9,.8)),
        ('zero_time',lambda:production.gap_log_density_score(0,.2,.15,.2,.7,.9,0.)),
        ('zero_exponential',lambda:production.sample_from_base(0.,0.,*p)),
        ('single_sample',lambda:production.draw_joint(1,902501,*p)),
    ]
    for name,call in cases:
        guard();error=None
        try:call()
        except (ValueError,ArithmeticError) as exc:error=type(exc).__name__+': '+str(exc)
        report['contracts'].append(dict(name=name,rejected=error is not None,error=error))
        if error is None:report['failures'].append(dict(section='contract',name=name))
    reward=np.asarray([.1,.3,.8]);zero=np.zeros((3,5))
    estimate=production.entropic_score_estimate(reward,zero,zero,1e-12)
    difference=abs(estimate['value']-float(np.mean(reward)))
    report['tiny_eta']=dict(value=estimate['value'],risk_neutral=float(np.mean(reward)),
        absolute_difference=difference,allowance=1e-10,passed=difference<=1e-10)
    if difference>1e-10:report['failures'].append(dict(section='tiny_eta'))

    tiny_gap=production.gap_log_density_score(0,1e-310,*p)
    negative=production.sample_from_base(0.,1.,0.,-1e308,1.,1.1e-309,1.)
    positive=production.sample_from_base(0.,1.,0.,1.2e308,1.,1.6e308,1.)
    report['valid_range_contracts']=[
        dict(name='tiny_positive_gap_without_divergent_diagnostic',
            log_density=float(tiny_gap['log_density']),score=tiny_gap['score'].tolist(),
            passed=bool(np.all(np.isfinite(tiny_gap['score'])))),
        dict(name='negative_large_drift_scaled_bridge_root',
            maximum=float(negative['maximum']),count=int(negative['count']),
            passed=bool(abs(float(negative['maximum'])/5e-309-1)<1e-12 and int(negative['count'])==4)),
        dict(name='positive_large_drift_half_sum',
            maximum=float(positive['maximum']),count=int(positive['count']),
            passed=bool(abs(float(positive['maximum'])/1.2e308-1)<1e-15 and int(positive['count'])==0))]
    for row in report['valid_range_contracts']:
        if not row['passed']:report['failures'].append(dict(section='valid_range',name=row['name']))


def file_identity(path):
    data=path.read_bytes()
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
        git_blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest())


def main():
    global production,joint_ce_vjp,log_hit_survival
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--bindings',type=Path,required=True)
    parser.add_argument('--route',choices=['local_reference','rog_cpu','github_actions_reference'],required=True)
    args=parser.parse_args();here=Path(__file__).resolve().parent
    manifest=json.loads(args.bindings.read_text())
    required={'reset_gap_law.py','verify_reset_gap_law.py','RESET_GAP_TRAINING_ZH.md',
        'RESET_GAP_PROTOCOL.md','joint_renewal_vjp.py','frozen_count_law_vjp.py',
        'renewal_risk.py','renewal_reference.py'}
    if set(manifest['files'])!=required:raise ValueError('Exact frozen dependency set required')
    bindings={}
    for name,expected in manifest['files'].items():
        identity=file_identity(here/name)
        if identity['git_blob']!=expected:raise ValueError('Frozen source mismatch: '+name)
        bindings[name]=identity
    args.output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();cpu_started=time.process_time()
    report=dict(schema='hepta-fixed-gap-law-verification-v2',complete=False,
        source_bindings=bindings,bindings_identity=file_identity(args.bindings),
        route=args.route,points=[],boundary=[],annuli=[],linear=[],nonlinear=[],
        sample_geometries=[],sampling=[],contracts=[],valid_range_contracts=[],failures=[],
        environment=dict(python=platform.python_version(),numpy=np.__version__,
            scipy=scipy.__version__,mpmath=mp.__version__,platform=platform.platform()),
        scientific_limit_seconds=180,training_steps=0,neural_forward_calls=0,
        floating_point_enclosure=False)
    def guard():
        if time.perf_counter()-started>180:raise TimeoutError('Scientific wall limit exhausted')
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter('always')
        try:
            production=importlib.import_module('reset_gap_law')
            joint_ce_vjp=importlib.import_module('joint_renewal_vjp').joint_ce_vjp
            log_hit_survival=importlib.import_module('renewal_risk').log_hit_survival
            for routine in (point_checks,boundary_checks,linear_checks,nonlinear_checks):
                routine(report,guard);write(args.output/'partial.json',report)
            sample_checks(report,guard,args.output)
            contract_checks(report,guard)
            expected_counts={'points':60,'boundary':9,'annuli':8,'linear':48,
                'nonlinear':6,'sample_geometries':3,'sampling':9,'contracts':12,'valid_range_contracts':3}
            for section,count in expected_counts.items():
                if len(report[section])!=count:raise AssertionError('Missing cells: '+section)
            report['complete']=not report['failures']
        except Exception as exc:
            report['error']=type(exc).__name__+': '+str(exc)
            report['traceback']=traceback.format_exc()
    report['warnings']=[str(x.message) for x in observed]
    report['ledger']=LEDGER
    report['elapsed_seconds']=time.perf_counter()-started
    report['process_cpu_seconds']=time.process_time()-cpu_started
    report['max_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    write(args.output/'analysis.json',report)
    summary={k:report[k] for k in ('schema','complete','source_bindings','route','environment',
        'failures','warnings','ledger','elapsed_seconds','process_cpu_seconds','max_rss_bytes')}
    summary.update(error=report.get('error'),counts={k:len(report[k]) for k in
        ('points','boundary','annuli','linear','nonlinear','sample_geometries','sampling','contracts','valid_range_contracts')},
        max_point_score_error=max((e for row in report['points'] for pair in row['errors'] for e in pair),default=None),
        max_linear_gradient_error=max((e for row in report['linear'] for e in row['errors']),default=None),
        max_nonlinear_gradient_error=max((e for row in report['nonlinear'] for pair in row['errors'] for e in pair),default=None),
        boundary_last=report['boundary'][-1] if report['boundary'] else None,
        annulus_last=report['annuli'][-1] if report['annuli'] else None,
        tiny_eta=report.get('tiny_eta'),valid_range_contracts=report['valid_range_contracts'],training_steps=0,neural_forward_calls=0,
        floating_point_enclosure=False)
    write(args.output/'summary.json',summary)
    files=[dict(path=p.name,**file_identity(p)) for p in sorted(args.output.iterdir()) if p.is_file()]
    write(args.output/'artifact-manifest.json',dict(schema='hepta-artifact-manifest-v1',
        request_id='ndu-reset-gap-law-20261215-v2',files=files))
    print(json.dumps(summary))
    return 0 if report['complete'] else 1


if __name__=='__main__':
    raise SystemExit(main())
