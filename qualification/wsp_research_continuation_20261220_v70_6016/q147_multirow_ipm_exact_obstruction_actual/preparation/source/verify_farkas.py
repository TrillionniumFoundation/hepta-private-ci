"""SOURCE_ONLY. Independent original-byte Farkas check; no primary arithmetic reuse."""
from fractions import Fraction as F
import hashlib
import json
import struct
SIGN=1<<63
ABS=SIGN-1
ONE=0x3ff0000000000000
BITS=65536
RAW_BITS=131073
def need(v,m):
    if not v:raise ValueError(m)
def add(c,k,n=1):c[k]=c.get(k,0)+n
def observed(n,limit,c,k):
    b=abs(n).bit_length();c[k]=max(c.get(k,0),b)
    need(b<=limit,"independent capacity "+k)
def bounded(x,c,limit=BITS):
    observed(x.numerator,limit,c,"independent_normalized_numerator_bits")
    observed(x.denominator,limit,c,"independent_normalized_denominator_bits")
    return x
def make(n,d,c):
    need(d!=0,"independent nonzero denominator")
    observed(n,RAW_BITS,c,"independent_unreduced_integer_bits")
    observed(d,RAW_BITS,c,"independent_unreduced_integer_bits")
    return bounded(F(n,d),c)
def plus(a,b,c):
    add(c,"independent_rational_additions")
    return make(a.numerator*b.denominator+b.numerator*a.denominator,
                a.denominator*b.denominator,c)
def minus(a,b,c):
    add(c,"independent_rational_subtractions")
    return make(a.numerator*b.denominator-b.numerator*a.denominator,
                a.denominator*b.denominator,c)
def times(a,b,c):
    add(c,"independent_rational_products")
    return make(a.numerator*b.numerator,a.denominator*b.denominator,c)
def quotient(a,b,c):
    need(b!=0,"nonzero strict mass")
    add(c,"independent_rational_divisions")
    return make(a.numerator*b.denominator,a.denominator*b.numerator,c)
def wire(x):return {"numerator_hex":hex(x.numerator),"denominator_hex":hex(x.denominator)}
def unhex(n,limit):
    need(type(n) is str and len(n)<=limit//4+4,"bounded hexadecimal integer")
    value=int(n,16);need(hex(value)==n and abs(value).bit_length()<=limit,"canonical exact integer")
    return value
def decode_weight(raw,c):
    need(type(raw) is bytes and len(raw)<=33792,"whole serialized primary weight")
    x=json.loads(raw)
    need(set(x)=={"support_position","original_row","weight"}
         and set(x["weight"])=={"numerator_hex","denominator_hex"},"weight wire schema")
    n=unhex(x["weight"]["numerator_hex"],BITS)
    d=unhex(x["weight"]["denominator_hex"],BITS)
    need(d>0,"positive exact denominator")
    value=bounded(F(n,d),c)
    need((value.numerator,value.denominator)==(n,d),"independent reduced weight")
    add(c,"independent_exact_weight_records_decoded")
    return x["support_position"],x["original_row"],value

def f64(word,c):
    """Uniform 2^-1074 integer grid, independent of primary significand/power decoder."""
    need(type(word) is int and 0<=word<1<<64,"independent complete F64 word")
    exponent=(word>>52)&2047;fraction=word&((1<<52)-1)
    need(exponent!=2047,"independent finite original word")
    integer=fraction if exponent==0 else ((1<<52)+fraction)<<(exponent-1)
    if word&SIGN:integer=-integer
    add(c,"independent_F64_scalar_decodes")
    return bounded(F(integer,1<<1074),c,8192)
def original_rhs(x,c):
    if x["kind"]=="binary_original":
        b=x["record"];need(type(b) is bytes and len(b)>=9,"original binary RHS")
        sign=b[0];ns=int.from_bytes(b[1:5],"little");ds=int.from_bytes(b[5:9],"little")
        need(sign in (0,1) and ns<=1024 and 0<ds<=1024 and len(b)==9+ns+ds,
             "original binary RHS extent")
        nr=b[9:9+ns];dr=b[9+ns:]
        need((not nr or nr[-1]!=0) and dr[-1]!=0 and (nr or sign==0),
             "minimal original RHS integer encodings")
        n=int.from_bytes(nr,"little");d=int.from_bytes(dr,"little")
        if sign:n=-n
    else:
        need(x["kind"]=="new_dyadic","new original dyadic source")
        h,p=x["record"]
        need(type(h) is str and len(h)<=2050 and type(p) is int and 0<=p<8192,
             "original dyadic extent")
        n=int(h,16);d=1<<p;need(format(n,"x")==h,"canonical original dyadic")
    v=bounded(F(n,d),c,8192)
    need((v.numerator,v.denominator)==(n,d),"original reduced exact RHS")
    add(c,"independent_original_RHS_decodes")
    return v
def decode_original(raw,c):
    need(type(raw["ordinal"]) is int and 0<=raw["ordinal"]<18545,"original row ordinal")
    if raw["kind"]=="box":
        j=raw["coordinate"];lower=raw["lower"]
        need(type(j) is int and 0<=j<147 and type(lower) is bool
             and raw["ordinal"]==18251+j+(0 if lower else 147),"actual box role")
        b=raw["bound_F64_LE"];need(len(b)==8,"complete box RHS word")
        word=int.from_bytes(b,"little");d=raw["domain_record"]
        need(d["coordinate"]==j
             and word==int(d["lower_F64_word" if lower else "upper_F64_word"],16),
             "original inward box commitment")
        rhs=f64(word,c)
        if not lower:rhs=-rhs
        normal=[F(0)]*147;normal[j]=F(1 if lower else -1)
        add(c,"independent_box_normal_cells",147)
        add(c,"independent_original_rows_decoded")
        return normal,(rhs,rhs,rhs),False
    need(raw["kind"]=="saved" and len(raw["matrix_148_F64_LE"])==1184
         and len(raw["negative_numeric_RHS_F64_LE"])==8,"all saved source row bytes")
    words=struct.unpack("<148Q",raw["matrix_148_F64_LE"]);strict=raw["original_strict"]
    need(type(strict) is bool and words[-1]==(ONE if strict else 0),"original strict tau role")
    normal=[]
    for w in words[:147]:
        need(w&ABS<=ONE,"independent finite unit-range coefficient")
        normal.append(-f64(w,c));add(c,"independent_coefficient_words_decoded")
    original=original_rhs(raw["original"],c)
    r=raw["reserve_record"]
    n=unhex(r["RN32_reserve_numerator_hex"],8192)
    d=unhex(r["RN32_reserve_denominator_hex"],8192)
    need(n>=0 and d>0 and d&(d-1)==0,"nonnegative exact dyadic RN reserve")
    reserve=bounded(F(n,d),c,8192)
    need((reserve.numerator,reserve.denominator)==(n,d),"canonical exact reserve")
    guarded=plus(original,reserve,c)
    add(c,"independent_saved_reserve_decodes")
    add(c,"independent_guarded_RHS_additions")
    word=int.from_bytes(raw["negative_numeric_RHS_F64_LE"],"little")
    numeric=-f64(word,c)
    upper=int.from_bytes(bytes.fromhex(r["upper_guarded_RHS_F64_LE"]),"little")
    need(upper==(0 if not(word&ABS) else word^SIGN),"retained actual D RHS word")
    need(numeric>=guarded and guarded>=original,"independent O<=E<=D enclosure")
    add(c,"independent_RHS_enclosure_checks")
    add(c,"independent_original_rows_decoded")
    return normal,(original,guarded,numeric),strict

def primitive(x):
    if type(x) is bytes:
        return {"bytes":len(x),"sha256":hashlib.sha256(x).hexdigest(),"hex":x.hex()}
    if type(x) is dict:return {k:primitive(v) for k,v in x.items()}
    if type(x) in (tuple,list):return [primitive(v) for v in x]
    return x

def verify(weight_bytes,primary,raw_row,identity,record_raw,record_contribution,
           record_adjoint,budget,count):
    need(count.get("independent_Farkas_checks_started",0)==0,"one independent raw check")
    count["independent_Farkas_checks_started"]=1
    need(primary["full_column_rank"] and primary["rank"]==primary["columns"]
         and len(weight_bytes)==primary["columns"]<=148,
         "primary full-column-rank trace, not an independent rank recomputation")
    weights=[];zero=[];total=F(0)
    for k,b in enumerate(weight_bytes):
        budget("independent_serialized_weight",k)
        position,i,v=decode_weight(b,count)
        need(position==k and i==primary["original_selected_support"][k],
             "original sole support and serialized exact solution")
        need(v>=0,"all exact multipliers nonnegative")
        total=plus(total,v,count)
        if v==0:zero.append(i)
        else:weights.append((i,v))
    need(total==1 and zero==primary["exact_zero_rows_removed_from_same_solution"]
         and [i for i,v in weights]==primary["exact_positive_support"],
         "exact normalized solution with zeros removed only once")
    adj=[F(0)]*147;g=[F(0),F(0),F(0)];strict_mass=F(0)
    groups=[]
    for k,(i,weight) in enumerate(weights):
        budget("independent_original_support_row",k)
        raw=raw_row(i)
        need(raw["ordinal"]==i,"fresh original byte decode, not primary residual")
        loc=identity(i)
        record_raw(k,{"positive_support_position":k,"source_row":primitive(raw),
                      "original_identity_reference":loc})
        normal,rhs,strict=decode_original(raw,count)
        for j,a in enumerate(normal):
            if j%32==0:budget("independent_adjoint",k*147+j)
            adj[j]=plus(adj[j],times(weight,a,count),count)
            add(count,"independent_adjoint_products")
        products=[]
        for layer,value in enumerate(rhs):
            product=times(weight,value,count);products.append(product)
            g[layer]=plus(g[layer],product,count)
            add(count,"independent_layer_RHS_products")
        if strict:strict_mass=plus(strict_mass,weight,count)
        record_contribution(k,{"original_row":i,"identity_reference":loc,
          "original_strict":strict,"weight_record_position":primary["original_selected_support"].index(i),
          "weighted_RHS":{name:wire(v) for name,v in zip(("O","E","D"),products)}})
        groups.append({"original_row":i,"identity_reference":loc,"original_strict":strict})
    for j,a in enumerate(adj):
        budget("retain_independent_adjoint",j)
        record_adjoint(j,{"coordinate":j,"exact":wire(a)})
    need(all(a==0 for a in adj),"all147 independently decoded adjoints exactly zero")
    need(g[0]<=g[1]<=g[2] and 0<=strict_mass<=1,"same multiplier ordered RHS and strict mass")
    layer_result={}
    for name,value in zip(("O","E","D"),g):
        positive=value>0;zero_strict=value==0 and strict_mass>0
        if name=="O":
            conclusion=("EXACT_ORIGINAL_MIXED_STRICT_OBSTRUCTION" if positive or zero_strict
                        else "NO_ORIGINAL_OBSTRUCTION_FROM_THIS_MULTIPLIER")
            closed=positive
        else:
            conclusion=("EXACT_CLOSED_LAYER_OBSTRUCTION" if positive else
                        "POSITIVE_TAU_EXCLUDED_CLOSED_LAYER_UNRESOLVED" if zero_strict else
                        "NO_CLOSED_LAYER_OBSTRUCTION_FROM_THIS_MULTIPLIER")
            closed=positive
        tau_upper=None
        if strict_mass>0 and value<0:
            tau_upper=wire(quotient(-value,strict_mass,count))
        layer_result[name]={"g":wire(value),"g_sign":(value>0)-(value<0),
          "conclusion":conclusion,"closed_tau_zero_projection_excluded":closed,
          "positive_tau_excluded":bool(positive or zero_strict),
          "exact_tau_upper_if_negative_g":tau_upper,
          "feasibility_inferred_when_no_obstruction":False}
    need(count.get("independent_adjoint_products",0)<=21756
         and count.get("independent_layer_RHS_products",0)<=444
         and count.get("independent_original_rows_decoded",0)<=148,
         "fixed independent selected-support operation caps")
    result={"status":"INDEPENDENT_ORIGINAL_BYTE_FARKAS_CHECK_COMPLETE",
      "independent_all147_adjoints_zero":True,"normalization_exact":"1",
      "positive_support":[i for i,v in weights],"exact_zero_rows":zero,
      "strict_mass":wire(strict_mass),"layers":layer_result,
      "same_support_gap_E_minus_O":wire(minus(g[1],g[0],count)),
      "same_support_gap_D_minus_E":wire(minus(g[2],g[1],count)),
      "gaps_are_not_global_attribution_or_lower_layer_feasibility":True,
      "support_identity_references":groups,
      "rank_evidence":"primary original-byte fixed-pivot full-column-rank trace",
      "rank_recomputed_by_independent_verifier":False,
      "conditional_inclusion_minimality":{
        "positive_normalized_support_unique_within_original_selected_columns":True,
        "if_layer_contradiction_then_its_positive_rows_form_inclusion_minimal_inconsistent_subsystem":True,
        "global_minimum_number_of_rows_or_worlds_proved":False,
        "removing_one_row_from_full_problem_proves_feasibility":False},
      "candidate_F32_or_Actor_or_global_NDU_conclusion":False}
    count["independent_Farkas_checks_completed"]=1
    return result

