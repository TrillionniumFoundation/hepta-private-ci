"""Rational strip refinement for the log-quote relay in graded.bound.

Every stage starts at exact rest. Only first-pulse derivative is propagated.
Measurement and receiver offsets, as well as the flip bit, are fixed when
differentiating. Suffix bounds concern pulse coordinates, after decoding.
"""
from fractions import Fraction as Q
from math import ceil, floor
from pathlib import Path
import json
import sys
from graded import bound as B
from implicit import tube as T


PIECES=16
TICKS=120
INITIAL=Q('2e-7')
GAIN=Q('8e-6')
DAMP=Q('.9996')


def decimal(x,lower=False,places=18):
    """Outward text for a nonnegative bound. All tests below use exact rationals."""
    assert x>=0
    scale=10**places
    n=(floor if lower else ceil)(x*scale)
    return f'{n//scale}.{n%scale:0{places}d}'


def weight_bounds(i,h):
    a,b=B.ANCHOR[i],B.ANCHOR[1-i]
    d,g=abs(B.SLOPE[i]),abs(B.SLOPE[1-i])
    dist=abs(b-a)
    assert 0<=h<dist/2 and min(d,g)>0
    ratio=h/(dist-h)
    weight=ratio**4
    gradient=4*ratio**3*dist/(dist-h)**2
    # Both undamped and damped affine heads obey the following common bounds.
    spread=abs(B.CENTER[i]-B.CENTER[1-i])+h/d+(dist+h)/g
    slope_change=weight*(1/d+1/g)+gradient*spread
    return weight*spread,slope_change


def band(i):
    c,a,d=B.CENTER[i],B.ANCHOR[i],B.SLOPE[i]
    x,r,_,_=B.propagate(c,Q(0),TICKS)
    h0=abs(x-a)+r+B.EPS
    err=h0/abs(d)+weight_bounds(i,h0)[0]+B.BIAS
    assert err<B.OFFSET
    half=B.R/PIECES
    right=c-B.R
    rows=[]
    largest=Q(0)
    for j in range(PIECES):
        mid=c+(2*j+1-PIECES)*half
        assert mid-half==right
        right=mid+half
        # Enclose the whole closed strip, not just its midpoint.
        x,r,v,w=B.propagate(mid,half,TICKS)
        h=abs(x-a)+r+B.EPS
        _,loss=weight_bounds(i,h)
        deviation=abs(v-d)+w
        jac=deviation/abs(d)+loss*(abs(v)+w)
        assert jac<GAIN
        # If the head slopes are multiplied by DAMP, the deviation from
        # DAMP is bounded by the same jac, since 0 < DAMP <= 1.
        largest=max(largest,jac)
        rows.append(dict(index=j,max_log_radius=decimal(h),
                         max_slope_deviation=decimal(deviation),
                         max_gain_deviation=decimal(jac)))
    assert right==c+B.R
    return dict(center=str(c),half_width=str(half),max_bias_total=decimal(err),
                max_gain_deviation=decimal(largest),strips=rows)


def radius(depth):
    hi=(1+GAIN)**depth
    return INITIAL*hi+B.OFFSET*(hi-1)/GAIN


def proof():
    if not __debug__:
        raise RuntimeError('Run without -O to enable certificate assertions')
    assert B.CENTER==(Q(0),Q('-.5')) and B.DEPTH==1024
    assert B.R==Q('4e-7') and B.OFFSET==Q('1.1e-10')
    assert B.EPS==Q('1e-13') and B.BIAS==Q('4e-11')
    assert 0<GAIN<DAMP<1 and INITIAL<B.R
    assert 2*B.R<abs(B.CENTER[1]-B.CENTER[0])
    assert min(B.CENTER)-B.R>Q('-.52') and max(B.CENTER)+B.R<Q('.52')
    table=T.certificate()['sha256']
    T.smooth()
    bands=[band(i) for i in range(2)]
    # Bias is uniform at each band center. The derivative applies on the
    # entire band by the mean value theorem and a contiguous strip cover.
    # Exact flips act by a signed isometry. Radii grow monotonically.
    lo=(1-GAIN)**B.DEPTH
    hi=(1+GAIN)**B.DEPTH
    final=radius(B.DEPTH)
    assert lo>Q('.99184') and hi<Q('1.00823') and final<Q('3.148e-7')<B.R
    damp_end=(DAMP+GAIN)*B.R+B.OFFSET
    assert damp_end<B.R
    # This is the last depth allowed by this particular conservative
    # derivative criterion, never a claim that a longer chain must fail.
    limit=1256
    assert (1-GAIN)**limit>Q('.99')>=(1-GAIN)**(limit+1)
    assert radius(limit)<B.R
    return dict(training_fp32_table=table,depth=B.DEPTH,delay=TICKS,strips_per_band=PIECES,
                log_quote_budget=str(B.EPS),bias_budget=str(B.BIAS),initial_radius=str(INITIAL),
                accepted_radius=str(B.R),local_gain_error=str(GAIN),local_bias_bound=str(B.OFFSET),
                gain_floor=decimal(lo,True),gain_ceiling=decimal(hi),end_radius=decimal(final),
                damp=str(DAMP),damp_max_gain=decimal(DAMP+GAIN),
                damp_next_radius=decimal(damp_end),depth_99_criterion=limit,
                radius_at_99_limit=decimal(radius(limit)),bands=bands)


if __name__=='__main__':
    report=proof()
    path=Path(__file__).with_suffix('.json')
    if '--write' in sys.argv:
        path.write_text(json.dumps(report,indent=2)+'\n')
    assert json.loads(path.read_text())==report
    print(json.dumps({k:v for k,v in report.items() if k!='bands'},sort_keys=True))
    print('band gain deviations',[v['max_gain_deviation'] for v in report['bands']])
