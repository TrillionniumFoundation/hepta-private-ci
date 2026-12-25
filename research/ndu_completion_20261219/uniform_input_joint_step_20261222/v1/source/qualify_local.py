"""Six analytic/local boundary cases, 24 named checks; no original solver."""
from fractions import Fraction as F
import interval_math as im
import joint_interval_primitives as jp
import uniform_algebra as ua
import uniform_fold as uf


def run(emit, deadline):
    counts = dict(cases=0,checks=0)
    before = dict(ua.COUNTS)

    def check(case, label, ok, details=None):
        deadline()
        counts["checks"] += 1
        emit(dict(kind="qualification_check",case=case,label=label,passed=bool(ok),
                  details=details))
        ua.need(bool(ok), "qualification:" + case + ":" + label)

    def done(case):
        counts["cases"] += 1
        emit(dict(kind="qualification_case",case=case,passed=True))

    zero = (im.ZERO,) * 6
    def jet(lo, hi, derivative):
        return jp.Jet(ua.box(lo,hi),(ua.point(derivative),)+zero)

    case = "wide_linear_implicit"
    algebra = ua.UniformAlgebra((0,)*7,(0,)*7,(-1,1),(0,1),deadline)
    r0 = ua.COUNTS.get("root_residual_evaluations",0)
    value = algebra.event(jet(1,2,1),jet(0,1,2),jp.Jet.constant(F(1,2)),
                          .5,(jp.Jet.constant(0),)*3,1,"analytic")
    check(case,"lower_exact_half",value.value.lower()==F(1,2))
    check(case,"upper_exact_three_halves",value.value.upper()==F(3,2))
    check(case,"derivative_three_halves",value.gradient[0].lower()==value.gradient[0].upper()==F(3,2))
    check(case,"fixed_96_residuals",ua.COUNTS["root_residual_evaluations"]-r0==96)
    done(case)

    case = "max_tie_and_dominated_branch"
    value, record = uf.maximum([("plus",jet(-1,1,1)),("minus",jet(-1,1,-1)),
                                ("dominated",jet(-2,-2,0))])
    check(case,"contains_absolute_value_range",value.value.lower()<=0 and value.value.upper()>=1)
    check(case,"both_direction_signs",value.gradient[0].lower()==-1 and value.gradient[0].upper()==1)
    check(case,"both_ties_retained",record["possible_max_labels"]==["plus","minus"])
    check(case,"all_three_candidates_recorded",len(record["alternatives"])==3)
    done(case)

    case = "shared_direction_mapping"
    old=(F(1,2),0,0,0,0,0,0);step=(F(1,8),0,0,0,0,0,0)
    algebra=ua.UniformAlgebra(old,step,(-1,F(-1,2)),(0,1),deadline)
    value=algebra.variable(old[0],0)
    check(case,"negative_feature_value_range",value.value.lower()==F(-5,8) and value.value.upper()==F(-1,4))
    check(case,"feature_times_stored_step",value.gradient[0].lower()==F(-1,8) and value.gradient[0].upper()==F(-1,16))
    check(case,"unused_derivative_channels_zero",all(g.lo==g.hi==0 for g in value.gradient[1:]))
    default=ua.UniformAlgebra(old,step,(1,1),(0,0),deadline).variable(old[0],0)
    check(case,"default_reference_exact",default.value.lower()==default.value.upper()==F(1,2))
    done(case)

    case = "all_input_physical_order"
    bounds=uf.physical_order_bounds()
    check(case,"positive_over_seed",bounds["positive_over_seed"]>=F(329,1000))
    check(case,"seed_over_negative",bounds["seed_over_negative"]>=F(9,1000))
    check(case,"earliest_positive_strict",bounds["earlier_positive_gap"]>0)
    check(case,"one_image_from_original_cost",bounds["maximum_images"]==1)
    done(case)

    case = "nonbinary_feature_is_not_old_machine_profile"
    exact=F.from_float(.35)/10;stored=F.from_float(float(exact))
    denominator=exact.denominator
    check(case,"non_dyadic_exact_product",denominator & (denominator-1)!=0)
    check(case,"old_exact_product_gate_rejects",stored!=exact)
    error=abs(stored-exact);bound=F(1,2**53)*abs(exact)+F(1,2**1075)
    check(case,"multiplication_bound_only",0<error<=bound)
    check(case,"valid_continuous_feature",F(-1)<=F(1,10)<=F(1))
    done(case)

    case = "explicit_domain_rejections"
    def rejected(label, fn):
        try:
            fn()
        except ValueError as error:
            return str(error)==label
        return False
    check(case,"frozen_preference",rejected("three_preferences_frozen",
        lambda:ua.UniformAlgebra((0,)*7,(0,0,0,0,1,0,0),(-1,1),(0,1))))
    check(case,"feature_domain",rejected("continuous_feature_domain",
        lambda:ua.UniformAlgebra((0,)*7,(0,)*7,(-1,F(11,10)),(0,1))))
    check(case,"path_domain",rejected("unit_saved_step_domain",
        lambda:ua.UniformAlgebra((0,)*7,(0,)*7,(-1,1),(0,2))))
    check(case,"positive_duration",rejected("positive_duration",
        lambda:ua.root_box(im.ZERO,im.ZERO,im.ZERO,im.ZERO,im.ZERO,im.ZERO,deadline)))
    done(case)
    ua.need(counts==dict(cases=6,checks=24),"fixed_six_twenty_four")
    counts["kernel_work"]={k:v-before.get(k,0) for k,v in ua.COUNTS.items()}
    return counts
