"""Consume saved word proof and compute rational displacements; no new F64 round or verification."""
import re
from saved_error_budget import need,record,pair_record

SEEDS=(7103,8207,9301)
ORDER=["theta.image_refiner__2__bias[64]","theta.image_refiner__0__bias[32]"]
WORD=re.compile(r"(-?)0x([01])\.([0-9a-f]+)p([+-][0-9]+)")


def exact_word(text,w):
    need(type(text) is str and len(text)<=32,"bounded_original_finite_word")
    match=WORD.fullmatch(text)
    need(match is not None,"canonical_original_binary64_hex")
    sign,head,digits,exponent=match.groups()
    exponent_value=int(exponent)
    need(str(exponent_value)==exponent if exponent_value<0 else "+"+str(exponent_value)==exponent,
         "canonical_word_exponent")
    if head=="0" and digits=="0":
        need(exponent=="+0","canonical_signed_zero")
        return w.ratio(0)
    need(len(digits)==13 and -1022<=exponent_value<=1023
         and (head=="1" or exponent_value==-1022 and int(digits,16)>0),"finite_binary64_normal_or_subnormal")
    mantissa=w.iop("add",int(digits,16),(1<<52) if head=="1" else 0)
    if sign:mantissa=w.iop("mul",mantissa,-1)
    power=exponent_value-52
    if power>=0:return w.ratio(w.iop("shl",mantissa,power))
    return w.ratio(mantissa,w.iop("shl",1,-power))


def consume(value,seed,k,ids,w):
    need(type(value) is dict and value["schema"]=="hepta.e96.robust-vertex.word-slot.v1"
         and type(seed) is type(k) is int and seed in SEEDS and 0<=k<8
         and type(value["seed"]) is type(value["k"]) is int and value["seed"]==seed and value["k"]==k
         and value["input_ids"]==ids and value["epsilon"]==[1,512] and value["eta"]==5
         and value["box_norm"]=="infinity" and value["direction_radius"]==[1,1]
         and value["qualified"] is True and value["status"]=="word_reference_qualified"
         and value["all_original_rows_rechecked_on_actual_stored_step"] is True
         and value["reference_rows_checked"]==2048 and value["interval_precision_bits"]==160,
         "same_complete_saved_qualified_96_slot")
    order=value["coordinate_order"]
    need(type(order) is list and order==ORDER and all(type(x) is str for x in order),
         "full_same_64_then_32_coordinate_order")
    t=w.ratio(1,w.iop("shl",1,k));r=w.ratio(1,16);radius=w.mul(r,t)
    need(w.saved(value["scale"],64,True)==t and w.saved(value["radius"],64,True)==radius
         and w.saved(value["base_radius"],64,True)==r,"unchanged_r_and_eight_t")
    before=value["old_original_bias_hex"]+value["new_original_bias_hex"]
    after=value["old_proposed_bias_hex"]+value["new_proposed_bias_hex"]
    need(len(value["old_original_bias_hex"])==len(value["old_proposed_bias_hex"])==64
         and len(value["new_original_bias_hex"])==len(value["new_proposed_bias_hex"])==32
         and len(value["direction"])==len(value["actual_steps"])==len(value["rounded_bias_hex"])==96,
         "both_complete_original_parameter_blocks")
    steps=[];intended=[];error=[];direction=[]
    for j in range(96):
        z=w.saved(value["direction"][j],1312,True)
        need(w.absolute(z)<=1 and z.denominator.bit_length()<=1095,"original_infinity_dyadic_direction_box")
        u=w.mul(radius,z)
        s=w.sub(exact_word(after[j],w),exact_word(before[j],w))
        need(s==w.saved(value["actual_steps"][j],1312,True) and w.absolute(s)<=radius,
             "stored_step_from_actual_parameter_words")
        if z==0:
            need(after[j]==before[j] and value["rounded_bias_hex"][j]==before[j],
                 "unchanged_zero_direction_including_signed_zero")
        steps.append(s);intended.append(u);error.append(w.sub(s,u));direction.append(z)
    need(any(direction) and w.saved(value["actual_step_norm_inf"],1312,True)==max(w.absolute(v) for v in steps)
         and value["changed_words"]==sum(a!=b for a,b in zip(before,after,strict=True)),
         "same_nonzero_direction_and_actual_change_count")
    hard=[w.pair(v) for v in value["hard_bounds"]]
    roots=[w.pair(v) for v in value["root_bounds"]]
    need(len(hard)==1536 and len(roots)==512 and all(v[1]<=0 for v in hard)
         and all(v[0]>0 for v in roots) and value["hard_upper_positive_indices"]==[]
         and value["root_lower_nonpositive_indices"]==[],"all_saved_2048_actual_step_bounds")
    p=w.saved(value["root_reference_prediction"],8192)
    threshold=w.div(p,4)
    need(p>0 and threshold==w.saved(value["armijo_reference_threshold"],8192),
         "same_exact_actual_step_prediction_and_quarter")
    return p,{"coordinate_order":order,"radius":record(radius),"scale":record(t),
        "direction":[record(x) for x in direction],"actual_steps":[record(x) for x in steps],
        "intended_steps":[record(x) for x in intended],"stored_rounding_error":[record(x) for x in error],
        "reference_prediction":record(p),"reference_Armijo_quarter":record(threshold),
        "maximum_saved_hard_upper":record(max(v[1] for v in hard)),
        "minimum_saved_root_lower":record(min(v[0] for v in roots)),
        "hard_rows_consumed":len(hard),"root_rows_consumed":len(roots),
        "g_dot_rounding_error":None,"g_dot_rounding_error_status":"raw_g_not_in_consumed_profile",
        "new_RN_or_nextafter_calls":0,"new_matrix_dot_or_word_verification_calls":0}
