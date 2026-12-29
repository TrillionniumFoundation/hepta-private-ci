"""Exact dyadic margins and conditional arithmetic bounds; no F32 inference."""
from fractions import Fraction as Q
import struct
import numpy as np
from f32_contract import LABELS, J, MATH_CAP

U=Q(1,1<<24)
GAMMA=17*U/(1-17*U)
OMEGA=Q(33,1<<150)/(1-17*U)

class Work:
    def __init__(self,gate):
        self.gate=gate;self.attempted=0;self.completed=0;self.bits=0
    def value(self,x):
        if type(x) is not Q:raise TypeError("Exact Fraction only")
        bits=max(abs(x.numerator).bit_length(),x.denominator.bit_length())
        self.bits=max(self.bits,bits)
        if bits>4096:raise ValueError("Exact arithmetic 4096-bit gate")
        return x
    def op(self,name,a,b):
        self.attempted+=1
        if self.attempted>MATH_CAP:raise RuntimeError("Named exact-arithmetic attempt bound")
        if self.attempted%128==1:self.gate()
        self.value(a);self.value(b)
        if name=="add":v=a+b
        elif name=="sub":v=a-b
        elif name=="mul":v=a*b
        else:raise ValueError("Named exact operation")
        self.completed+=1
        return self.value(v)
    def record(self):
        return {"named_Q_attempted":self.attempted,"named_Q_completed":self.completed,
                "maximum_result_bits":self.bits,"named_Q_cap":MATH_CAP,
                "scope":"Only explicit add/sub/mul wrappers; parsing, comparisons and integer RN reference separately counted/bounded"}

def qword(raw,bits):
    if bits==64:
        u=struct.unpack("<Q",raw)[0];e=(u>>52)&2047;m=u&((1<<52)-1);sign=-1 if u>>63 else 1
        if e==2047:raise ValueError("Finite F64 word")
        if e:m|=1<<52;power=e-1023-52
        else:power=-1074
    elif bits==32:
        u=struct.unpack("<I",raw)[0];e=(u>>23)&255;m=u&((1<<23)-1);sign=-1 if u>>31 else 1
        if e==255:raise ValueError("Finite F32 word")
        if e:m|=1<<23;power=e-127-23
        else:power=-149
    else:raise ValueError("Word width")
    return Q(sign*m*(1<<power)) if power>=0 else Q(sign*m,1<<(-power))

def rows(array,bits):
    width=bits//8
    if type(array) is not np.ndarray or array.dtype.str!=("<f8" if bits==64 else "<f4"):
        raise ValueError("Exact source precision")
    raw=array.tobytes(order="C")
    return tuple(qword(raw[k:k+width],bits) for k in range(0,len(raw),width))

def certificate(role,x,w,b,X,W,B,actual,work,retain):
    """Actual return is retained by the caller; each completed row also retained here."""
    if (x.shape!=(8,16) or w.shape!=(16448,16) or b.shape!=(16448,)
            or X.shape!=x.shape or W.shape!=w.shape or B.shape!=b.shape
            or actual.shape!=(8,64,257)):
        raise ValueError("Full original text layout required")
    xs=rows(x,64);Xs=rows(X,32)
    # Only selected j1/ASCII94 exact certificates; full head inference is separate.
    ww=rows(w[257+33:257+127],64);bb=rows(b[257+33:257+127],64)
    WW=rows(W[257+33:257+127],32);BB=rows(B[257+33:257+127],32)
    acts=rows(actual[:,J,33:127],32)
    add=lambda a,b:work.op("add",a,b)
    sub=lambda a,b:work.op("sub",a,b)
    mul=lambda a,b:work.op("mul",a,b)
    done=[];minimum_old=[];minimum_quantized=[];lower_storage=[];lower_quantized=[]
    actual_margins=[];point_all=True
    try:
        for i in range(8):
            work.gate()
            a=[];q=[];storage=[];errors=[];point=[]
            for c in range(94):
                aa=bb[c];qq=BB[c];scale=abs(BB[c])
                feature_error=Q();weight_error=Q()
                for j in range(16):
                    xv,xq=xs[i*16+j],Xs[i*16+j]
                    wv,wq=ww[c*16+j],WW[c*16+j]
                    aa=add(aa,mul(xv,wv))
                    product=mul(xq,wq)
                    qq=add(qq,product);scale=add(scale,abs(product))
                    feature_error=add(feature_error,abs(mul(wv,sub(xq,xv))))
                    weight_error=add(weight_error,abs(mul(xq,sub(wq,wv))))
                bias_error=abs(sub(BB[c],bb[c]))
                split=add(add(feature_error,weight_error),bias_error)
                signed=sub(qq,aa);err=add(mul(GAMMA,scale),OMEGA)
                observed=acts[i*94+c];residual=abs(sub(observed,qq))
                if abs(signed)>split:raise AssertionError("Exact storage triangle inequality")
                a.append(aa);q.append(qq);errors.append(err)
                storage.append({"feature":feature_error,"weight":weight_error,"bias":bias_error,
                    "sum_bound":split,"exact_signed_change":signed})
                point.append({"code":c+33,"actual_F32_exact_value":observed,
                    "absolute_error_to_quantized_real":residual,"conditional_error_bound":err,
                    "point_residual_within_bound":residual<=err})
                point_all=point_all and residual<=err
            t=LABELS[i]-33;comparisons=[]
            for c in range(94):
                if c==t:continue
                m=sub(a[t],a[c]);qm=sub(q[t],q[c]);err=add(errors[t],errors[c])
                sl=sub(sub(m,add(storage[t]["sum_bound"],storage[c]["sum_bound"])),err)
                ql=sub(qm,err);am=sub(acts[i*94+t],acts[i*94+c])
                comparisons.append({"competitor":c+33,"original_real_margin":m,
                    "quantized_real_margin":qm,"storage_split_margin_lower":sl,
                    "quantized_margin_lower":ql,"actual_F32_word_margin":am})
                minimum_old.append(m);minimum_quantized.append(qm)
                lower_storage.append(sl);lower_quantized.append(ql);actual_margins.append(am)
            row={"row":i,"label":LABELS[i],"original_exact_logits94":tuple(a),
                 "quantized_exact_logits94":tuple(q),"storage94":tuple(storage),
                 "pointwise94":tuple(point),"comparisons93":tuple(comparisons),
                 "actual_argmax":33+max(range(94),key=lambda k:acts[i*94+k])}
            done.append(row)
            retain("f32_"+role+"_exact_row_"+str(i),row)
    finally:
        # No deadline check before saving already completed mathematical rows/counters.
        retain("f32_"+role+"_exact_prefix",{"rows_completed":len(done),"work":work.record()})
    return {"role":role,"rows":tuple(done),"exact_logits":752,"margin_pairs":744,
        "minimum_original_real_margin":min(minimum_old),
        "minimum_quantized_real_margin":min(minimum_quantized),
        "minimum_storage_split_lower":min(lower_storage),
        "minimum_quantized_lower":min(lower_quantized),
        "minimum_actual_F32_margin":min(actual_margins),
        "storage_split_conditionally_positive":min(lower_storage)>0,
        "quantized_conditionally_positive":min(lower_quantized)>0,
        "actual_all_fixed_labels":all(r["actual_argmax"]==r["label"] for r in done),
        "all_actual_point_residuals_within_conditional_bound":point_all,
        "gamma17":GAMMA,"underflow_absolute_per_logit":OMEGA,
        "conditional_only":True,"arbitrary_BLAS_proved":False,
        "full_400_F32_claim":False,"work_after":work.record()}
