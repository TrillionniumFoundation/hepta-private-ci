"""Unknown first-read tick: minimax ambiguity, derivative obstruction and a shifted code."""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations
import json
from math import ceil, floor
from pathlib import Path
import sys

from graded import bound as B
from implicit import tube as T

TIMES = (119,120,121)
LATE = TIMES+(122,)
SHIFT = Q("1e-4")
PIECES = 16
GAIN = Q("8e-6")
INITIAL = Q("2e-7")
INNER = (Q("1.6e-7"),Q("9e-10"))
OUTER = (Q("2e-7"),Q("2e-9"))


def outward(value, up, digits=18):
    den = 10**digits
    n = (ceil if up else floor)(value*den)
    return ("-" if n<0 else "")+f"{abs(n)//den}.{abs(n)%den:0{digits}d}"


@lru_cache(None)
def trace(center,width):
    cur=(Q(0),T.R0,[])
    tangent=(Q(0),Q(0),[])
    out={}
    for j in range(1,123):
        u,du,w = (center,1,width) if j==1 else (0,0,0)
        cur,tangent=B.tick(cur,tangent,u,du,w)
        if j in LATE:
            out[j]=(cur[0],B.radius(cur[2]),tangent[0],B.radius(tangent[2]))
    return out


def ranges(center):
    return {j:(abs(v)-w,abs(v)+w) for j,(x,r,v,w) in trace(center,B.R).items()}


def ambiguity():
    eps=B.EPS
    low,high=map(ranges,B.CENTER)
    # Every high first read identifies the band and the tick, even with error.
    intervals=[]
    for c in B.CENTER:
        for j,(x,r,v,w) in trace(c,B.R).items():
            if c:
                assert v>w and x-r-eps>Q(".03")
                intervals.append((x-r-eps,x+r+eps))
            else:
                assert -v>w and abs(x)+r+eps<Q("2e-7")
    assert all(a[0]>b[1] for a,b in zip(intervals,intervals[1:]))
    assert all(low[t][1]<low[t+1][0] for t in TIMES)
    m,M=low[119][0],low[121][1]
    assert 0<m<M
    # True 119-tick and 121-tick observations coincide at two *different*
    # nonzero inputs. These are bounds for the second input, not an assertion
    # that either rounded endpoint is itself an exact solution.
    single=[]
    for r in (INITIAL,B.R):
        v_min=r*low[119][0]/low[121][1]
        v_max=r*low[119][1]/low[121][0]
        assert 0<v_min<v_max<r
        lb=(r-v_max)/2
        # For a positive-sign pulse, feasible magnitudes are bracketed by
        # (|y|-eps)/M and min(r,(|y|+eps)/m). Near zero use 2eps/m as radius.
        ub=max((r*(1-m/M)+2*eps/M)/2,2*eps/m)
        assert lb>B.OFFSET and lb<ub
        single.append(dict(first_pulse=str(r),
                           matching_second_interval=[outward(v_min,False),outward(v_max,True)],
                           minimax_lower=outward(lb,False),minimax_upper=outward(ub,True)))
    # Two consecutive samples: solve the secant equations in the low band.
    # Minimax upper bound is half the largest possible feasible set diameter.
    low_upper=eps/min(low[t+1][0] for t in TIMES)
    pairs=[]
    for i,j in combinations(TIMES,2):
        det=low[i+1][0]*low[j][0]-low[i][1]*low[j+1][1]
        assert det>0
        inverse=(low[j][1]-low[i][0]+low[j+1][1]-low[i+1][0])/det
        low_upper=max(low_upper,eps*inverse)
        pairs.append(dict(times=[i,j],abs_det_floor=outward(det,False),
                          minimax_upper=outward(eps*inverse,True)))
    # High band: the first log read separates ticks, slope is nonzero.
    # A symmetric pair about -.5 at time 121 can share both noisy observations.
    high_lower=eps/max(high[121][1],high[122][1])
    high_upper=eps/min(high[t][0] for t in TIMES)
    assert 0<low_upper<high_lower<=high_upper<INITIAL
    assert high_upper+B.BIAS<B.OFFSET
    return dict(single=single,low_derivative_magnitudes={
        str(i):[outward(a,False),outward(b,True)] for i,(a,b) in low.items()},
        pairs=pairs,two_low_upper=outward(low_upper,True),
        two_global_lower=outward(high_lower,False),two_global_upper=outward(high_upper,True))


def obstruction():
    # J is the row-scaled generator at rest. The linearized step is Cayley(J).
    detj=4*T.A*T.B*T.C1
    trj=-2*T.A*(T.C1+T.R1)-2*T.B
    den=1-trj/2+detj/4
    tr=(2-detj/2)/den
    det=(1+trj/2+detj/4)/den
    eta=(1-tr+det)/(1+tr+det)
    assert tr>0 and det>0 and eta==detj/4
    assert min(abs(x-tr*y+det*z) for x in (-1,1) for y in (-1,1)
               for z in (-1,1))==1-tr+det
    ratio=(1+eta)/(1-eta)
    assert eta>Q(".00152") and ratio**B.DEPTH>Q("22.56")
    return dict(cayley_trace=outward(tr,False),cayley_det=outward(det,False),
                minimum_worst_gain_error=outward(eta,False),
                single_stage_spread_floor=outward(ratio,False),
                depth_spread_floor=outward(ratio**B.DEPTH,False))


def separation_threshold():
    # Compare adjacent first-read images of [c-R,c+R] for 0 <= c <= SHIFT.
    # g_t(c) = F_t(c+R) - F_{t+1}(c-R). Strict growth follows on each half.
    for mid in (SHIFT/4,3*SHIFT/4):
        rows=trace(mid,SHIFT/4+B.R)
        for t in TIMES:
            assert rows[t][2]+rows[t][3]<0
        for t in TIMES[:-1]:
            assert rows[t][2]-rows[t][3]>rows[t+1][2]+rows[t+1][3]
    def gap(c,t):
        x,r,*_=trace(c+B.R,Q(0))[t]
        y,q,*_=trace(c-B.R,Q(0))[t+1]
        return x-y-r-q,x-y+r+q
    # At c=0 the intervals overlap. Their order follows from F_t(0)=0
    # and the corresponding derivative ordering at positive pulse amplitudes.
    lo,hi=Q("5.0290e-5"),Q("5.0291e-5")
    assert gap(lo,120)[1]<0
    assert min(gap(hi,t)[0] for t in TIMES[:-1])>2*B.EPS
    return dict(necessary_strict=str(lo),sufficient=str(hi),
                separation_120_121_lower=outward(gap(hi,120)[0],False))


def shifted():
    # The new low pulse still maps strictly into the quiet ellipse after step one.
    quiet=T.push((Q(0),T.R0,[]),SHIFT,B.R)
    quiet_norm=2*(abs(quiet[0])+B.radius(quiet[2]))+6*(
        abs(quiet[1]-T.R0)+B.radius(quiet[2],0,1))
    assert quiet_norm<T.REST_S
    assert -Q(".52")<B.CENTER[1]-B.R<B.CENTER[1]+B.R<-Q(".48")
    models=[]
    report=[]
    for i,c in enumerate((SHIFT,B.CENTER[1])):
        nominal=trace(c,Q(0))
        half=B.R/PIECES
        strips=[trace(c+(2*j+1-PIECES)*half,half) for j in range(PIECES)]
        assert c+(1-PIECES)*half-half==c-B.R
        assert c+(PIECES-1)*half+half==c+B.R
        for t in TIMES:
            x,r,v,_=nominal[t]
            assert abs(v)>0
            bias=B.BIAS+(r+B.EPS)/abs(v)
            jac=max((abs(a[t][2]-v)+a[t][3])/abs(v) for a in strips)
            extent=max(abs(a[t][0]-x)+a[t][1]+B.EPS for a in strips)
            assert bias<B.OFFSET and jac<GAIN
            assert extent<INNER[i]<OUTER[i]
            # No overlap, even in the C1 cutoff collars.
            assert all(abs(x-b)>OUTER[i]+OUTER[k] for k,b,_ in models)
            assert OUTER[i]/abs(v)<Q("2e-6")
            models.append((i,x,v))
            report.append(dict(band=i,tick=t,anchor=str(x),slope=str(v),
                               input_half_span=outward(extent,True),
                               gain_error=outward(jac,True),total_bias=outward(bias,True)))
    low=(1-GAIN)**B.DEPTH
    high=(1+GAIN)**B.DEPTH
    final=high*INITIAL+B.OFFSET*(high-1)/GAIN
    assert final<B.R and low>Q(".99184") and high<Q("1.00823")
    return dict(low_center=str(SHIFT),low_quiet_norm=outward(quiet_norm,True),
                strips_per_band=PIECES,windows=report,depth=B.DEPTH,
                end_radius=outward(final,True),suffix_min=outward(low,False),
                suffix_max=outward(high,True)),models


def decode(y,models):
    """Value and derivative of one C1 function. No pulse class or tick argument."""
    total,grad=SHIFT,Q(0)
    for i,x,v in models:
        delta=y-x
        h=abs(delta)
        if h>=OUTER[i]:
            continue
        w,dw=Q(1),Q(0)
        if h>INNER[i]:
            gap=OUTER[i]-INNER[i]
            z=(OUTER[i]-h)/gap
            w=z*z*(3-2*z)
            dw=6*z*(1-z)/gap*(-1 if delta>0 else 1)
        local=(B.CENTER[1]-SHIFT if i else 0)+delta/v
        total+=w*local
        grad+=w/v+dw*local
    return total,grad


def replay(models):
    """Independent Decimal replay with per-stage timing jitter and fixed endpoint errors."""
    import decimal
    import random
    from implicit.cell import TABLE
    D=decimal.Decimal
    def d(x):
        return D(x.numerator)/D(x.denominator)

    with decimal.localcontext() as ctx:
        ctx.prec=42
        table=[tuple(D.from_float(float(x)) for x in row) for row in TABLE]
        a,mu,nu,h0=map(d,(T.A,T.MU,T.NU,T.R0))
        def observe(s):
            t=(s+D("8.05"))*256
            i=int(t)
            x=t-i
            k,b,c,z,r,f,g,w=table[i]
            k+=x*(b+x*(c+x*z))
            return (s*k,D("1.5")*(r+x*(f+x*(g+x*w))),
                    k+s*256*(b+x*(2*c+3*x*z)),384*(f+x*(2*g+3*x*w)))
        def local(pulse,tick):
            s,h,p,q=D(0),h0,D(0),D(0)
            for j in range(tick):
                u=pulse if j==0 else 0
                m=s
                for _ in range(14):
                    c,r,dc,dr=observe(m)
                    den=1+a*dc+mu*dr
                    residual=m-s+a*(c-u)+mu*(r-h)
                    if abs(residual)<D("1e-36"):
                        break
                    m-=residual/den
                else:
                    raise ArithmeticError("Decimal Newton residual")
                tangent=(p+mu*q+(a if not j else 0))/den
                p,q=2*tangent-p,(1-nu)*q+nu*dr*tangent
                s,h=2*m-s,(1-nu)*h+nu*r
            return s,p
        # Use exactly the certified C1 head, with the tick hidden.
        def chain(offset):
            rng=random.Random(854322)
            p=d(SHIFT)+D("1.8e-7")+offset
            mode=0
            extreme=D(0)
            flips=0
            grads=[]
            ticks=[0,0,0]
            for _ in range(B.DEPTH):
                tick=rng.choice(TIMES)
                ticks[tick-119]+=1
                s,g=local(p,tick)
                observed=Q(s)+rng.choice((-1,1))*B.EPS
                value,diff=decode(observed,models)
                flip=rng.randrange(2)
                if flip:
                    value=SHIFT+B.CENTER[1]-value
                    diff=-diff
                p=d(value+rng.choice((-1,1))*B.BIAS)
                grads.append(g*d(diff))
                flips+=flip
                mode^=flip
                extreme=max(extreme,abs(p-d(B.CENTER[1] if mode else SHIFT)))
            acc=D(1)
            lo=hi=D(1)
            for jac in grads[::-1]:
                acc*=jac
                lo,hi=min(lo,abs(acc)),max(hi,abs(acc))
            assert extreme<d(B.R) and lo>D(".99184") and hi<D("1.00823")
            return p,acc,lo,hi,extreme,ticks,flips
        answer,grad,lo,hi,extent,ticks,flips=chain(D(0))
        fd_step=D("1e-8")
        fd=(chain(fd_step)[0]-chain(-fd_step)[0])/(2*fd_step)
        assert abs(fd-grad)<D("1e-6")
        return dict(ticks=ticks,flips=flips,terminal=str(answer),gradient=str(grad),
                    suffix_min=str(lo),suffix_max=str(hi),peak_offset=str(extent),
                    finite_difference=str(fd),absolute_error=str(abs(fd-grad)))


def proof():
    if not __debug__:
        raise RuntimeError("Enabled assertions required")
    assert B.CENTER==(Q(0),Q("-.5")) and B.R==Q("4e-7")
    assert B.DEPTH==1024 and B.EPS==Q("1e-13")
    assert B.BIAS==Q("4e-11") and B.OFFSET==Q("1.1e-10")
    table=T.certificate()["sha256"]
    T.smooth()
    T.quiet()
    from implicit.finite import quiet
    quiet()  # axis lengths for quiet norm
    lower=ambiguity()
    obstruction_bounds=obstruction()
    result,models=shifted()
    for i,x,v in models:
        target=B.CENTER[1] if i else SHIFT
        for sign in (-1,1):
            h=sign*INNER[i]
            assert decode(x+h,models)==(target+h/v,1/v)
            assert decode(x+sign*OUTER[i],models)==(SHIFT,0)
    return dict(training_fp32_table=table,nominal=lower,derivative=obstruction_bounds,
                separation=separation_threshold(),shifted=result,replay=replay(models))


if __name__=="__main__":
    data=proof()
    path=Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        path.write_text(json.dumps(data,indent=2)+"\n")
    assert json.loads(path.read_text())==data
    print(json.dumps(data,sort_keys=True))
