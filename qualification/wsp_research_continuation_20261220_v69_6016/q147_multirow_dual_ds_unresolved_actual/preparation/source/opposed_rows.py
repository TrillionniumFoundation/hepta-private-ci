"""SOURCE_ONLY: exact same/opposite unit-normal diagnosis, no model or solver."""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib,struct
N=18545
BASE_ROWS=18251
DIM=147
ONE=0x3ff0000000000000
SIGN=1<<63
ABS=SIGN-1
INPUT_BITS=8192
GUARDED_BITS=16385
LAYERS=("O","E","D")

def need(v,msg):
    if not v:raise ValueError(msg)
def add(count,name,n=1):count[name]=count.get(name,0)+n
def bounded(x,bits,count):
    need(type(x) is F and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=bits,
         "bounded normalized exact rational")
    count["maximum_normalized_numerator_bits"]=max(count.get("maximum_normalized_numerator_bits",0),abs(x.numerator).bit_length())
    count["maximum_normalized_denominator_bits"]=max(count.get("maximum_normalized_denominator_bits",0),x.denominator.bit_length())
    return x

@dataclass(frozen=True)
class Row:
    ordinal:int
    identity:tuple
    normal_words:bytes
    original_rhs:F
    reserve:F
    numeric_rhs:F
    original_strict:bool

def canonical(raw,count):
    need(type(raw) is bytes and len(raw)==1176,"full147 normal words")
    words=struct.unpack("<147Q",raw);first=None;unit=False
    for i,w in enumerate(words):
        m=w&ABS
        need(m<=ONE,"every normal coefficient finite and absolute value <=1")
        add(count,"normal_word_gates")
        if m:
            if first is None:first=i
            if m==ONE:unit=True
    if first is None:
        add(count,"zero_normals")
        return None,0
    need(unit,"mandatory exact infinity norm1 for every nonzero row")
    sign=-1 if words[first]&SIGN else 1
    canonical_words=tuple(0 if not (w&ABS) else w^(SIGN if sign<0 else 0) for w in words)
    key=struct.pack("<147Q",*canonical_words)
    add(count,"nonzero_unit_normals")
    return key,sign

def compare(x,y,count,kind):
    add(count,kind)
    # Input <=16385 bits per normalized numerator/denominator implies
    # these two raw products <=32770 bits. No general integer-capacity claim.
    a=x.numerator*y.denominator;b=y.numerator*x.denominator
    add(count,"rational_comparison_cross_products",2)
    need(max(abs(a).bit_length(),abs(b).bit_length())<=32770,"analytic cross-product bound")
    count["maximum_explicit_comparison_product_bits"]=max(count.get("maximum_explicit_comparison_product_bits",0),abs(a).bit_length(),abs(b).bit_length())
    return (a>b)-(a<b)

def choose_bound(old,new,lower,count):
    """Each tuple is (value, OR strict flag, representative original row)."""
    if old is None:
        add(count,"first_bound_insertions")
        return new
    c=compare(new[0],old[0],count,"strongest_bound_comparisons")
    if c and ((c>0)==lower):return new
    if c:return old
    add(count,"equal_strongest_bounds")
    strict=old[1] or new[1]
    # If any equal row is strict, the retained representative itself is strict.
    eligible=[x for x in (old,new) if x[1]==strict]
    winner=min(eligible,key=lambda x:x[2])
    return (old[0],strict,winner[2])

def certificate_key(c):
    ids=sorted(c["rows"])
    return (ids[0],ids[-1],0 if len(ids)==1 else 1)

def scan(row_iterator,record_group,record_constant,budget,count):
    need(count.get("rows_scanned",0)==0,"one fixed scan")
    groups={};group_order=[];metadata=[];first={k:None for k in LAYERS}
    conflict_counts={k:{"constant":0,"opposite":0} for k in LAYERS}
    def retain(c):
        k=c["layer"]
        if first[k] is None or certificate_key(c)<certificate_key(first[k]):first[k]=c
    for row in row_iterator:
        i=len(metadata);budget("fixed_row",i)
        need(isinstance(row,Row) and row.ordinal==i and i<N and type(row.original_strict) is bool,"complete fixed row axis")
        for x in (row.original_rhs,row.reserve,row.numeric_rhs):bounded(x,INPUT_BITS,count)
        need(row.reserve.numerator>=0,"nonnegative saved reserve")
        add(count,"reserve_sign_checks")
        if i<BASE_ROWS:
            e=bounded(row.original_rhs+row.reserve,GUARDED_BITS,count)
            add(count,"original_plus_saved_reserve_additions")
            need(compare(row.numeric_rhs,e,count,"numeric_RHS_enclosure_comparisons")>=0,"actual numeric RHS remains conservative")
        else:
            need(row.reserve==0 and row.numeric_rhs==row.original_rhs and not row.original_strict,
                 "all294 box rows unchanged in every layer")
            e=row.original_rhs;add(count,"box_identical_RHS_checks")
        values=(row.original_rhs,e,row.numeric_rhs)
        key,direction=canonical(row.normal_words,count)
        metadata.append({"identity":row.identity,"original_strict":row.original_strict,"values":values,"direction":direction})
        add(count,"rows_scanned")
        if key is None:
            outcomes={}
            for layer,value in zip(LAYERS,values):
                strict=row.original_strict if layer=="O" else False
                c=compare(value,F(0),count,"constant_sign_comparisons")
                bad=c>0 or (c==0 and strict)
                outcomes[layer]={"RHS_sign":c,"strict":strict,"conflict":bad}
                if bad:
                    conflict_counts[layer]["constant"]+=1
                    retain({"layer":layer,"kind":"constant","rows":[i]})
            record_constant({"row":i,"identity":list(row.identity),"outcomes":outcomes})
            continue
        if key not in groups:
            groups[key]={"ordinal":len(group_order),"first_row":i,"members":0,
                         "bounds":{k:[None,None] for k in LAYERS}}
            group_order.append(key)
        group=groups[key];group["members"]+=1
        side=0 if direction>0 else 1
        for layer,value in zip(LAYERS,values):
            v=value if direction>0 else -value
            strict=row.original_strict if layer=="O" else False
            group["bounds"][layer][side]=choose_bound(group["bounds"][layer][side],(v,strict,i),side==0,count)
    need(len(metadata)==N and count["rows_scanned"]==N,"all18545 rows scanned")
    need(count["normal_word_gates"]==N*147,"all coefficient words including box")
    for key in group_order:
        group=groups[key];budget("fixed_group",group["ordinal"]);view={}
        for layer,(lower,upper) in group["bounds"].items():
            c=None;bad=False
            if lower is not None and upper is not None:
                c=compare(lower[0],upper[0],count,"group_boundary_comparisons")
                bad=c>0 or (c==0 and (lower[1] or upper[1]))
            if bad:
                conflict_counts[layer]["opposite"]+=1
                retain({"layer":layer,"kind":"opposite","rows":[lower[2],upper[2]]})
            view[layer]={"lower_row":None if lower is None else lower[2],
                         "upper_row":None if upper is None else upper[2],
                         "lower_strict_OR":False if lower is None else lower[1],
                         "upper_strict_OR":False if upper is None else upper[1],
                         "lower_vs_upper":c,"conflict":bad}
        record_group({"group":group["ordinal"],"first_row":group["first_row"],
                      "members":group["members"],"normal_sha256":hashlib.sha256(key).hexdigest(),"layers":view})
    need(count.get("strongest_bound_comparisons",0)+count.get("group_boundary_comparisons",0)<=6*N,"fixed bound-comparison cap")
    need(count.get("nonzero_unit_normals",0)+count.get("zero_normals",0)==N,"all direction gates")
    add(count,"completed_groups",len(group_order))
    return {"first_supports":first,"conflict_counts":conflict_counts,"groups":len(group_order),
            "rows":N,"same_direction_and_opposite_proportional_coverage_qualified":True,
            "no_support_does_not_prove_feasible":True,"E_or_D_only_does_not_prove_O_feasible":True,
            "selected_support_order":"among constant and strongest-bound group supports: (smallest original row, largest original row, constant-before-pair)",
            "normalized_bit_scope":"stored inputs/outputs and explicit comparison products; not all Fraction internal temporaries"}
