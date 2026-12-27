"""SOURCE_ONLY. Exact RN32 cushions for unchanged original and new Q147 rows.
The caller must first authenticate original packets, COMMON, non-Q/B49, P196,
the original inward F32 box and full1569 axis. No data or solver work at import.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import struct

QDIM=147
OLD_ROWS=13165
NEW_ROWS=5086
TOTAL_ROWS=18251

@dataclass(frozen=True)
class JointRow:
    family: str
    source_identity: tuple
    terms: tuple
    original_rhs: F
    reserve: F
    guarded_rhs: F
    upper_rhs_F64: float
    tau_on_new_strict: bool

def need(ok,message):
    if not ok: raise ValueError(message)

def add(count,key,n=1):
    count[key]=count.get(key,0)+n

def power2(e):
    need(type(e) is int,"integer exponent")
    return F(1<<e) if e>=0 else F(1,1<<(-e))

def floor_log2_positive(x):
    need(type(x) is F and x>0,"positive exact bound")
    e=x.numerator.bit_length()-x.denominator.bit_length()
    if x<power2(e): e-=1
    need(power2(e)<=x<power2(e+1),"exact binade witness")
    return e

def coordinate_cushions(domain,record,budget,count):
    """domain is original directed_outer_box.build, never COMMON inner bounds."""
    lo,hi,bounds=domain["lower_exact"],domain["upper_exact"],domain["bounds"]
    need(len(lo)==len(hi)==len(bounds)==147,"all147 original inward endpoints")
    radii=[]
    for j,(L,U,numeric) in enumerate(zip(lo,hi,bounds)):
        budget("coordinate_RN32_cushion",j)
        need(type(L) is F and type(U) is F and L<=U,"exact nonempty interval")
        need(len(numeric)==2 and all(type(v) is float and math.isfinite(v)
                                   for v in numeric),"finite F64 endpoint lifts")
        need(F.from_float(numeric[0])==L and F.from_float(numeric[1])==U,
             "solver uses same endpoint values")
        need(-power2(127)<L<=U<power2(127),"same original finite-adjacency domain")
        M=max(abs(L),abs(U))
        exponent=None if M==0 else max(floor_log2_positive(M)-24,-150)
        r=F(0) if exponent is None else power2(exponent)
        radii.append(r)
        record({"coordinate":j,"maximum_abs_endpoint_exact":str(M),
                "half_ULP_exponent":exponent,"RN32_error_bound_exact":str(r),
                "original_inward_box":True,"COMMON_inner_reserve_used":False})
        add(count,"coordinate_RN32_cushions")
    return tuple(radii)

def ceil_f64(exact,count):
    """Least finite F64 >= exact, with exact predecessor direction check."""
    need(type(exact) is F,"exact guarded RHS")
    seed=float(exact);add(count,"RHS_nearest_F64_seeds")
    need(math.isfinite(seed),"finite guarded RHS seed")
    lifted=F.from_float(seed);add(count,"RHS_F64_exact_lifts")
    value=seed
    if lifted<exact:
        value=math.nextafter(seed,math.inf)
        add(count,"RHS_nextafter_calls");add(count,"RHS_upward_corrections")
    if value==0: value=0.0
    need(math.isfinite(value),"finite conservative RHS")
    previous=math.nextafter(value,-math.inf);add(count,"RHS_nextafter_calls")
    need(math.isfinite(previous),"finite adjacent direction witness")
    upper,prior=F.from_float(value),F.from_float(previous)
    add(count,"RHS_F64_exact_lifts",2)
    need(prior<exact<=upper,"upward enclosure and adjacent minimality")
    add(count,"RHS_directed_enclosure_checks")
    return value,previous

def _finish(family,identity,terms,rhs,strict,radii,record,count):
    need(family in ("old_original","new_root") and type(rhs) is F,"original RHS")
    need(type(strict) is bool and (family=="new_root" or not strict),
         "tau only on new strict; old margin stays in original RHS")
    seen=set();E=F(0)
    for j,a in terms:
        need(type(j) is int and 0<=j<147 and j not in seen and type(a) is F,
             "unique exact Q term")
        seen.add(j);need(abs(a)<=1,"saved tanh features and bias")
        E+=abs(a)*radii[j]
        add(count,family+"_reserve_products");add(count,family+"_reserve_accumulations")
    guarded=rhs+E;add(count,"exact_rhs_plus_reserve_additions")
    upper,previous=ceil_f64(guarded,count)
    row=JointRow(family,tuple(identity),tuple(terms),rhs,E,guarded,upper,strict)
    # Exact original RHS is retained in the pinned packet, identified by row.
    record({"family":family,"source_identity":list(identity),"terms":len(terms),
            "RN32_reserve_numerator_hex":hex(E.numerator),
            "RN32_reserve_denominator_hex":hex(E.denominator),
            "upper_guarded_RHS_F64_LE":struct.pack("<d",upper).hex(),
            "previous_guarded_RHS_F64_LE":struct.pack("<d",previous).hex(),
            "original_rhs_unchanged":True,"upper_RHS_is_conservative":True,
            "tau_on_new_strict":strict})
    add(count,"joint_rows_constructed")
    return row

def compile_joint_rows(compiled,new_rows,domain,record_radius,record_row,budget,count):
    """Fixed old order then fixed new order. No deduplication, labels or H/Q dot.
    Reuses admitted dense COMMON A and original exact RHS, never old rounded rhs.
    """
    need(count.get("joint_rows_constructed",0)==0,"one fixed assembly")
    need(compiled["fixed_B_trust_already_verified"]
         and compiled["fixed_gate_report"]["all_saved_scalar_predicates_passed"],
         "all original scalar/trust predicates")
    A=compiled["A"]
    need(A.shape==(OLD_ROWS,147) and A.dtype.str=="<f8","admitted dense old matrix")
    ids,rhss=compiled["identities"],compiled["original_active_rhs"]
    need(len(ids)==len(rhss)==OLD_ROWS and len(new_rows)==NEW_ROWS,"complete rows")
    radii=coordinate_cushions(domain,record_radius,budget,count)
    output=[];origins={0:0,1:0}
    for i,(identity,rhs) in enumerate(zip(ids,rhss)):
        budget("old_exact_row_reserve",i)
        need(len(identity)==5 and identity[0] in (0,1),"original row identity")
        terms=[]
        for j,scalar in enumerate(A[i]):
            value=float(scalar);need(math.isfinite(value),"finite admitted coefficient")
            add(count,"old_dense_coefficient_words_scanned")
            if value!=0.0:
                terms.append((j,F.from_float(value)))
                add(count,"old_nonzero_coefficients_lifted")
        need(0<len(terms)<=98,"active one/two continuation rows")
        output.append(_finish("old_original",(i,)+tuple(identity),terms,rhs,
                              False,radii,record_row,count))
        origins[identity[0]]+=1
    strict=constant=0
    for i,row in enumerate(new_rows):
        budget("new_exact_row_reserve",i)
        need(len(row.terms)<=98 and type(row.strict) is bool,"new action-row format")
        identity=(i,)+tuple(row.state_identity)+(row.target,row.opponent)
        output.append(_finish("new_root",identity,row.terms,row.rhs,row.strict,
                              radii,record_row,count))
        strict+=int(row.strict);constant+=int(not row.terms)
    need(origins=={0:8865,1:4300} and strict==2506 and constant==1336,
         "fixed origins, new strict and constant rows")
    need(len(output)==TOTAL_ROWS and count["joint_rows_constructed"]==TOTAL_ROWS,
         "all18251 rows retained")
    need(count["old_dense_coefficient_words_scanned"]==1935255
         and count["old_original_reserve_products"]<=1290170
         and count["new_root_reserve_products"]==219912,"complete exact reserve costs")
    need(count["RHS_directed_enclosure_checks"]==TOTAL_ROWS,"every RHS conservative")
    return tuple(output),radii
