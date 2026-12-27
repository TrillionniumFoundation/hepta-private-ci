"""v2 globally tighter continuation upper envelope; unchanged v1 terminal cells.
The original v1 implementation and its negative results remain immutable.
"""
from fractions import Fraction as F
from joint196_exact_compiler import (frac,ceil_dyadic,tanh_half_interval,add_terms,
    encode_rows,check_linear,check_norm,norm_separation_certificate,decode_rows)
from joint196_exact_compiler import compile_cell as compile_v1

def absolute_tanh_tangent(anchor):
    """Return certified alpha,beta with |tanh(z/2)| <= alpha+beta*|z|.
    For f(r)=tanh(r/2), r>=0, concavity gives f(r)<=f(a)+f'(a)(r-a).
    Outward intercept and slope are chosen independently: never subtract beta_hi*a.
    """
    a=abs(frac(anchor));tl,tu,_=tanh_half_interval(a)
    dl=(1-tu*tu)/2;du=(1-tl*tl)/2
    alpha=ceil_dyadic(tu-dl*a);beta=ceil_dyadic(du)
    if alpha<0 or beta<0:raise ArithmeticError("nonnegative tangent bound required")
    return alpha,beta

def compile_cell(hidden,selected,legal,z_anchor=0,terminal_upper=2,
                 strict_margin=F(1,1<<20),tag=None):
    rows=compile_v1(hidden,selected,legal,z_anchor=z_anchor,terminal_upper=terminal_upper,
                    strict_margin=strict_margin,tag=tag)
    # This design family always permits both submissions. For other masks use v1.
    if selected not in (1,2,3) or not (legal[4] and legal[5]):return rows
    h=tuple(map(frac,hidden));d=len(h)
    q={(selected-1)*d+i:x for i,x in enumerate(h) if x}
    z={3*d+i:x for i,x in enumerate(h) if x}
    alpha,beta=absolute_tanh_tangent(z_anchor)
    # All terminal IDs exceed continuation IDs, so exact equal terminal scores may tie.
    filtered=[r for r in rows if not r["kind"].startswith("continuation_terminal_lipschitz")]
    filtered += [
        dict(coeff=add_terms((1,q),(-beta,z)),rhs=alpha,
             kind="continuation_absolute_tangent_plus",selected=selected,competitor=[4,5],tag=tag),
        dict(coeff=add_terms((1,q),(beta,z)),rhs=alpha,
             kind="continuation_absolute_tangent_minus",selected=selected,competitor=[4,5],tag=tag)]
    return filtered

def self_test():
    records=[]
    def check(name,passed):
        if not passed:raise AssertionError(name)
        records.append(dict(name=name,passed=True))
    for anchor in (F(0),F(1,2),F(2),F(-2),F(6)):
        alpha,beta=absolute_tanh_tangent(anchor)
        check("positive_coefficients_"+str(anchor),alpha>=0 and 0<=beta<=F(1,2))
        for z in (F(-6),F(-2),F(-1,2),F(0),F(1,2),F(2),F(6)):
            lo,hi,_=tanh_half_interval(z)
            check("rigorous_tanh_upper_"+str(anchor)+"_"+str(z),
                  alpha+beta*abs(z)>=max(abs(lo),abs(hi)))
    h=[F(1)]+[F(0)]*48;theta=[F(0)]*196;theta[0]=F(1,2);legal=[True]*6
    v1=compile_v1(h,1,legal,z_anchor=2);v2=compile_cell(h,1,legal,z_anchor=2)
    check("true_safe_zero_confidence_point_rejected_by_v1",not check_linear(theta,v1)["passed"])
    check("same_point_certified_by_v2",check_linear(theta,v2)["passed"])
    for a in (0,4,5):
        check("unchanged_stop_or_terminal_cell_"+str(a),
              compile_cell(h,a,legal,z_anchor=2)==compile_v1(h,a,legal,z_anchor=2))
    check("linear_competitors_unchanged",
          [r for r in v1 if r["kind"]=="continuation_vs_linear"]==[r for r in v2 if r["kind"]=="continuation_vs_linear"])
    return dict(schema="joint196-v2-tangent-synthetic-qualification",checks=len(records),records=records,
                new_seed_draws=0,candidate_forward_calls=0,scope="Compiler qualification, no checkpoint quality claim.")

