"""Analytic bounds for the ideal clock and explicit finite-precision counterexamples."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from timing import *
from fractions import Fraction as F
from interval import I,step,constants,S

def states():
    out=[]
    for x in (F(0),F(4,5),F(-4,5)):
        t=I(F(1,20))+I(F(19,20))/(1+I(x/4).expneg()*13/6)
        out.append(step(x,I(F(1,2)),I(F(1,2)),t))
    return out

def response(t):
    y=[6*(step(F(0),b,a,I(t))[0]-F(3,8)) for b,a in states()]
    return [y[0],y[1]-y[0],y[2]-y[0]]

def ideal():
    lam,h,eq,steady=constants(F(0))
    zero=response(0)
    mid=response(F(1,64))
    end=response(F(1,32))
    eight=response(8)
    # Below 1/32 the positive transfer is increasing and exp(-pt) decreasing.
    p=F(3,4)
    need(p*I(p/32).expneg().l>lam.h)
    (b0,a0),(b1,a1),(b2,a2)=states()
    need((b0-steady).l>0 and (a0-eq).h<0)
    need((b1-b0).l>0 and (a1-a0).h<0)
    need((b2-b0).h<0 and (a2-a0).l>0)
    extent=[max(abs(z.h-m.l),abs(m.h-z.l),abs(f.h-m.l),abs(m.h-f.l)) for z,m,f in zip(zero,mid,end)]
    c,d,e=mid
    need(c.l>0 and d.l>0 and e.h<0 and (d+e).l>0)
    mass=18/d+2/(d+e)
    sums=mass/(1+c*mass)
    cap=(1+c*sums)/(d+e)
    raw=extent[0]*sums.h+(extent[1]+extent[2])*cap.h
    leak=5*20*cap.h*F(129,128)*127*F(1,128**5)
    need(raw+leak<F(1,10))
    # Fixed affine readouts, tested against a pair of opposite labels at a
    # single query for two orthogonal, non-endpoint sources.
    ratio=zero[1].l/eight[1].h
    a=I(3).expneg()
    b=(4*lam).expneg()
    both=((1-a)*(1-b))/((1+a)*(1+b))
    need(ratio>500 and both.l>F(3,4))
    # Linear interpolation of exp(r*(t-.35)) coefficients. Bound both the
    # second derivative interpolation term and the F32 knot-value error.
    tstep=F(1,128)
    gap=I(p)-lam
    k=h*3/16
    amp=k/gap
    ratio8=(-8*gap).expneg()
    db=1+amp*(ratio8-1)
    eps=F(1,2**24)
    eb=(p*p*tstep*tstep/8+eps)*I(p*(F(7,20)-tstep)).expneg()
    ea=(lam*lam*tstep*tstep/8+eps)*(lam*(F(7,20)-tstep)).expneg()
    state=eb*db+amp*(eb*ratio8+ea)
    need(state.h<F(1,50000))
    # Each fixed column is decoded by U(.35)^-1 from a sign vector.
    c0,d0,e0=response(F(7,20))
    m0=18/d0+2/(d0+e0)
    w0=(1+c0*(m0/(1+c0*m0)))/(d0+e0)
    return dict(interval_denominator=S,
                endpoint_d=[zero[1].digits(),eight[1].digits()],
                old_b_only_gap_ratio_lower=float(ratio),
                old_b_only_error_lower=float((ratio-1)/(ratio+1)),
                old_both_states_error_lower=float(both.l),
                anchor_time="1/64",anchor_coefficient_cap=float(cap.h),
                anchor_uniform_error_upper=float(raw+leak),
                anchor_time_domain=["0","1/32"],
                table_b_error_upper=float(state.h),
                table_single_query_ideal_logit_error_upper=float(6*20*w0.h*state.h),
                table_time_domain=["0","8"],
                actual_f32_network_enclosed=False)

def cases(work):
    import numpy as np
    obj,spec,K,A=init(work)
    from stem import advance
    from joint_scale.geometry import Layout,sig
    g=Layout("10")
    P=2*obj[1][34].astype("f8").reshape(20,-1)-1
    informative=np.any(P[1:19]!=P[1],axis=0)
    need(informative.any())
    drive=g.source@g.drive.T/g.rx
    dt=.05+.95*sig(g.tb+g.source@g.time.T/g.rx)
    b,a=g.transition(drive,dt)
    lost={}
    for t in [2.,8.,16.,32.,64.]:
        z=advance(np.zeros_like(b),b,a,t)
        o={}
        for key,fn in (("float64",lambda v:v),("float32_cast",lambda v:v.astype("<f4")),
                ("q16",lambda v:np.rint(v*65536)),("q24",lambda v:np.rint(v*(2**24)))):
            pair=np.column_stack(tuple(fn(v) for v in z))
            uniq=np.unique(pair,axis=0)
            errors=0
            for row in uniq:
                m=np.all(pair==row,axis=1)
                yes=(P[m]>0).sum(axis=0)
                errors+=int(np.minimum(yes,int(m.sum())-yes).sum())
            o[key]=dict(distinct_source_states=len(uniq),minimum_errors_without_source=errors)
        lost[str(int(t))]=o
    # Same final state with no observed time and a different legal pre-state.
    def to(state,t):return advance(np.zeros(1),state[0],state[1],t)
    x=(np.array([.55]),np.array([.57]))
    y=to(x,1.)
    final=to(y,0.)
    need(all(np.array_equal(m,n) for m,n in zip(final,to(x,1.))))
    diff=abs(to(x,.35)[0][0]-to(y,.35)[0][0])
    # Same total elapsed interval. Cumulative differences preserve subdivision.
    dense=np.linspace(0.,8.,257)
    good=float(np.diff(theta(dense)).sum())
    wrong=float(theta(np.diff(dense)).sum())
    need(abs(good-float(theta(8)))<1e-14 and wrong>1)
    return dict(varying_orthogonal_source_columns=int(informative.sum()),lost=lost,
                hidden_duration_same_state_nominal_b_gap=float(diff),
                elapsed_eight=float(theta(8.)),cumulative_sum=good,
                incorrectly_reset_256_substeps=wrong,
                spectrum_rate_lower=1/512,linear_rate=1/256)

if __name__=="__main__":
    print(json.dumps(dict(ideal=ideal(),cases=cases(Path(sys.argv[1]).resolve())),sort_keys=True,indent=2))
