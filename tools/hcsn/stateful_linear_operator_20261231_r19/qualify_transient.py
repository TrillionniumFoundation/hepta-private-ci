"""Independent finite-panel qualification of the R19 full-state reference."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import warnings
import mpmath as mp
import scipy
from scipy.integrate import quad, IntegrationWarning
from transient_reference import ConstantClockModel, TransientLaw, passage_cdf, passage_density

HERE = Path(__file__).resolve().parent
mp.mp.dps = 100


def precise_cdf(model, d, t):
    m,nu = mp.mpf(model.beta)/mp.mpf(model.scale),mp.mpf(model.diffusion)/mp.mpf(model.scale)
    d,t = map(mp.mpf,(d,t))
    if t <= 0:
        return 0.0
    phi = lambda z: mp.erfc(-z/mp.sqrt(2))/2
    return float(phi((m*t-d)/mp.sqrt(2*nu*t))+mp.exp(m*d/nu)*phi((-m*t-d)/mp.sqrt(2*nu*t)))


def precise_density(model, x, t, y, number):
    m,nu = mp.mpf(model.beta)/mp.mpf(model.scale),mp.mpf(model.diffusion)/mp.mpf(model.scale)
    a,x,t,y = map(mp.mpf,(model.reset,x,t,y))
    if number == 0:
        return float((mp.exp(-(y-x+m*t)**2/(4*nu*t))
            -mp.exp(m*x/nu-(y+x+m*t)**2/(4*nu*t)))/mp.sqrt(4*mp.pi*nu*t))
    t -= number*mp.mpf(model.refractory)
    if t <= 0:
        return 0.0
    d = x+(number-1)*a
    return float(mp.exp(m*(d+a-y)/(2*nu)-m*m*t/(4*nu))/mp.sqrt(4*mp.pi*nu*t)
        *(mp.exp(-(d+abs(a-y))**2/(4*nu*t))-mp.exp(-(d+a+y)**2/(4*nu*t))))


def integrate(fn, left, right, points=()):
    interior = sorted({float(x) for x in points if left < x < right})
    interior = [x for x in interior if x-left > 8*math.ulp(left)
                and (math.isinf(right) or right-x > 8*math.ulp(right))]
    cuts = [left]+interior+[right]
    return math.fsum(quad(fn,a,b,epsabs=2e-12,epsrel=2e-11,limit=200)[0]
                     for a,b in zip(cuts[:-1],cuts[1:]))


def independent_convolution(model, d, remaining, target):
    m,nu,a = model.beta/model.scale,model.diffusion/model.scale,model.reset
    def integrand(u):
        v = remaining-u
        if u <= 0 or v <= 0:
            return 0.0
        first = d*math.exp(-(d-m*u)**2/(4*nu*u))/math.sqrt(4*math.pi*nu*u**3)
        killed = (math.exp(-(target-a+m*v)**2/(4*nu*v))
                  -math.exp(m*a/nu-(target+a+m*v)**2/(4*nu*v)))/math.sqrt(4*math.pi*nu*v)
        return first*killed
    return integrate(integrand,0,remaining,[remaining/4,remaining/2,3*remaining/4])


def run(protocol, rows):
    models = [ConstantClockModel(**m) for m in protocol['models']]
    def check(group, error, limit, **details):
        row = dict(group=group,error=float(error),limit=float(limit),passed=bool(error <= limit),**details)
        rows.append(row)
        if not row['passed']:
            raise AssertionError(row)
    lim = protocol['limits']
    for im,model in enumerate(models):
        h,a,nu = model.refractory,model.reset,model.variance_rate
        for x in protocol['sources']:
            for multiple in protocol['horizon_multipliers']:
                t = multiple*h
                law = TransientLaw(model,'active',x,t)
                check('cdf',abs(passage_cdf(model,x,t)-precise_cdf(model,x,t)),lim['cdf_abs'],model=im,x=x,t=t)
                check('mass_identity',abs(law.active_mass()+law.age_mass()-1),lim['mass_abs'],model=im,x=x,t=t)
                active = integrate(law.active_density,0,math.inf,[a,x,2*a])
                age = integrate(law.age_density,0,h,[t-n*h for n in range(law.terms)])
                check('integrated_mass',max(abs(active-law.active_mass()),abs(age-law.age_mass())),lim['mass_abs'],model=im,x=x,t=t)
                for ym in protocol['target_multipliers']:
                    y = ym*a
                    for n in range(law.terms):
                        expected = precise_density(model,x,t,y,n)
                        value = law.reset_density(n,y)
                        check('density_high_precision',abs(value-expected)/(1+abs(expected)),lim['density_scaled'],model=im,x=x,t=t,y=y,n=n)
                        if value < 0:
                            raise AssertionError('negative density')
                if multiple == 2.5:
                    for y in (a/2,a,2*a):
                        expected = independent_convolution(model,x,t-h,y)
                        check('renewal_convolution',abs(law.reset_density(1,y)-expected),lim['convolution_abs'],model=im,x=x,y=y)
                    eps = 1e-5
                    derivative = (2*law.active_density(eps)-law.active_density(2*eps)/2)/eps
                    flux = law.age_density(0)
                    check('boundary_flux',abs(nu*derivative-flux)/(1+flux),lim['flux_scaled'],model=im,x=x)
                    p = lambda y: law.reset_density(1,y)
                    jump = (-6*p(a)+4*p(a+eps)+4*p(a-eps)-p(a+2*eps)-p(a-2*eps))/(2*eps)
                    target = -passage_density(model,x,t-h)/nu
                    check('reset_derivative_jump',abs(jump-target)/(1+abs(target)),lim['jump_scaled'],model=im,x=x)
    for case in protocol['cdf_extremes']:
        model = ConstantClockModel(case['beta'],case['diffusion'],1.0,0.5,0.25)
        value = passage_cdf(model,case['distance'],case['time'])
        check('cdf_extreme',abs(value-precise_cdf(model,case['distance'],case['time'])),lim['cdf_abs'],parameters=case,value=value)
    model = models[0]
    for t,expected in [(0.0,('refractory',0.0625)),(0.125,('refractory',0.1875)),(0.1875,('active',0.5))]:
        law = TransientLaw(model,'refractory',0.0625,t)
        check('age_atom',float(law.atoms != [{'kind':expected[0],'coordinate':expected[1],'mass':1.0}]),0,t=t)
        check('atom_count',law.count_moments()['mean'],0,t=t)
    law = TransientLaw(model,'refractory',0.0625,0.5)
    fresh = TransientLaw(model,'active',0.5,0.3125)
    check('post_age_exit',abs(law.active_mass()-fresh.active_mass()),0)
    large = TransientLaw(model,'active',100000.0,0.5)
    center,sigma = large.x-model.drift*0.5,math.sqrt(2*model.variance_rate*0.5)
    mass = integrate(lambda z: large.active_density(center+sigma*z)*sigma,-12,12)
    check('large_distance_mass',abs(mass-large.active_mass()),lim['mass_abs'],x=large.x)
    params = protocol['semigroup']
    x,t,s = (params[k] for k in ('source','first','second'))
    first,direct = TransientLaw(model,'active',x,t),TransientLaw(model,'active',x,t+s)
    h = model.refractory
    for name,readout in [('active',lambda law: law.active_mass()),('young_age',lambda law: law.age_mass(0,h/2))]:
        active = integrate(lambda y: first.active_density(y)*readout(TransientLaw(model,'active',y,s)),0,math.inf,[model.reset,x])
        age = integrate(lambda z: first.age_density(z)*readout(TransientLaw(model,'refractory',z,s)),0,h,[h-s,h/2-s])
        expected = readout(direct)
        check('semigroup',abs(active+age-expected),lim['semigroup_abs'],readout=name,direct=expected,composed=active+age)
        if name == 'active':
            wrong = active+first.age_mass()*readout(TransientLaw(model,'active',model.reset,s))
            check('negative_control_age',float(abs(wrong-expected) <= 1e-4),0,difference=wrong-expected)
    mean_value = TransientLaw(model,'active',0.6,0.5).count_moments()['mean']
    mixture = sum(TransientLaw(model,'active',x,0.5).count_moments()['mean']/2 for x in (0.4,0.8))
    check('negative_control_mean',float(abs(mean_value-mixture) <= 1e-5),0,difference=mean_value-mixture)
    unscaled = ConstantClockModel(model.beta,model.diffusion,1.0,model.reset,h)
    wrong = TransientLaw(unscaled,'active',0.4,0.5).active_mass()
    check('negative_control_clock',float(abs(wrong-direct.active_mass()) <= 1e-4),0,difference=wrong-direct.active_mass())
    sys.path.insert(0,str(HERE.parent/'stateful_resolvent_20261231_r18'))
    from resolvent_reference import PhysicalModel, PositiveResolvent
    params = protocol['resolvent']
    q,x,extent = (params[k] for k in ('q','source','discount_extent'))
    op = PositiveResolvent(PhysicalModel(model.beta,model.diffusion,1.0,model.scale,0.0,model.reset,h),q)
    end = extent/q
    value = integrate(lambda t: math.exp(-q*t)*TransientLaw(model,'active',x,t).active_mass(),0,end,[n*h for n in range(1,math.ceil(end/h))])
    expected = op.apply_active(x,lambda y:1.0,lambda z:0.0)
    check('resolvent',abs(value-expected),lim['resolvent_abs'],actual=value,expected=expected,omitted_time_tail_bound=math.exp(-extent)/q)
    bad = [lambda:ConstantClockModel(True,1,1,1,1),lambda:ConstantClockModel(1,0,1,1,1),
        lambda:ConstantClockModel(1,1,float('nan'),1,1),lambda:TransientLaw(model,'active',0,1),
        lambda:TransientLaw(model,'refractory',h,1),lambda:TransientLaw(model,'active',1,-1),
        lambda:TransientLaw(model,'active',1,1024),lambda:TransientLaw(model,'unknown',1,1),
        lambda:direct.age_density(h),lambda:direct.active_density(-1),lambda:direct.count_tail(True),
        lambda:direct.age_mass(0,h+1),lambda:TransientLaw(model,'active',1,1,max_terms=False),
        lambda:ConstantClockModel(-1e-162,5e-324,1,0.5,0.25),
        lambda:TransientLaw(ConstantClockModel(1,.5,1,.5,1),'refractory',
            math.nextafter(1,0),(1-math.nextafter(1,0))*0.75)]
    for i,fn in enumerate(bad):
        try:
            fn()
        except (ValueError,ArithmeticError):
            check('input_rejection',0,0,index=i)
        else:
            check('input_rejection',1,0,index=i)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    protocol_path = HERE/'TRANSIENT_PROTOCOL.json'
    sources = [Path(__file__),HERE/'transient_reference.py',protocol_path,
        HERE/'EXACT_TRANSIENT_KERNEL_ZH.md',HERE.parent/'stateful_resolvent_20261231_r18/resolvent_reference.py']
    hashes = lambda:{str(p.relative_to(HERE.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    result = dict(schema='hepta.r19.transient-reference-result.v1',status='running',
        python=platform.python_version(),scipy=scipy.__version__,mpmath=mp.__version__,
        protocol=json.loads(protocol_path.read_text()),source_hashes_before=hashes(),checks=[])
    start,cpu = time.perf_counter(),time.process_time()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',IntegrationWarning)
            run(result['protocol'],result['checks'])
        result['status'] = 'passed'
    except Exception as error:
        result['status'],result['error'] = 'failed',repr(error)
        raise
    finally:
        result['source_hashes_after'] = hashes()
        if result['source_hashes_after'] != result['source_hashes_before']:
            result['status'] = 'failed_source_change'
        result.update(wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu)
        result['groups'] = {g:dict(checks=len(a:=[x for x in result['checks'] if x['group']==g]),max_error=max(x['error'] for x in a)) for g in sorted({x['group'] for x in result['checks']})}
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open('x') as stream:
            json.dump(result,stream,ensure_ascii=False,indent=2);stream.write('\n')
        print(json.dumps({k:result[k] for k in ('status','wall_seconds','cpu_seconds','groups')},ensure_ascii=False))
    if result['status'] != 'passed':
        raise RuntimeError(result['status'])


if __name__ == '__main__':
    main()
