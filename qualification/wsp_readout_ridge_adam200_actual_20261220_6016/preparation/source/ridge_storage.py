"""One exact paired-head split and one storage point per fixed endpoint.

Only the scalar RN bridge uses Fraction.  Zero-delta coordinates inherit both
original F64 words literally; every other edited word has one RN32 conversion.
"""
import math
import struct
import sys
from fractions import Fraction


def need(ok, why):
    if not ok:
        raise ArithmeticError(why)


def lift_f32_word(word):
    need(type(word) is int and 0<=word<1<<32,"one F32 word")
    sign,exponent,fraction=(word>>31)<<63,(word>>23)&255,word&0x7fffff
    need(exponent!=255,"finite RN32 word")
    if exponent:
        return sign|((exponent+896)<<52)|(fraction<<29)
    if fraction==0:
        return sign
    length=fraction.bit_length()
    return sign|((length+873)<<52)|((fraction-(1<<(length-1)))<<(53-length))


def freeze_once(exact, quantizer, p, point, op, arm, sink):
    need(arm in ("DIRECT","ADAM"),"two fixed endpoint identities")
    key=arm+"_storage_intents"
    op.c[key]=op.c.get(key,0)+1
    need(op.c[key]==1,"no second storage attempt")
    n,d=point
    need(len(n)==8 and d>0,"complete exact delta")
    need(sys.getprofile() is None,"no prior scalar observer")
    fraction_code=Fraction.__new__.__code__
    def observer(frame,event,arg):
        if event=="call" and frame.f_code is fraction_code:
            name="scalar_storage_Fraction_constructor_calls"
            op.c[name]=op.c.get(name,0)+1
            need(op.c[name]<=8192,"fixed scalar constructor ceiling")
        if event=="return" and frame.f_code is fraction_code and type(arg) is Fraction:
            bits=max(abs(arg.numerator).bit_length(),arg.denominator.bit_length())
            op.c["scalar_Fraction_max_observed_bits"]=max(op.c.get("scalar_Fraction_max_observed_bits",0),bits)
            need(bits<=131072,"scalar returned Fraction magnitude ceiling")
        if event=="c_call" and arg is math.gcd:
            name="scalar_storage_actual_gcd_calls"
            op.c[name]=op.c.get(name,0)+1
            need(op.c[name]<=8192,"fixed scalar gcd ceiling")
        if event=="c_call" and arg is divmod:
            name="scalar_storage_actual_divmod_calls"
            op.c[name]=op.c.get(name,0)+1
            need(op.c[name]<=256,"scalar phase includes normalization and RN divmods")
    words=list(p["a_words"]);records=[]
    op.begin("literal_storage_"+arm)
    sys.setprofile(observer)
    try:
        for coordinate,j in enumerate(exact.ACTIVE):
            op.check()
            for side,indices,original in ((0,exact.ROW0,p["a0"]),(1,exact.ROW1,p["a1"])):
                index=indices[j]
                if n[coordinate]==0:
                    item={"coordinate":j,"side":side,"flat_index":index,
                          "mode":"ORIGINAL_WORD_INHERITED_ZERO_DELTA",
                          "original_F64_word":"%016x"%words[index],"RN32_calls":0}
                    records.append(item);sink("STORAGE_WORD",{"arm":arm,**item})
                    op.c["zero_delta_original_word_inheritances"]=op.c.get("zero_delta_original_word_inheritances",0)+1
                    continue
                old_n,old_d=original[j]
                base=op.mul(op.shift(old_n,1),d)
                delta=op.shift(n[coordinate],old_d)
                numerator=op.sub(base,delta) if side==0 else op.add(base,delta)
                denominator=op.shift(d,old_d+1)
                common=op.gcd(numerator,denominator)
                numerator,denominator=op.div(numerator,common),op.div(denominator,common)
                need(abs(numerator).bit_length()<=40000 and denominator.bit_length()<=40000,
                     "frozen scalar RN bridge input bound")
                value=Fraction(numerator,denominator)
                item={"coordinate":j,"side":side,"flat_index":index,
                      "mode":"ONE_DIRECT_RATIONAL_RN32","original_F64_word":"%016x"%words[index],
                      "target_numerator":exact.integer_record(numerator),
                      "target_denominator":exact.integer_record(denominator),"exact_zero_sign":"+0"}
                op.c["RN32_value_intents"]=op.c.get("RN32_value_intents",0)+1
                need(op.c["RN32_value_intents"]<=32,"at most sixteen words per two fixed endpoints")
                try:
                    word=quantizer.round_rational_to_f32(value,zero_sign=0)
                except OverflowError as error:
                    failure={"arm":arm,"status":"NO_FINITE_F32_ENDPOINT","at":item,
                             "completed_words":records,"error":str(error),
                             "replacement_point_or_retry":False}
                    sink("STORAGE_OVERFLOW",failure)
                    return None,failure
                op.c["RN32_values_returned"]=op.c.get("RN32_values_returned",0)+1
                op.c["independent_RN32_verifier_intents"]=op.c.get("independent_RN32_verifier_intents",0)+1
                need(quantizer.verify_rational_nearest_even(value,word,zero_sign=0) is True,
                     "independent adjacent-value and even-tie RN32 check")
                op.c["independent_RN32_verifier_returns"]=op.c.get("independent_RN32_verifier_returns",0)+1
                magnitude=word&0x7fffffff
                op.c["independent_neighbor_comparisons_completed"]=op.c.get("independent_neighbor_comparisons_completed",0)+int(magnitude>0)+int(magnitude<0x7f7fffff)
                lifted=lift_f32_word(word)
                op.c["F32_to_F64_integer_lifts"]=op.c.get("F32_to_F64_integer_lifts",0)+1
                words[index]=lifted
                item.update(stored_F32_word="%08x"%word,lifted_F64_word="%016x"%lifted,
                            independent_nearest_even_verified=True)
                records.append(item);sink("STORAGE_WORD",{"arm":arm,**item})
        drift=[]
        for j in range(9):
            left=exact.decode_f64(words[exact.ROW0[j]],op)
            right=exact.decode_f64(words[exact.ROW1[j]],op)
            old0,old1=p["a0"][j],p["a1"][j]
            power=max(x[1] for x in (left,right,old0,old1))
            new_sum=op.add(op.shift(left[0],power-left[1]),op.shift(right[0],power-right[1]))
            old_sum=op.add(op.shift(old0[0],power-old0[1]),op.shift(old1[0],power-old1[1]))
            change=op.sub(new_sum,old_sum)
            drift.append({"coordinate":j,"common_change_numerator":exact.integer_record(change),
                          "common_change_denominator_power2":power+1,"unchanged":change==0})
            op.c["stored_common_coordinate_checks"]=op.c.get("stored_common_coordinate_checks",0)+1
        flat=struct.pack("<368Q",*words)
        report={"arm":arm,"status":"LITERAL_ENDPOINT_READY","values":records,
                "ideal_point":exact.point_record(point),"stored_common_drift":drift,
                "common_exactly_preserved":all(row["unchanged"] for row in drift),
                "original_and_stored_word_identity":flat==p["a_raw"],
                "direct_rational_not_via_F64":True,"nonzero_underflow_sign_preserved":True,
                "zero_delta_preserves_original_signed_zero":True,
                "all18_original_readout_words":["%016x"%p["a_words"][j] for j in exact.ROW0+exact.ROW1],
                "all18_stored_readout_words":["%016x"%words[j] for j in exact.ROW0+exact.ROW1]}
        sink("STORAGE_COMPLETE",report)
        op.c[arm+"_storage_returns"]=1
        return flat,report
    finally:
        sys.setprofile(None)
        op.end()
