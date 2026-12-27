"""Necessary outer relaxation of one frozen six-action cell inside a radius ball.
A feasible outer point is NOT a feasible nonlinear policy. No arbitrary terminal U.
"""
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
from joint196_exact_compiler import frac,floor_dyadic,add_terms,dot,compile_cell as old_cell,tanh_half_interval
from joint196_tangent_compiler import absolute_tanh_tangent

def sqrt_upper(x,bits=52):
    x=frac(x)
    if x<0:raise ValueError("nonnegative squared norm")
    scaled=x.numerator*(1<<(2*bits));den=x.denominator
    n=isqrt(scaled//den)
    if n*n*den<scaled:n+=1
    ans=F(n,1<<bits)
    assert ans*ans>=x
    return ans

@lru_cache(maxsize=32768)
def tanh_positive_taylor_lower(x,terms=64):
    x=frac(x)
    if x<0:raise ValueError("positive Taylor input")
    total=F(1);term=F(1)
    for n in range(1,terms+1):term=term*x/n;total+=term
    # exp(x)>=sum positive terms, and (u-1)/(u+1) is increasing for u>=1.
    return floor_dyadic((total-1)/(total+1))

def outer_cell(hidden,selected,legal,center,radius=F(4),strict_margin=F(1,1<<20),tag=None):
    h=tuple(map(frac,hidden));d=len(h);center=tuple(map(frac,center));rho=frac(radius)
    if len(center)!=4*d or len(legal)!=6 or not legal[selected]:raise ValueError("cell extent")
    if not (legal[0] and legal[4] and legal[5]):raise ValueError("frozen design masks require STOP and both submits")
    if strict_margin<=0 or rho<0:raise ValueError("margin/radius")
    q={a:{(a-1)*d+i:x for i,x in enumerate(h) if x} for a in (1,2,3)}
    z={3*d+i:x for i,x in enumerate(h) if x};zc=dot(z,center)
    hn2=sum((x*x for x in h),F(0));R=abs(zc)+rho*sqrt_upper(hn2)
    rows=[]
    def eps(b):return frac(strict_margin) if b<selected else F(0)
    def emit(coeff,rhs,kind,competitor=None):
        rows.append(dict(coeff=coeff,rhs=frac(rhs),kind=kind,selected=selected,competitor=competitor,tag=tag))
    metadata=dict(center_logit_exact=str(zc),hidden_squared_norm_exact=str(hn2),radius_bound_upper_exact=str(R))
    if selected==0:
        rows=old_cell(h,selected,legal,strict_margin=strict_margin,tag=tag)
    elif selected in (1,2,3):
        for b in (0,1,2,3):
            if b==selected or not legal[b]:continue
            emit(q[selected] if b==0 else add_terms((1,q[selected]),(-1,q[b])),eps(b),"outer_continuation_vs_linear",b)
        c=floor_dyadic(tanh_positive_taylor_lower(R)/R) if R else F(1,2)
        if c<0:raise ArithmeticError("nonnegative lower chord")
        emit(add_terms((1,q[selected]),(-c,z)),0,"outer_continuation_chord_plus",[4,5])
        emit(add_terms((1,q[selected]),(c,z)),0,"outer_continuation_chord_minus",[4,5])
        metadata["chord_lower_exact"]=str(c)
    else:
        sign=F(-1 if selected==4 else 1);y=add_terms((sign,z))
        emit(y,0,"outer_terminal_sign")
        emit(y,2*eps(0),"outer_terminal_vs_stop_necessary",0)
        other=5 if selected==4 else 4
        emit(y,eps(other),"outer_terminal_vs_opposite_necessary",other)
        anchors=sorted({F(0),abs(zc),F(1)})
        metadata["terminal_tangent_anchors_exact"]=[str(a) for a in anchors]
        for b in (1,2,3):
            if not legal[b]:continue
            for a in anchors:
                alpha,beta=absolute_tanh_tangent(a)
                emit(add_terms((beta,y),(-1,q[b])),eps(b)-alpha,"outer_terminal_tangent_cut",b)
    return rows,metadata

def self_test():
    records=[]
    def check(name,x):
        if not x:raise AssertionError(name)
        records.append(dict(name=name,passed=True))
    for n in (F(0),F(2),F(17,32),F(49)):
        upper=sqrt_upper(n);check("sqrt_outward_"+str(n),upper*upper>=n)
    R=F(4);c=floor_dyadic(tanh_positive_taylor_lower(R)/R)
    for z in (F(0),F(1,2),F(1),F(2),F(4)):
        lo,hi,_=tanh_half_interval(z)
        check("lower_chord_"+str(z),c*z<=lo)
    h=[F(1)]+[F(0)]*48;zero=[F(0)]*196;legal=[True]*6
    rows,_=outer_cell(h,1,legal,zero)
    candidate=zero.copy();candidate[0]=F(3,5);candidate[147]=F(2)
    from joint196_exact_compiler import check_linear
    check("outer_continuation_feasible_does_not_imply_nonlinear_feasible",
          check_linear(candidate,rows)["passed"] and tanh_half_interval(F(2))[0]>candidate[0])
    trows,_=outer_cell(h,5,legal,zero)
    t=zero.copy();t[0]=F(249,1000);t[147]=F(1,2)
    check("outer_terminal_feasible_does_not_imply_nonlinear_feasible",
          check_linear(t,trows)["passed"] and tanh_half_interval(F(1,2))[1]<t[0])
    check("no_terminal_upper_constraint",not any("interval_upper" in r["kind"] for r in trows))
    check("terminal_actual_margin_necessary_y_bound",
          next(r["rhs"] for r in trows if r["kind"]=="outer_terminal_vs_stop_necessary")==F(1,1<<19))
    return dict(schema="joint196-outer-compiler-qualification-v1",checks=len(records),records=records,
                model_forward_calls=0,new_seed_draws=0,scope="Proof-oriented synthetic compiler checks only.")

