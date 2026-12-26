"""SOURCE_ONLY. Separate raw-byte verification of at most three selected supports."""
from fractions import Fraction as F
import hashlib,struct
SIGN=1<<63
ABS=SIGN-1
ONE=0x3ff0000000000000
def need(x,m):
    if not x:raise ValueError(m)
def add(c,k,n=1):c[k]=c.get(k,0)+n
def bounded(x,bits,c):
    nb=abs(x.numerator).bit_length();db=x.denominator.bit_length()
    need(max(nb,db)<=bits,"independent normalized rational capacity")
    c["independent_maximum_normalized_numerator_bits"]=max(c.get("independent_maximum_normalized_numerator_bits",0),nb)
    c["independent_maximum_normalized_denominator_bits"]=max(c.get("independent_maximum_normalized_denominator_bits",0),db)
    return x
def f64(w,c):
    """Independent fixed 2^-1074 integer grid, not the primary power decoder."""
    need(type(w) is int and 0<=w<1<<64,"independent raw word")
    e=(w>>52)&2047;m=w&((1<<52)-1)
    need(e<2047,"independent finite word")
    integer=m if e==0 else ((1<<52)|m)<<(e-1)
    if w&SIGN:integer=-integer
    add(c,"independent_F64_scalar_decodes")
    return bounded(F(integer,1<<1074),8192,c)
def source_fraction(source,c):
    if source["kind"]=="binary_original":
        raw=source["record"];need(type(raw) is bytes and len(raw)>=9,"full original scalar")
        sign=int(raw[0]);ns=int.from_bytes(raw[1:5],"little");ds=int.from_bytes(raw[5:9],"little")
        need(sign in (0,1) and 0<=ns<=1024 and 0<ds<=1024 and len(raw)==9+ns+ds,"independent scalar extent")
        nr=raw[9:9+ns];dr=raw[9+ns:]
        need((not nr or nr[-1]!=0) and dr[-1]!=0 and (nr or sign==0),"minimal original integers")
        n=int.from_bytes(nr,"little");d=int.from_bytes(dr,"little")
        if sign:n=-n
    else:
        need(source["kind"]=="new_dyadic","fixed original RHS role")
        nr,power=source["record"]
        need(type(nr) is str and len(nr)<=2050 and type(power) is int and 0<=power<8192,"independent dyadic extent")
        n=int(nr,16);d=1<<power
        need(format(n,"x")==nr,"independent canonical hexadecimal")
    x=F(n,d);need(x.numerator==n and x.denominator==d,"independent reduced scalar")
    add(c,"independent_original_RHS_decodes")
    return bounded(x,8192,c)
def decode(raw,c):
    need(type(raw["ordinal"]) is int and 0<=raw["ordinal"]<18545,"independent fixed row")
    if raw["kind"]=="box":
        j=raw["coordinate"];lower=raw["lower"]
        need(type(j) is int and 0<=j<147 and type(lower) is bool,"independent box identity")
        need(raw["ordinal"]==18251+j+(0 if lower else 147),"lower147 then upper147")
        word=int.from_bytes(raw["bound_F64_LE"],"little")
        d=raw["domain_record"]
        need(len(raw["bound_F64_LE"])==8 and d["coordinate"]==j and word==int(d["lower_F64_word" if lower else "upper_F64_word"],16),"box original saved word")
        rhs=f64(word,c)
        if not lower:rhs=-rhs
        # Keep the actual matrix convention -a. Opposition is unchanged.
        minus_a=[0]*147;minus_a[j]=(ONE|SIGN) if lower else ONE
        values={"O":rhs,"E":rhs,"D":rhs};strict=False
        add(c,"independent_box_rows")
    else:
        need(raw["kind"]=="saved" and raw["ordinal"]<18251,"independent saved row")
        need(len(raw["matrix_148_F64_LE"])==1184 and len(raw["negative_numeric_RHS_F64_LE"])==8,"complete original matrix row")
        words=struct.unpack("<148Q",raw["matrix_148_F64_LE"])
        strict=raw["original_strict"]
        need(type(strict) is bool and words[147]==(ONE if strict else 0),"independent tau role")
        minus_a=list(words[:147])
        original=source_fraction(raw["original"],c)
        r=raw["reserve_record"];nt=r["RN32_reserve_numerator_hex"];dt=r["RN32_reserve_denominator_hex"]
        need(type(nt) is str and type(dt) is str and len(nt)<=2050 and len(dt)<=2050,"independent reserve length")
        n=int(nt,16);d=int(dt,16)
        need(n>=0 and d>0 and d&(d-1)==0 and hex(n)==nt and hex(d)==dt,"independent reserve encoding")
        reserve=bounded(F(n,d),8192,c)
        need(reserve.numerator==n and reserve.denominator==d,"independent reduced reserve")
        add(c,"independent_reserve_decodes")
        guarded=bounded(original+reserve,16385,c);add(c,"independent_guarded_RHS_additions")
        bword=int.from_bytes(raw["negative_numeric_RHS_F64_LE"],"little")
        numeric=-f64(bword,c)
        upper=int.from_bytes(bytes.fromhex(r["upper_guarded_RHS_F64_LE"]),"little")
        need(upper==(0 if not(bword&ABS) else bword^SIGN),"independent actual directed RHS word")
        need(numeric>=guarded,"independent directed enclosure")
        add(c,"independent_directed_enclosure_comparisons")
        values={"O":original,"E":guarded,"D":numeric}
    for w in minus_a:
        need(w&ABS<=ONE,"independent finite unit-range coefficient")
        add(c,"independent_normal_word_checks")
    add(c,"independent_original_rows_decoded")
    return minus_a,values,strict
def primitive(value):
    if type(value) is bytes:
        return {"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest(),"hex":value.hex()}
    if type(value) is dict:return {k:primitive(v) for k,v in value.items()}
    if type(value) in (tuple,list):return [primitive(v) for v in value]
    return value
def verify(first_supports,raw_row,record_raw,record_proof,budget,count):
    need(set(first_supports)=={"O","E","D"},"three fixed layers")
    results={}
    for layer in ("O","E","D"):
        support=first_supports[layer];budget("independent_support",len(results))
        if support is None:
            results[layer]={"support_found":False,"feasibility_inferred":False}
            continue
        ids=support["rows"]
        need(support["layer"]==layer and type(ids) is list and len(ids) in (1,2)
             and len(set(ids))==len(ids),"bounded distinct original support")
        need((support["kind"]=="constant" and len(ids)==1) or
             (support["kind"]=="opposite" and len(ids)==2),"same selected support kind")
        originals=[raw_row(i) for i in ids]
        need([x["ordinal"] for x in originals]==ids,"exact original support order")
        record_raw(layer,{"selected":support,"original_rows":[primitive(x) for x in originals]})
        decoded=[decode(x,count) for x in originals]
        if len(ids)==1:
            need(all((w&ABS)==0 for w in decoded[0][0]),"independent constant normal")
            total=decoded[0][1][layer];strict=layer=="O" and decoded[0][2]
            add(count,"independent_constant_supports")
        else:
            a,b=decoded[0][0],decoded[1][0]
            need(any((w&ABS)==ONE for w in a) and any((w&ABS)==ONE for w in b),"independent unit infinity normals")
            for x,y in zip(a,b):
                need(((x&ABS)==0 and (y&ABS)==0) or (x^SIGN)==y,"opposite original words, signed zeros only normalized")
                add(count,"independent_opposition_word_checks")
            total=bounded(decoded[0][1][layer]+decoded[1][1][layer],32771,count)
            add(count,"independent_support_RHS_additions")
            strict=layer=="O" and (decoded[0][2] or decoded[1][2])
            add(count,"independent_opposite_supports")
        sign=(total.numerator>0)-(total.numerator<0)
        need(sign>0 or (sign==0 and strict),"independent exact algebraic contradiction")
        add(count,"independent_support_sign_checks")
        proof={"layer":layer,"kind":support["kind"],"original_rows":ids,
            "original_identities":[list(x["identity"]) for x in originals],
            "multipliers":[1]*len(ids),"RHS_sum_exact":{"numerator_hex":hex(total.numerator),
                "denominator_hex":hex(total.denominator)},"RHS_sum_sign":sign,
            "strict_OR":strict,"independently_verified":True,
            "multipliers_are_saved_HiGHS_marginals":False,
            "scope":"only this fixed layer; no-support in another layer proves no feasibility"}
        record_proof(layer,proof);results[layer]=proof
        add(count,"independently_verified_supports")
    need(count.get("independently_verified_supports",0)<=3
         and count.get("independent_original_rows_decoded",0)<=6
         and count.get("independent_normal_word_checks",0)<=882
         and count.get("independent_support_RHS_additions",0)<=3,"fixed independent verification caps")
    return results

