"""Independent stored-word implication replay; no primitive gcd/hash reliance."""
from fractions import Fraction as F
import math
import struct

ROWS,COMPARISONS,WIDTH,COLUMNS=18561,18251,155,311
ROW_BYTES=COLUMNS*8
TAU=F(1,1<<20)

def need(ok,message):
    if not ok:raise ValueError(message)

def rational_record(value):
    need(type(value) is dict and set(value)=={'numerator','denominator'},'exact ratio object')
    a,b=value['numerator'],value['denominator']
    need(type(a) is str and type(b) is str and 1<=len(a)<=4096 and 1<=len(b)<=4096,
         'bounded exact integer text')
    a,b=int(a),int(b);need(b>0,'positive denominator')
    return F(a,b)

def word_fraction(raw):
    value=struct.unpack('<d',raw)[0]
    need(math.isfinite(value),'independently finite stored word')
    n,d=value.as_integer_ratio()
    return F(n,d)

def verify_every_original_row(a,b,reduction,budget,emit_prefix):
    need(len(a)==ROWS*ROW_BYTES and len(b)==ROWS*8,'fixed original array extents')
    need(word_fraction(bytes([1])+bytes(7))==F(1,1<<1074),'subnormal word preservation')
    proofs=reduction['reduction_records'];kept=reduction['kept_original_row_indices']
    need(len(proofs)==COMPARISONS and kept==sorted(set(kept)) and
         all(type(i) is int and 0<=i<ROWS for i in kept),'complete unique original-row map')
    kept_set=set(kept)
    need(set(range(COMPARISONS,ROWS))<=kept_set,'every original epigraph preserved')
    counts={'original_rows_checked':0,'physical_values_checked':0,
        'independent_coordinate_equalities':0,'fraction_coordinate_products':0,
        'byte_equal_unit_multiplier_rows':0,'true_constants':0,
        'false_constants':0,'removed_nonzero_rows':0}
    witnessed_kept=set(range(COMPARISONS,ROWS))
    def physical(row):
        start=row*ROW_BYTES;raw=a[start:start+8*WIDTH]
        values=tuple(x[0] for x in struct.iter_unpack('<d',raw))
        need(len(values)==WIDTH and all(math.isfinite(v) for v in values),'finite complete physical row')
        return raw,values
    def rhs(row):
        start=row*ROW_BYTES
        return word_fraction(b[8*row:8*(row+1)])-TAU*word_fraction(a[start+155*8:start+156*8])
    for row,proof in enumerate(proofs):
        budget()
        if row%128==0:emit_prefix({'completed_original_rows':row,'counts':dict(counts)})
        need(proof['row_id']==row,'original row ID/order')
        raw,values=physical(row);counts['physical_values_checked']+=WIDTH
        zero=all(v==0.0 for v in values);r=rhs(row)
        if zero:
            kind='constant_true' if r>=0 else 'constant_false'
            need(proof['kind']==kind and rational_record(proof['effective_rhs_exact'])==r,
                 'independent full-zero-row classification')
            keep=kind=='constant_false'
            need(proof['kept']==keep and (row in kept_set)==keep,'false constant remains')
            counts['false_constants' if keep else 'true_constants']+=1
            if keep:witnessed_kept.add(row)
        else:
            need(proof['kind']=='nonzero','nonzero full row cannot be discarded as constant')
            representative=proof['representative']
            need(type(representative) is int and 0<=representative<COMPARISONS and
                 representative in kept_set,'original retained representative')
            multiplier=rational_record(proof['positive_multiplier_exact'])
            need(multiplier>0,'positive same-direction multiplier')
            other_raw,other_values=physical(representative)
            if multiplier==1 and raw==other_raw:
                counts['byte_equal_unit_multiplier_rows']+=1
            else:
                first=next((j for j,v in enumerate(other_values) if v!=0.0),None)
                need(first is not None,'nonzero representative')
                ratio=F.from_float(values[first])/F.from_float(other_values[first])
                need(ratio==multiplier,'independent ratio from original words')
                for left,right in zip(values,other_values):
                    need(F.from_float(left)==multiplier*F.from_float(right),
                         'each original coefficient maps exactly')
                    counts['fraction_coordinate_products']+=1
            counts['independent_coordinate_equalities']+=WIDTH
            slack=r-multiplier*rhs(representative)
            need(slack>=0 and rational_record(proof['effective_rhs_slack_exact'])==slack,
                 'independent exact fixed-tau implication')
            need(slack!=0 or representative<=row,'lowest original row on equal threshold')
            need(proof['kept']==(row==representative) and
                 (row in kept_set)==(row==representative),'representative membership')
            if row!=representative:counts['removed_nonzero_rows']+=1
            witnessed_kept.add(representative)
        counts['original_rows_checked']+=1
    budget()
    need(witnessed_kept==kept_set and counts['original_rows_checked']==COMPARISONS and
         counts['physical_values_checked']==COMPARISONS*WIDTH and
         counts['fraction_coordinate_products']<=COMPARISONS*WIDTH,'whole independent replay')
    emit_prefix({'completed_original_rows':COMPARISONS,'counts':dict(counts)})
    return {'schema':'v97-independent-original-word-row-replay-v1','passed':True,
        'counts':counts,'all_original_comparisons_replayed':True,
        'exact_fixed_tau_slice':str(TAU),'all_epigraph_rows_preserved':True,
        'no_hash_equality_assumed':True,'no_maximal_reduction_or_condition_number_claim':True,
        'raw_model_infeasibility_proved':False}
