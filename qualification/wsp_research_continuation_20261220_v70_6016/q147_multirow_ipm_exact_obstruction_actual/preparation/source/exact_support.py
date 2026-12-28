"""SOURCE_ONLY. One fixed-support exact Bareiss refinement; no free-variable repair."""
from fractions import Fraction
import hashlib
import struct

DIM=147
EQUATIONS=148
MAX_SUPPORT=148
INT_BITS=32768
UPDATE_BITS=65537
RATIONAL_BITS=65536
RATIONAL_RAW_BITS=131073
MAX_UPDATES=1080548
SIGN=1<<63
ABS=SIGN-1
ONE=0x3ff0000000000000

def need(ok,message):
    if not ok:raise ValueError(message)
def add(c,k,n=1):c[k]=c.get(k,0)+n
def integer(x,bits,c,key):
    need(type(x) is int,"exact integer type")
    n=abs(x).bit_length()
    c[key]=max(c.get(key,0),n)
    need(n<=bits,"bounded "+key)
    return x
def normalized(x,c):
    need(type(x) is Fraction,"primary exact rational")
    integer(x.numerator,RATIONAL_BITS,c,"primary_normalized_numerator_bits")
    integer(x.denominator,RATIONAL_BITS,c,"primary_normalized_denominator_bits")
    return x
def ratio(n,d,c):
    need(d!=0,"nonzero exact divisor")
    integer(n,RATIONAL_RAW_BITS,c,"primary_rational_raw_integer_bits")
    integer(d,RATIONAL_RAW_BITS,c,"primary_rational_raw_integer_bits")
    return normalized(Fraction(n,d),c)
def multiply_integer(a,b,c):
    add(c,"backsub_integer_rational_products")
    return ratio(a*b.numerator,b.denominator,c)
def subtract(a,b,c):
    add(c,"backsub_rational_subtractions")
    return ratio(a.numerator*b.denominator-b.numerator*a.denominator,
                 a.denominator*b.denominator,c)
def divide_integer(a,b,c):
    add(c,"backsub_pivot_divisions")
    return ratio(a.numerator,a.denominator*b,c)
def wire(x):return {"numerator_hex":hex(x.numerator),"denominator_hex":hex(x.denominator)}
def primitive(x):
    if type(x) is bytes:
        return {"bytes":len(x),"sha256":hashlib.sha256(x).hexdigest(),"hex":x.hex()}
    if type(x) is dict:return {k:primitive(v) for k,v in x.items()}
    if type(x) in (tuple,list):return [primitive(v) for v in x]
    return x

def dyad(word,count):
    """Independent of the later verifier: signed significand and denominator power."""
    need(type(word) is int and 0<=word<1<<64,"primary F64 word")
    e=(word>>52)&2047;m=word&((1<<52)-1)
    need(e<2047,"finite selected coefficient")
    if e:m|=1<<52;power=e-1023-52
    else:power=-1074
    if word&SIGN:m=-m
    if m==0:return 0,0
    if power>=0:return m<<power,0
    den=-power
    while den and m%2==0:m//=2;den-=1
    add(count,"primary_nonzero_dyadic_coefficients")
    return m,den

def normal(raw,count):
    """Decode a, not stored -a; no RHS or saved refiner residual is involved."""
    if raw["kind"]=="box":
        j=raw["coordinate"];lower=raw["lower"]
        need(type(j) is int and 0<=j<DIM and type(lower) is bool
             and raw["ordinal"]==18251+j+(0 if lower else DIM),"original box normal")
        out=[(0,0)]*DIM;out[j]=(1 if lower else -1,0)
        add(count,"primary_box_unit_cells",DIM)
        return out
    need(raw["kind"]=="saved" and len(raw["matrix_148_F64_LE"])==1184,
         "complete primary original row")
    words=struct.unpack("<148Q",raw["matrix_148_F64_LE"])
    need(words[-1]==(ONE if raw["original_strict"] else 0),"selected tau role")
    out=[]
    for w in words[:DIM]:
        need(w&ABS<=ONE,"selected coefficient original unit range")
        n,p=dyad(w,count)
        out.append((-n,p))
        add(count,"primary_original_coefficient_word_decodes")
    return out

def refine(ids,raw_row,record_raw,record_pivot,record_weight,budget,count):
    need(type(ids) is list and ids==sorted(set(ids)) and 1<=len(ids)<=MAX_SUPPORT
         and all(type(i) is int and 0<=i<18545 for i in ids),"sole bounded support")
    need(count.get("exact_refinement_started",0)==0,"one exact refinement")
    count["exact_refinement_started"]=1
    s=len(ids);columns=[]
    for k,i in enumerate(ids):
        budget("primary_selected_original_decode",k)
        raw=raw_row(i);need(raw["ordinal"]==i,"selected source row order")
        record_raw(k,{"support_position":k,"source_row":primitive(raw)})
        columns.append(normal(raw,count))
    # Positive powers of two clear each original equation's denominators.
    rows=[];scales=[]
    for j in range(DIM):
        power=max(columns[k][j][1] for k in range(s));scales.append(power)
        line=[]
        for k in range(s):
            n,p=columns[k][j]
            line.append(integer(n<<(power-p),INT_BITS,count,"primary_integer_bits"))
            add(count,"primary_equation_coefficient_scalings")
        rows.append(line+[0])
    rows.append([1]*s+[1]);scales.append(0)
    count["primary_augmented_integer_cells"]=EQUATIONS*(s+1)
    need(count["primary_augmented_integer_cells"]<=22052,"bounded exact tableau")
    previous=1;permutation=list(range(EQUATIONS));pivots=[];rank=0
    for k in range(s):
        budget("fixed_first_nonzero_pivot",k)
        chosen=None
        for i in range(k,EQUATIONS):
            add(count,"primary_pivot_search_comparisons")
            if rows[i][k]!=0:chosen=i;break
        if chosen is None:
            return {"status":"UNRESOLVED_RANK_DEFICIENT_SUPPORT","support":ids,
              "rank":rank,"required_rank":s,"fixed_first_nonzero_pivot":True,
              "equation_power2_scales":scales,"completed_pivots":pivots,
              "no_alternate_support_or_free_variable":True},None
        if chosen!=k:
            rows[k],rows[chosen]=rows[chosen],rows[k]
            permutation[k],permutation[chosen]=permutation[chosen],permutation[k]
            add(count,"primary_row_swaps")
        pivot=integer(rows[k][k],INT_BITS,count,"primary_integer_bits")
        need(pivot!=0 and previous!=0,"nonzero Bareiss pivot and previous divisor")
        before=count.get("Bareiss_updates",0)
        for i in range(k+1,EQUATIONS):
            below=rows[i][k]
            for j in range(k+1,s+1):
                if count.get("Bareiss_updates",0)%128==0:
                    budget("Bareiss_integer_update",count.get("Bareiss_updates",0))
                left=pivot*rows[i][j];right=below*rows[k][j]
                integer(left,UPDATE_BITS,count,"primary_update_temporary_bits")
                integer(right,UPDATE_BITS,count,"primary_update_temporary_bits")
                numerator=integer(left-right,UPDATE_BITS,count,"primary_update_temporary_bits")
                q,remainder=divmod(numerator,previous)
                add(count,"Bareiss_update_products",2)
                add(count,"Bareiss_exact_divisions")
                add(count,"Bareiss_updates")
                need(count["Bareiss_updates"]<=MAX_UPDATES,"fixed Bareiss update bound")
                need(remainder==0,"every Bareiss division must be exact")
                rows[i][j]=integer(q,INT_BITS,count,"primary_integer_bits")
            rows[i][k]=0
        rank+=1
        event={"pivot_index":k,"selected_row_before_swap":chosen,
          "original_equation":permutation[k],"pivot_hex":hex(pivot),
          "previous_divisor_hex":hex(previous),"completed_updates":count["Bareiss_updates"],
          "updates_in_this_pivot":count["Bareiss_updates"]-before,
          "exact_divisions_completed":count["Bareiss_exact_divisions"],
          "integer_bits_observed":count.get("primary_integer_bits",0),
          "temporary_bits_observed":count.get("primary_update_temporary_bits",0)}
        record_pivot(k,event);pivots.append({"k":k,"original_equation":permutation[k]})
        previous=pivot
    inconsistent=[]
    for i in range(s,EQUATIONS):
        need(all(rows[i][j]==0 for j in range(s)),"eliminated coefficient tail")
        add(count,"primary_remaining_equation_checks")
        if rows[i][s]!=0:
            inconsistent.append({"row":i,"original_equation":permutation[i],
                                 "rhs_hex":hex(rows[i][s])})
    if inconsistent:
        return {"status":"UNRESOLVED_INCONSISTENT_NORMALIZED_SUPPORT","support":ids,
          "full_column_rank":True,"rank":rank,"remaining_inconsistent_rows":inconsistent,
          "equation_power2_scales":scales,"completed_pivots":pivots},None
    weights=[Fraction(0)]*s
    for k in range(s-1,-1,-1):
        budget("exact_back_substitution",k)
        value=normalized(Fraction(rows[k][s]),count)
        for j in range(k+1,s):
            budget("exact_backsub_term",count.get("backsub_integer_rational_products",0))
            value=subtract(value,multiply_integer(rows[k][j],weights[j],count),count)
        weights[k]=divide_integer(value,rows[k][k],count)
    need(count.get("backsub_integer_rational_products",0)<=10878,"backsub fixed term cap")
    encoded=[];positive=[];negative=[];zero=[]
    for k,(i,value) in enumerate(zip(ids,weights)):
        budget("retain_exact_weight",k)
        item={"support_position":k,"original_row":i,"weight":wire(value)}
        encoded.append(record_weight(k,item))
        (positive if value>0 else negative if value<0 else zero).append(i)
        add(count,"primary_exact_weights_retained")
    admissible=not negative and bool(positive)
    report={"status":"EXACT_NONNEGATIVE_SUPPORT_READY" if admissible else "UNRESOLVED_NEGATIVE_EXACT_WEIGHT",
      "original_selected_support":ids,"rank":rank,"columns":s,"full_column_rank":True,
      "remaining_equations_all_zero":True,"fixed_first_nonzero_pivot":True,
      "equation_power2_scales":scales,"completed_pivots":pivots,
      "exact_positive_support":positive,"exact_zero_rows_removed_from_same_solution":zero,
      "negative_exact_rows":negative,"no_second_elimination_or_support_selection":True,
      "independent_original_byte_verification_pending":admissible,
      "inclusion_minimality_is_conditional_on_independent_nonnegative_adjoint_and_gap":True}
    return report,(encoded if admissible else None)

