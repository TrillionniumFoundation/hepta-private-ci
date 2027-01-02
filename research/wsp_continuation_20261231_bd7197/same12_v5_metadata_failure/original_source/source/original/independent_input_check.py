"""Independent physical-to-affine construction check; no proposer/builder import.
Only exact saved values are consumed after a separate owner binds their identity.
This module does not establish current serving identity or execute two F64 dots.
"""
from fractions import Fraction as Q
from .independent_kkt_check import (
    N, require, q, plus, times, total, inner, problem)

def field(raw):
    require(type(raw) is bytes and len(raw)==384,"One fixed 2x48 F32 payload")
    words=tuple(int.from_bytes(raw[i:i+4],"little") for i in range(0,384,4))
    values=[]
    for word in words:
        exponent=(word>>23)&255
        mantissa=word&0x7fffff
        require(exponent!=255,"Finite stored F32 only")
        if exponent:
            mantissa+=1<<23
            power=exponent-150
        else:
            power=-149
        signed=-mantissa if word>>31 else mantissa
        values.append(Q(signed<<power) if power>=0 else Q(signed,1<<(-power)))
    values=tuple(values)
    require(all(values[j]+values[j+48]==0 for j in range(48)),
            "Centered stored physical rows")
    return words,values

def exact_tuple(v,n,positive=False):
    require(type(v) is tuple and len(v)==n,"Fixed exact vector")
    for x in v:
        q(x);require(not positive or x>0,"Positive RMS")
    return v

def verify_construction(domain,current_raw,parent_raw,rms,protected_rows):
    rows=problem(domain)
    require(len(rows)==379,"Complete original domain plus finite type hull")
    current_words,w=field(current_raw)
    _,p=field(parent_raw)
    rms=exact_tuple(rms,48,True)
    require(all(p[r*48+j]==0 for r in range(2) for j in range(24,48)),
            "Original zero-posterior parent")
    anchor=tuple(2*w[72+2*k] for k in range(N))
    for k,a in enumerate(anchor):
        require(a>=0 and
                (w[24+2*k],w[25+2*k],w[72+2*k],w[73+2*k])==
                (-a/2,a/2,a/2,-a/2),"Original four-word primary pattern")
    old_cost=total(times(rms[j],abs(w[r*48+j]-p[r*48+j]))
                   for r in range(2) for j in range(24))
    # Compute each basis cost from all four physical coefficients independently.
    unit=(Q(-1,2),Q(1,2),Q(1,2),Q(-1,2))
    cost=[];hessian=[]
    for k in range(N):
        scales=(rms[24+2*k],rms[25+2*k],rms[24+2*k],rms[25+2*k])
        cost.append(total(times(s,abs(v)) for s,v in zip(scales,unit)))
        hessian.append(total(times(times(s,s),times(v,v)) for s,v in zip(scales,unit)))
    require(tuple(cost)==domain["cost"] and tuple(hessian)==domain["hessian_diagonal"]
            and anchor==domain["a0"] and old_cost==domain["old_cost"],
            "Exact physical anchor and objective/budget mapping")
    require(tuple(current_words[r*48+j] for r in range(2) for j in range(24))==
            domain["original_old24_words"],"Original old24 physical words")
    zero,one=Q(),Q(1)
    expected=[]
    def append(name,constant,coefficients,origin):
        expected.append(dict(name=name,constant=constant,coefficients=coefficients,origin=origin))
    for k in range(N):
        append("a_nonnegative_"+str(k),zero,
               tuple(one if j==k else zero for j in range(N)),
               {"kind":"NONNEGATIVE_PRIMARY_TYPE","coordinate":k})
    append("original_parent_budget",4-old_cost,tuple(-x for x in cost),
           {"kind":"ORIGINAL_PARENT_L1_BUDGET","budget":4})
    require(type(protected_rows) is tuple and len(protected_rows)==354,
            "All original protected rows")
    gamma=Q(99,(1<<53)-99)
    tiny=Q(196,1<<1074)
    feature_limit=Q(1)+Q(2,10**12)
    ids=set();indices=set()
    for item in protected_rows:
        require(type(item) is dict and set(item)=={
            "row_id","original_index","role","sign","required","features"},
                "Original protected row schema")
        rid,index,role,sign,required=(item[k] for k in
            ("row_id","original_index","role","sign","required"))
        require(type(rid) is int and 0<=rid<(1<<64) and rid not in ids,
                "Original unique row id")
        require(type(index) is int and 0<=index<384 and index not in indices,
                "Original unique TRAIN index")
        ids.add(rid);indices.add(index)
        require(type(role) is str and 0<len(role)<=128,"Original role")
        require(type(sign) is int and sign in (-1,1),"Original sign, not bool")
        q(required);require(required>=0,"Original required margin")
        h=exact_tuple(item["features"],48)
        require(all(abs(x)<=feature_limit for x in h)
                and all(x>=0 for x in h[24:]),"Original feature bounds")
        # Separate exact row totals: independent of the builder's merged form.
        row0=total(times(h[j],w[j]) for j in range(24))
        row1=total(times(h[j],w[48+j]) for j in range(24))
        absolute=total(abs(times(h[j],w[r*48+j]))
                       for r in range(2) for j in range(24))
        constant=sign*(row1-row0)-gamma*absolute-tiny-required
        coefficients=[]
        for k in range(N):
            pair=(h[24+2*k],h[25+2*k])
            first=total(times(x,y) for x,y in zip(pair,unit[:2]))
            second=total(times(x,y) for x,y in zip(pair,unit[2:]))
            scale=total(abs(times(x,y)) for x,y in zip(pair+pair,unit))
            coefficients.append(sign*(second-first)-gamma*scale)
        append("protected_"+str(rid),constant,tuple(coefficients),
               {"kind":"ORIGINAL_PROTECTED_TRAIN_ROW","row_id":rid,
                "original_index":index,"role":role,"sign":sign})
    twice_maximum=Q((2**24-1)*2**105)
    for k in range(N):
        append("finite_halfword_max_"+str(k),twice_maximum,
               tuple(-one if j==k else zero for j in range(N)),
               {"kind":"FINITE_F32_HALFWORD_HULL","coordinate":k})
    require(tuple(expected)==rows,"All 379 exact row/role/order identities")
    require(domain["original_contract_rows"]==367
            and domain["finite_word_hull_rows"]==12
            and domain["original_protected_rows"]==354,"Original domain scope")
    require(all(domain[k] is False for k in
        ("caller_provenance_authenticated","actual_readout_checked",
         "physical_candidate_materialized","scientific_execution_admitted")),
        "Builder cannot grant authority or measured readout qualification")
    slacks=tuple(plus(r["constant"],inner(r["coefficients"],anchor)) for r in rows)
    require(all(x>=0 for x in slacks),"Same-source original anchor")
    return dict(schema="hepta.primary12.input-construction-check.v1",
        physical_to_affine_mapping_equal=True,original_rows_checked=379,
        original_protected_rows=354,stored_F32_words_decoded=192,
        original_anchor_checks=379,old24_words_compared=48,
        original_parent_budget_unchanged=True,
        input_provenance_authenticated=False,actual_two_dot_error_checked=False,
        feature_generation_checked=False,model_calls=0,physical_word_writes=0)
