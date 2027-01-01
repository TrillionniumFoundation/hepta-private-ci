"""Finite stdlib component for the source-bound Q32 utility lemmas.
Never imports or executes the supplied Python producer or any Rust/SDK/model.
No work occurs at import except definitions and immutable constants.
"""
from __future__ import annotations
import json
import math
import struct
from fractions import Fraction

Q=1<<32
LBAR_NUM=100001
LBAR_DEN=50000
HORIZONS=(1,2,3,7,64,512)
DISCOUNTS=("one","zero","half","one_minus_one_word")
TIE_WORDS=(-5,-3,-1,1,3,5)
EXECUTION_ID="negative-brier-q32-component-bd719729-v1"

def need(ok,code):
    if not ok:
        raise AssertionError(code)

def hx(n):
    need(type(n) is int,"INTEGER_HEX")
    return hex(n)

def fq(x):
    need(type(x) is Fraction,"EXACT_FRACTION")
    return {"numerator_hex":hx(x.numerator),"denominator_hex":hx(x.denominator)}

def envelope(n):
    need(type(n) is int and 1<=n<=512,"HORIZON_DOMAIN")
    den=LBAR_DEN*n
    return (LBAR_NUM*Q+den-1)//den

def signed_rne(product):
    """Literal integer structure of the pinned fixed.rs; not a Rust invocation."""
    need(type(product) is int and -(1<<127)<product<(1<<127),"I128_PRODUCT")
    negative=product<0
    magnitude=-product if negative else product
    quotient,remainder=divmod(magnitude,Q)
    if remainder>Q//2 or (remainder==Q//2 and quotient%2==1):
        quotient+=1
    answer=-quotient if negative else quotient
    need(-(1<<63)<=answer<(1<<63),"I64_RNE_RESULT")
    return answer

def fresh_counts():
    return {
      "envelope_cases_started":0,"envelope_cases_completed":0,
      "host_max_loss_cases_started":0,"host_max_loss_cases_completed":0,
      "host_float_round_calls_started":0,"host_float_round_calls_completed":0,
      "paths_started":0,"paths_completed":0,
      "deterministic_paths_completed":0,"counterexample_paths_completed":0,
      "q32_steps_started":0,"q32_steps_completed":0,
      "manual_signed_RNE_calls_started":0,"manual_signed_RNE_calls_completed":0,
      "independent_Fraction_round_checks_started":0,
      "independent_Fraction_round_checks_completed":0,
      "exact_linear_reference_steps_completed":0,
      "weighted_suffix_bound_steps_completed":0,
      "state_rows_persisted":0,"tie_cases_started":0,"tie_cases_completed":0,
      "projection_changes":0,"Rust_invocations":0,"HIA_invocations":0,
      "SDK_invocations":0,"model_forwards":0,"gradient_calls":0,
      "RNG_algorithm_calls":0,"network_calls":0}

def compare_rne(product,counts):
    counts["manual_signed_RNE_calls_started"]+=1
    got=signed_rne(product)
    counts["manual_signed_RNE_calls_completed"]+=1
    counts["independent_Fraction_round_checks_started"]+=1
    # Independent stdlib ties-even oracle, not a copy of quotient/remainder.
    expected=round(Fraction(product,Q))
    need(type(expected) is int and got==expected,"MANUAL_RNE_VS_FRACTION_ROUND")
    counts["independent_Fraction_round_checks_completed"]+=1
    return got

def path_check(path_id,instant,discount,counts,emit,due,kind):
    counts["paths_started"]+=1
    n=len(instant);b=envelope(n)
    need(len(discount)==n and all(type(x) is int and -b<=x<=0 for x in instant)
         and all(type(x) is int and 0<=x<=Q for x in discount),"PATH_INTEGER_DOMAIN")
    w=[0]*(n+1);continuations=[0]*n;raw_sums=[0]*n
    for i in range(n-1,-1,-1):
        due();counts["q32_steps_started"]+=1
        product=discount[i]*w[i+1]
        cont=compare_rne(product,counts)
        need(w[i+1]<=cont<=0 and abs(cont)<=abs(w[i+1]),"RNE_NEGATIVE_CONTRACTION")
        raw=instant[i]+cont
        need(-(1<<127)<raw<(1<<127),"I128_SUM")
        projected=max(-8*Q,min(8*Q,raw))
        counts["projection_changes"]+=int(projected!=raw)
        need(projected==raw,"PROJECTION_INACTIVE")
        need(-(n-i)*b<=raw<=0 and -(1<<63)<=raw<(1<<63),"REVERSE_ENVELOPE_I64")
        w[i]=raw;continuations[i]=cont;raw_sums[i]=raw
        counts["q32_steps_completed"]+=1
    v=[Fraction(0)]*(n+1)
    bounds=[Fraction(0)]*(n+1)
    local=[Fraction(0)]*n
    for i in range(n-1,-1,-1):
        due();d=Fraction(discount[i],Q)
        v[i]=Fraction(instant[i],Q)+d*v[i+1]
        counts["exact_linear_reference_steps_completed"]+=1
        local[i]=Fraction(continuations[i],Q)-d*Fraction(w[i+1],Q)
        need(abs(local[i])<=Fraction(1,2*Q),"LOCAL_ROUND_ERROR")
        if i==n-1:
            need(local[i]==0,"LAST_CONTINUATION_IS_EXACT_ZERO")
        else:
            bounds[i]=Fraction(1,2*Q)+d*bounds[i+1]
            counts["weighted_suffix_bound_steps_completed"]+=1
        error=Fraction(w[i],Q)-v[i]
        need(error==local[i]+d*(Fraction(w[i+1],Q)-v[i+1]),"EXACT_ERROR_RECURRENCE")
        need(abs(error)<=bounds[i]<=Fraction(n-i-1,2*Q),"WEIGHTED_AND_UNIFORM_ERROR")
    for i in range(n+1):
        due()
        emit({"record_kind":"STATE","path_id":path_id,"path_kind":kind,"N":n,"i":i,
          "I_hex":None if i==n else hx(instant[i]),
          "D_hex":None if i==n else hx(discount[i]),
          "W_hex":hx(w[i]),"W_next_hex":None if i==n else hx(w[i+1]),
          "continuation_hex":None if i==n else hx(continuations[i]),
          "raw_sum_hex":None if i==n else hx(raw_sums[i]),
          "exact_linear_value":fq(v[i]),
          "q32_value":fq(Fraction(w[i],Q)),
          "signed_error":fq(Fraction(w[i],Q)-v[i]),
          "weighted_error_bound":fq(bounds[i]),
          "uniform_error_bound":fq(Fraction(max(0,n-i-1),2*Q)),
          "local_round_error":None if i==n else fq(local[i])})
        counts["state_rows_persisted"]+=1
    emit({"record_kind":"PATH","path_id":path_id,"path_kind":kind,"N":n,
      "B_N_hex":hx(b),"I_hex":[hx(x) for x in instant],"D_hex":[hx(x) for x in discount],
      "W_hex":[hx(x) for x in w],"exact_root_linear_value":fq(v[0]),
      "root_q32_value":fq(Fraction(w[0],Q)),
      "root_error":fq(Fraction(w[0],Q)-v[0]),
      "weighted_root_error_bound":fq(bounds[0]),
      "uniform_root_error_bound":fq(Fraction(n-1,2*Q)),
      "projection_changes":0,"all_state_rows_persisted":n+1})
    counts["paths_completed"]+=1
    counts[kind+"_paths_completed"]+=1
    return Fraction(w[0],Q)

def run_suite(spec,counts,emit,due):
    expected={
      "schema":"hepta.negative-brier-q32.case-spec.v1",
      "execution_id":EXECUTION_ID,"envelope_N_first":1,"envelope_N_last":512,
      "host_max_loss_literal":"2.00001","horizons":list(HORIZONS),
      "discount_patterns":list(DISCOUNTS),
      "instant_pattern":"-floor(((i mod 5)+1)*B_N/6)",
      "signed_tie_words":list(TIE_WORDS),"tie_discount":"Q/2",
      "counterexample_paths":[{"id":"law_A_minus_one","I_multiple_Q":-1},
       {"id":"law_B_zero","I_multiple_Q":0},{"id":"law_B_minus_two","I_multiple_Q":-2}],
      "counterexample_beta":1,"counterexample_Delta":1}
    need(spec==expected,"EXACT_FROZEN_CASE_SPEC")
    lbar=Fraction(LBAR_NUM,LBAR_DEN)
    need(lbar*Q+512<3*Q<8*Q,"UNIFORM_INTEGER_ENVELOPE_MARGIN")
    loss_upper=Fraction(200001,100000)
    unit=Fraction(1,1<<53)
    need(loss_upper*(1+unit)**2<lbar,"CONDITIONAL_BINARY64_ENTRANCE_SLACK")
    max_loss=2.00001
    need(math.isfinite(max_loss) and Fraction.from_float(max_loss)<=loss_upper*(1+unit),
         "HOST_LITERAL_WITHIN_THE_DECLARED_BOUND")
    for n in range(1,513):
        due();counts["envelope_cases_started"]+=1
        b=envelope(n);total=n*b
        need((b-1)*LBAR_DEN*n<LBAR_NUM*Q<=b*LBAR_DEN*n,"CEILING_EXACT")
        need(total*LBAR_DEN<LBAR_NUM*Q+512*LBAR_DEN and total<3*Q<8*Q,
             "ALL_N_ENVELOPE_AND_CLAMP_MARGIN")
        need(total<(1<<63) and total*Q<(1<<127),"ALL_N_I64_I128_CAPACITY")
        emit({"record_kind":"ENVELOPE","N":n,"Q_hex":hx(Q),"B_N_hex":hx(b),
          "N_B_N_hex":hx(total),"strict_minus_8Q_margin_hex":hx(8*Q-total),
          "value_i64_fits":True,"product_i128_fits":True,"projection_inactive":True})
        counts["envelope_cases_completed"]+=1
    for n in range(1,513):
        due();counts["host_max_loss_cases_started"]+=1
        instant=-max_loss/n
        encoded=json.dumps({"instant":instant},separators=(",",":"),allow_nan=False)
        decoded=json.loads(encoded)["instant"]
        need(type(decoded) is float and struct.pack(">d",decoded)==struct.pack(">d",instant),
             "HOST_JSON_BINARY64_ROUNDTRIP")
        scaled=decoded*Q
        need(Fraction.from_float(scaled)==Fraction.from_float(decoded)*Q,"POWER_TWO_SCALE_EXACT")
        counts["host_float_round_calls_started"]+=1
        word=round(scaled)
        counts["host_float_round_calls_completed"]+=1
        b=envelope(n)
        need(type(word) is int and -b<=word<=0 and abs(Fraction.from_float(decoded))<lbar/n,
             "HOST_MAX_LOSS_IN_INTEGER_ENVELOPE")
        emit({"record_kind":"HOST_MAX_LOSS","N":n,
          "max_loss_binary64_bits":struct.pack(">d",max_loss).hex(),
          "instant_binary64_bits":struct.pack(">d",instant).hex(),
          "json_payload":encoded,"json_roundtrip_bits":struct.pack(">d",decoded).hex(),
          "scaled_binary64_bits":struct.pack(">d",scaled).hex(),
          "exact_host_instant":fq(Fraction.from_float(instant)),
          "host_ties_even_word_hex":hx(word),"B_N_hex":hx(b),
          "Rust_JSON_or_deployed_binary_executed":False})
        counts["host_max_loss_cases_completed"]+=1
    discount_values={"one":Q,"zero":0,"half":Q//2,"one_minus_one_word":Q-1}
    for n in HORIZONS:
        b=envelope(n)
        instant=[-(((i%5)+1)*b//6) for i in range(n)]
        for label in DISCOUNTS:
            due()
            path_check("N"+str(n)+"/"+label,instant,[discount_values[label]]*n,
                       counts,emit,due,"deterministic")
    for word in TIE_WORDS:
        due();counts["tie_cases_started"]+=1
        product=word*(Q//2)
        got=compare_rne(product,counts)
        need(abs(Fraction(got)-Fraction(product,Q))==Fraction(1,2)
             and got%2==0,"SIGNED_EXACT_TIE_TO_EVEN")
        emit({"record_kind":"SIGNED_TIE","left_word_hex":hx(word),
          "right_word_hex":hx(Q//2),"product_hex":hx(product),"result_hex":hx(got),
          "exact_unrounded_word":fq(Fraction(product,Q))})
        counts["tie_cases_completed"]+=1
    counter={}
    for case in spec["counterexample_paths"]:
        counter[case["id"]]=path_check(case["id"],[case["I_multiple_Q"]*Q],[Q],
                                      counts,emit,due,"counterexample")
    a=counter["law_A_minus_one"]
    b0=counter["law_B_zero"];b2=counter["law_B_minus_two"]
    bm=(b0+b2)/2;bv=(b0*b0+b2*b2)/2-bm*bm
    need(a==bm==-1 and bv==1 and b0==0 and b2==-2,"COUNTEREXAMPLE_EXACT_MOMENTS")
    emit({"record_kind":"OBJECTIVE_DISTINCTION","N":1,
      "law_A":{"support":[fq(a)],"probabilities":[fq(Fraction(1))],
               "mean":fq(a),"variance":fq(Fraction(0)),"E_q32_utility":fq(a),"global_Phi":"-1"},
      "law_B":{"support":[fq(b0),fq(b2)],"probabilities":[fq(Fraction(1,2)),fq(Fraction(1,2))],
               "mean":fq(bm),"variance":fq(bv),"E_q32_utility":fq(bm),"global_Phi":"-sqrt(2)"},
      "beta":1,"Delta":1,"sqrt_numerically_evaluated":False,
      "strict_order_argument":"2>1 implies sqrt(2)>1, hence -sqrt(2)<-1",
      "checkpoint_law_identification_claimed":False,
      "separate_full_distribution_NDU_computation_excluded":False})
    expected_counts={"envelope_cases_started":512,"envelope_cases_completed":512,
      "host_max_loss_cases_started":512,"host_max_loss_cases_completed":512,
      "host_float_round_calls_started":512,"host_float_round_calls_completed":512,
      "paths_started":27,"paths_completed":27,"deterministic_paths_completed":24,
      "counterexample_paths_completed":3,"q32_steps_started":2359,"q32_steps_completed":2359,
      "manual_signed_RNE_calls_started":2365,"manual_signed_RNE_calls_completed":2365,
      "independent_Fraction_round_checks_started":2365,
      "independent_Fraction_round_checks_completed":2365,
      "exact_linear_reference_steps_completed":2359,
      "weighted_suffix_bound_steps_completed":2332,"state_rows_persisted":2386,
      "tie_cases_started":6,"tie_cases_completed":6,"projection_changes":0,
      "Rust_invocations":0,"HIA_invocations":0,"SDK_invocations":0,"model_forwards":0,
      "gradient_calls":0,"RNG_algorithm_calls":0,"network_calls":0}
    need(counts==expected_counts,"COMPLETE_PREDECLARED_OPERATION_ACCOUNTING")
    return {"component_pass":True,"counts":dict(counts),"expected_output_records":3444,
      "max_N_root_uniform_bound":fq(Fraction(511,8589934592)),
      "mathematical_scope":"integer-domain linear discounted utility and finite host entrance checks",
      "all_Fraction_arithmetic_operations_instrumented":False,
      "independent_round_checks_mean_only_explicit_round_Fraction_comparisons":True,
      "actual_Rust_or_deployed_binary_qualification":False,
      "global_NDU_or_checkpoint_quality_claimed":False}
