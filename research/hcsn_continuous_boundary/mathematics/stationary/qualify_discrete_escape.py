"""Outward tail bounds for actual centered FV / B3 / FIFO dynamics.

The proof covers every admitted wall velocity. Roundoff accumulation and
downstream task loss are separate questions. Decimal constants are exact.
"""
import hashlib
import json
from pathlib import Path
import mpmath as mp
import numpy as np

mp.mp.dps=80
mp.iv.dps=60
iv=mp.iv


def enc(x):
    return dict(interval=str(x),lower=float(x.a),upper=float(x.b))


def maximum(a,c,z,limit):
    """Complete maximization of exp(z*w)*(a-c*w), |w|<=limit."""
    assert c.a>0 and z.a>0 and (a-c*limit).a>0
    candidates=[(-limit,iv.exp(-z*limit)*(a+c*limit)),
                (limit,iv.exp(z*limit)*(a-c*limit))]
    critical=a/c-1/z
    if critical.a>-limit.b and critical.b<limit.a:
        candidates.append((critical,iv.exp(z*critical)*(a-c*critical)))
    elif not (critical.b<=-limit.a or critical.a>=limit.b):
        raise ArithmeticError('Critical enclosure straddles a box endpoint')
    upper=candidates[0][1].b
    for _,value in candidates[1:]:
        if value.b>upper:upper=value.b
    upper=iv.mpf(upper)
    return upper,dict(critical=enc(critical),candidates=[dict(w=enc(w),value=enc(v))
                     for w,v in candidates],maximum_upper=enc(upper))


def bounds(lam_text='15.8',length_text='2',steps=1000000,cells=1):
    lam=iv.mpf(lam_text);h=iv.mpf('.05');dt=iv.mpf('.0125')
    D=iv.mpf('.03125');mu=iv.mpf('-.5');speed=iv.mpf('.6')
    length=iv.mpf(length_text);reset=iv.mpf('.2');wall_low=iv.mpf('-.45')
    q=2*D*dt/h**2;t=lam*h;z=lam*dt
    ep=iv.exp(t);em=iv.exp(-t);sinh=(ep-em)/2;cosh=(ep+em)/2
    mid,md=maximum(1+dt*(2*D/h**2*(cosh-1)+mu/h*sinh),dt/h*sinh,z,speed)
    low,ld=maximum(1-q+dt*(D/h**2+mu/(2*h))*(ep-1),dt/(2*h)*(ep-1),z,speed)
    up,ud=maximum(1-q+dt*(D/h**2-mu/(2*h))*(em-1),-dt/(2*h)*(em-1),z,speed)
    minimum_rate=D/h**2-(abs(mu)+speed)/(2*h)
    maximum_exit=dt*(3*D/h**2+(abs(mu)+speed)/(2*h))
    admitted=bool(minimum_rate.a>0 and maximum_exit.b<1 and mid.b<1 and low.b<1 and up.b<1)
    factor=(1-up)/q;award=iv.exp(lam*(length-h/2))*factor
    # B3 has exact zero mean, variance h^2/3 and |reset error|<=2h.
    mgf=1+(iv.exp(2*t)-1-2*t)/12
    start=iv.exp(lam*(reset-wall_low))*mgf
    per_cycle=start/award;cycles=1+steps//8;total=per_cycle*cycles*cells
    needed=reset-wall_low+h/2+iv.ln(cycles*cells*mgf/(factor*iv.mpf('1e-6')))/lam
    return dict(lambda_value=lam_text,admitted=admitted,steps=steps,cells=cells,
        below_one_in_a_million=bool(total.b<iv.mpf("1e-6").a),
        wall_speed_box=['-.6','.6'],grid_spacing='.05',dt='.0125',delay='.1',
        q_absorption_probability=enc(q),minimum_transport_rate=enc(minimum_rate),maximum_exit_probability=enc(maximum_exit),interior=md,lower=ld,upper=ud,
        escape_award=enc(award),B3_mgf_bound=enc(mgf),reset_potential_bound=enc(start),
        per_excursion_escape_bound=enc(per_cycle),maximum_excursions=cycles,
        horizon_escape_bound=enc(total),length_needed_for_1e_minus6=enc(needed),
        next_grid_length=round(float(np.ceil(float(needed.b)/.05)*.05),10))


def b3(theta):
    return [(1-theta)**3/6,(4-6*theta**2+3*theta**3)/6,
            (1+3*theta+3*theta**2-3*theta**3)/6,theta**3/6]


def constant_wall_exact(boundary):
    """80-digit actual discrete exit harmonic function, not a diffusion limit."""
    h=mp.mpf('.05');D=mp.mpf('.03125');mu=mp.mpf('-.5');q=2*D/h**2
    plus=D/h**2+mu/(2*h);minus=D/h**2-mu/(2*h);n=40
    unscaled=[mp.mpf(1),1+q/plus]
    for _ in range(1,n-1):
        unscaled.append(((plus+minus)*unscaled[-1]-minus*unscaled[-2])/plus)
    scale=q/((minus+q)*unscaled[-1]-minus*unscaled[-2])
    harmonic=[scale*x for x in unscaled]
    position=(mp.mpf('.2')-mp.mpf(boundary))/h-mp.mpf('.5')
    integer=int(mp.floor(position));theta=position-integer
    probability=sum(w*harmonic[integer+k] for w,k in zip(b3(theta),[-1,0,1,2]))
    residual=[plus*(harmonic[1]-harmonic[0])-q*harmonic[0]]
    residual.extend(plus*(harmonic[i+1]-harmonic[i])+minus*(harmonic[i-1]-harmonic[i]) for i in range(1,n-1))
    residual.append(minus*(harmonic[-2]-harmonic[-1])+q*(1-harmonic[-1]))
    return dict(boundary=boundary,upper_exit_probability=mp.nstr(probability,70),
                maximum_generator_residual=mp.nstr(max(map(abs,residual)),20))


def main():
    rows=[bounds(cells=n) for n in [1,8]];rejected=bounds('16')
    extended=[bounds(length_text='2.3',cells=1),bounds(length_text='2.45',cells=8)]
    assert all(row['below_one_in_a_million'] for row in extended)
    assert all(row['admitted'] for row in rows) and not rejected['admitted']
    assert rows[0]['horizon_escape_bound']['upper']<.000093
    theta=np.linspace(0,1,4097);weights=np.array(b3(theta))
    displacement=np.array([-1,0,1,2])[:,None]-theta
    errors=dict(mass=float(abs(weights.sum(0)-1).max()),
        mean=float(abs((weights*displacement).sum(0)).max()),
        variance=float(abs((weights*displacement**2).sum(0)-1/3).max()))
    assert max(errors.values())<1e-14
    mgf=float((weights*np.exp(.79*displacement)).sum(0).max())
    assert mgf<rows[0]['B3_mgf_bound']['lower']
    reference=[constant_wall_exact(b) for b in ['-.45','-.348600274357','-.25','-.076219942534','-.05']]
    assert max(float(x['upper_exit_probability']) for x in reference)<rows[0]['per_excursion_escape_bound']['lower']
    # Independent explicit transition-matrix sanity check of the barrier.
    lam=15.8;h=.05;dt=.0125;D=.03125;mu=-.5;n=40;q=2*D*dt/h**2
    award=rows[0]['escape_award']['lower'];worst=-float('inf')
    for velocity in np.linspace(-.6,.6,301):
        plus=dt*(D/h**2+(mu-velocity)/(2*h));minus=dt*(D/h**2-(mu-velocity)/(2*h))
        transition=np.zeros((n+2,n+2))
        for i in range(n):
            if i:transition[i,i-1]=minus
            else:transition[i,n]=q
            if i<n-1:transition[i,i+1]=plus
            else:transition[i,n+1]=q
            transition[i,i]=1-transition[i].sum()
        transition[n,n]=transition[n+1,n+1]=1
        assert transition.min()>=0 and np.max(abs(transition.sum(1)-1))<1e-14
        for boundary in [-.45,-.25,-.05]:
            before=np.exp(lam*(boundary+(np.arange(n)+.5)*h+.45))
            after=np.r_[before*np.exp(lam*velocity*dt),0.,award]
            worst=max(worst,float(np.max((transition[:n]@after)/before-1)))
    assert worst<1e-12
    output=dict(schema='hcsn.actual-discrete-escape-bound.v1',
        scope='Exact arithmetic actual centered FV with half-cell killing, moving physical grid, B3 initial/reset deposition and full deterministic FIFO. Every bounded adapted wall path is covered. Roundoff and downstream task loss are not bounded here.',
        admitted_bounds=rows,extended_corridor_bounds=extended,rejected_continuous_exponent=rejected,
        independent_checks=dict(B3_moment_errors=errors,sampled_B3_mgf_max=mgf,
            constant_wall_exact_chain=reference,explicit_transition_max_relative_excess=worst,
            note='Sampled checks supplement the analytic global velocity maxima and B3 moment inequality.'),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (Path(__file__).parent/'DISCRETE_ESCAPE_RESULTS.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps(dict(admitted=rows[0]['admitted'],per_cycle=rows[0]['per_excursion_escape_bound'],
        one_million_steps=rows[0]['horizon_escape_bound'],length_single=rows[0]['next_grid_length'],
        length_eight=rows[1]['next_grid_length'],rejected_lambda16=rejected['interior']['maximum_upper'],
        independent_checks=output['independent_checks']),indent=2))


if __name__=='__main__':main()
