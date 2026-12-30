"""Analytic two-spectrum design study. Pure arithmetic, no HIA or dataset execution."""
from decimal import Decimal as D, localcontext, ROUND_CEILING, ROUND_HALF_EVEN
from fractions import Fraction as F
from hashlib import sha256,sha1
import argparse
import json
from pathlib import Path
from statistics import NormalDist

OID='2c06c586772b2a1a0834279170f54fbff8e30759'
Q20=1<<20
Q61=1<<61
Q48=1<<48
MOVE=54474800307
A=D('5513.84')
B=D('28451.94')
ALPHA=D('.05')


def need(ok,reason):
    if not ok:
        raise ArithmeticError(reason)


def fmt(x):
    return format(x,'.13g')


def gap(t):
    """Difference in Q20 units for the two ideal mixtures with the printed rates."""
    return D(2*MOVE*Q20)/Q48*((-A*t).exp()-(-B*t).exp())


def best(nominal,grid):
    k=int(nominal/grid)
    candidates=(k*grid,(k+1)*grid)
    return max(candidates,key=gap)


def counts(g,sigma=D(1)):
    """Known center, repeats with covariance <= sigma^2 I. Gaussian assumes iid."""
    if g<=0:
        return None
    z=D(str(NormalDist().inv_cdf(float(1-ALPHA))))
    def n(v):
        x=int(v.to_integral_value(rounding=ROUND_CEILING))
        need(D(x-1)<v<=D(x),'round up')
        return x
    q=4*sigma**2/g**2
    return dict(gaussian=n(z*z*q),moment_randomized=n((1/(2*ALPHA)-1)*q),
                moment_midpoint_sufficient=n((1/ALPHA-1)*q))


def q61_gap_from_features(t):
    # Independent Q61 rounding of features, not the upstream f64 exp path.
    vals=[int((Q61*(-r*t).exp()).to_integral_value(rounding=ROUND_HALF_EVEN))for r in (A,B)]
    diff=F(2*MOVE*(vals[0]-vals[1])*Q20,Q48*Q61)
    return vals,diff


def moment_checks():
    # Least-favorable scalar laws at zero and +/-c; the classifier uses the
    # sign expectation f=clip(2x/c,-1,1). No random draw is needed here.
    laws=points=0
    for m in (F(1,32),F(1,2),F(1),F(25),F(360,7)):
        for v in (F(0),F(1,24),F(1),F(9),F(2**20)):
            c=(m*m+v)/m
            w=m/c
            for sign in (-1,1):
                need(sign*c*w==sign*m and c*c*w-m*m==v,'moments')
                need((1-w)/2==v/(2*(m*m+v)),'error at zero')
                laws+=1
            for i in range(-128,129):
                x=F(i,32)*c
                f=max(F(-1),min(F(1),2*x/c))
                need(2*x/c-(x/c)**2<=f<=2*x/c+(x/c)**2,'quadratic certificate')
                points+=1
    return dict(checked_extreme_laws=laws,checked_scalar_inequalities=points)


def schedule_checks():
    # Enumerate small designs with a nuisance constant. The orthogonal gap
    # is maximized by nearly equal counts on the two extreme gap values.
    checked=0
    for n in range(1,13):
        top=0
        for i in range(n+1):
            for j in range(n+1-i):
                for k in range(n+1-i-j):
                    ell=n-i-j-k
                    v=n*(j+4*k+9*ell)-(j+2*k+3*ell)**2
                    top=max(top,v)
                    checked+=1
        need(top==9*((n*n)//4),'constant bias optimum')
    return checked


def jitter(t,e):
    """Bounds for nominal sample t with actual time in [t-e,t+e]."""
    lo,hi=t-e,t+e
    need(lo>0,'positive time')
    v=(hi/lo).ln()/(hi-lo)
    max_drift=Q20*((-v*lo).exp()-(-v*hi).exp())
    timestamped=min(gap(lo),gap(hi))
    guaranteed=(gap(lo)+gap(hi))/2-max_drift
    # Quantized single pass: exponent Q61 and final Q61 dot rounded nearest,
    # then one Q20 conversion. Does not include a floating exp implementation.
    toll=1+D(2*Q20)/Q61
    return dict(half_width=fmt(e),timestamped_min=fmt(timestamped),
                unknown_time_baseline_max_shift=fmt(max_drift),
                hidden_time_continuous_sufficient=fmt(max(D(0),guaranteed)),
                hidden_time_after_rounding_sufficient=fmt(max(D(0),guaranteed-toll)))


def run(cache):
    raw=(cache/OID).read_bytes()
    need(sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==OID,'document ID')
    claim=raw.decode('utf8').splitlines()[65]
    need(all(x in claim for x in ('5513.84','28451.94','54,474,800,307','3,597,381,494,131')),'source')
    peak=(B/A).ln()/(B-A)
    need(abs(B*(-B*peak).exp()-A*(-A*peak).exp())<D('1e-46'),'stationary gap')
    quant_toll=1+D(2*Q20)/Q61
    rows=[]
    for gs in ('0.000001','0.00001','0.0001','0.0005','0.001','0.002','0.01'):
        grid=D(gs)
        t=best(peak,grid)
        need(gap(t)>=max(gap(grid*k) for k in range(0,201)),'grid verification')
        vals,diff=q61_gap_from_features(t)
        exact=gap(t)
        floor=max(D(0),exact-quant_toll)
        rows.append(dict(grid=gs,chosen_time=fmt(t),ideal_gap_q20=fmt(exact),
            relative_to_best=fmt(exact/gap(peak)),rounded_q61_features=vals,
            same_q61_features=vals[0]==vals[1],
            gap_after_feature_rounding_q20=fmt(D(diff.numerator)/D(diff.denominator)),
            conservative_gap_after_all_rounds_q20=fmt(floor),
            repeats_before_rounding=counts(exact) if vals[0]!=vals[1] else None,sufficient_repeats_with_conservative_gap=counts(floor)))
    coarse=2*D(Q61)
    threshold=coarse.ln()/A
    need(rows[-1]['same_q61_features'] and threshold<D('0.01'),'coarse alias')
    jit=[jitter(peak,D(x)) for x in ('1e-10','1e-9','1e-8','2e-8','1e-7','1e-6','1e-5')]
    # At a fixed time with rates in nominal +/-0.005, the smaller
    # difference uses a+0.005 and b-0.005. This is a sensitivity assumption.
    eps=D('.005')
    robust=2*D(MOVE*Q20)/Q48*((-(A+eps)*peak).exp()-(-(B-eps)*peak).exp())
    return dict(schema=1,script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        source_oid=OID,model='nominal printed rates; two specified mass transfers only',
        rates=[str(A),str(B)],move_q48=MOVE,threshold_error=str(ALPHA),noise_sd_q20='1',
        peak_time=fmt(peak),peak_gap_q20=fmt(gap(peak)),gap_at_point001_q20=fmt(gap(D('.001'))),
        peak_relative_to_point001=fmt(gap(peak)/gap(D('.001'))),
        half_historical_gap_from_report=fmt(D(3597381494131)/(2*Q61)),
        sensitivity_peak_lower_if_rates_within_half_last_digit=fmt(robust),
        q61_both_zero_strictly_after=fmt(threshold),quantization_toll_q20=fmt(quant_toll),
        grids=rows,jitter=jit,moment_checks=moment_checks(),bias_schedules_checked=schedule_checks(),
        device=False,original_code_ran=False,new_task_measurement=False)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cache',type=Path)
    ap.add_argument('out',type=Path)
    a=ap.parse_args()
    with localcontext() as ctx:
        ctx.prec=56
        result=run(a.cache)
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    main()
