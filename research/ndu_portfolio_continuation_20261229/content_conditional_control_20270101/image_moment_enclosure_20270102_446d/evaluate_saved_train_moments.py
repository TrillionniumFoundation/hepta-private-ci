#!/usr/bin/env python3
"""Exact-rational TRAIN summary bounds. No NumPy, tensors, model, or solver."""
from dataclasses import dataclass
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import sys
ROOT=Path(__file__).resolve().parent
RESULT_PIN="16cb14c779dc1c69e96eecaa6d952d90a01680631f041ed821ecd774c1b74d92"
FREEZE_PIN="e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4"
N=128
def two(e):
    return Q(2**e) if e>=0 else Q(1,2**(-e))
def rounded(q,mode="nearest"):
    """Exact binary64 quantizer, restricted to zero and normal results."""
    q=Q(q)
    if not q: return Q(0)
    neg=q<0; x=abs(q)
    e=x.numerator.bit_length()-x.denominator.bit_length()
    if x<two(e): e-=1
    if not -1022<=e<=1023: raise ValueError("outside supported normal range")
    step=two(e-52); scaled=x/step
    m,r=divmod(scaled.numerator,scaled.denominator)
    if mode=="nearest":
        m+=2*r>scaled.denominator or (2*r==scaled.denominator and m%2==1)
    elif mode=="down": m+=bool(r and neg)
    elif mode=="up": m+=bool(r and not neg)
    elif mode!="zero": raise ValueError("rounding mode")
    return (-1 if neg else 1)*m*step
def word(text):
    q=rounded(Q(str(text)))
    if Q.from_float(float(str(text)))!=q: raise ArithmeticError("JSON word disagreement")
    return q
def dec(q,up):
    with localcontext() as ctx:
        ctx.prec=65; ctx.rounding=ROUND_CEILING if up else ROUND_FLOOR
        return str(Decimal(q.numerator)/Decimal(q.denominator))
def ratio(q): return {"numerator":str(q.numerator),"denominator":str(q.denominator)}
@dataclass(frozen=True)
class I:
    lo: Q
    hi: Q
    def __post_init__(self):
        if self.lo>self.hi: raise ValueError("empty interval")
    def __add__(self,x):
        if not isinstance(x,I): x=I(Q(x),Q(x))
        return I(self.lo+x.lo,self.hi+x.hi)
    __radd__=__add__
    def __sub__(self,x):
        if not isinstance(x,I): x=I(Q(x),Q(x))
        return I(self.lo-x.hi,self.hi-x.lo)
    def scale(self,a):
        a=Q(a); return I(min(a*self.lo,a*self.hi),max(a*self.lo,a*self.hi))
    def square(self):
        return I(Q(0) if self.lo<=0<=self.hi else min(self.lo**2,self.hi**2),
                 max(self.lo**2,self.hi**2))
    def meet(self,x): return I(max(self.lo,x.lo),min(self.hi,x.hi))
    def expand(self,r): return I(self.lo-r,self.hi+r)
    def contains(self,x): return self.lo<=x<=self.hi
    def export(self):
        return {"lo":ratio(self.lo),"hi":ratio(self.hi),
          "lo_decimal_outward":dec(self.lo,False),"hi_decimal_outward":dec(self.hi,True),
          "width":ratio(self.hi-self.lo),"width_decimal_upper":dec(self.hi-self.lo,True)}
def gamma(k,e): return k*e/(1-k*e)
def total_bounds(mean,var,eps):
    if not -4<=mean<=-Q(1,4) or var<0: raise ValueError("support")
    g=gamma(127,eps)
    mu=I(mean/(1-g),mean/(1+g)).meet(I(Q(-4),-Q(1,4)))
    err=g*max(abs(mu.lo),abs(mu.hi))
    h=gamma(130,eps)
    variance=I(max(Q(0),var/(1+h)-err**2),var/(1-h))
    return mu,variance,{"gamma127":ratio(g),"gamma130":ratio(h),"center_error":ratio(err)}
def speech_words(losses,profile):
    if len(losses)!=64: raise ValueError("64 speech rows")
    atoms=[]
    for text in losses:
        x=word(text)
        if not 0<=x<=4: raise ValueError("speech support")
        if x and rounded(x/2)!=x/2: raise ValueError("observed halving is not exact")
        t=-Q(1,4)-x/2
        if profile=="round_to_nearest": y=rounded(t); atoms.append(I(y,y))
        else: atoms.append(I(rounded(t,"down"),rounded(t,"up")))
    return atoms
def one(row,profile,eps):
    mean=word(row["common_ndu"]["mean"]); var=word(row["common_ndu"]["variance"])
    mu,v,errors=total_bounds(mean,var,eps)
    ss=speech_words(row["per_example_mse"],profile)
    sa=sum(ss,I(Q(0),Q(0))).scale(Q(1,N))
    sb=sum((x.square() for x in ss),I(Q(0),Q(0))).scale(Q(1,N))
    a=(mu-sa).meet(I(Q(-2),-Q(1,8)))
    b=(v+mu.square()-sb).meet(I(Q(1,32),Q(8)))
    return a,b,{"mean_word":ratio(mean),"variance_word":ratio(var),"mean":mu.export(),
      "variance":v.export(),"speech_first":sa.export(),"speech_second":sb.export(),
      "image_first":a.export(),"image_second":b.export(),"roundoff":errors}
def profile_bounds(train,profile,eps):
    records={}; anchored_a=anchored_b=None
    any_mode=profile=="any_ieee_rounding"
    ka=two(-52) if any_mode else Q(0)
    kb=two(-49) if any_mode else Q(0)
    for name in ("original_summary","silence_summary"):
        a,b,rec=one(train[name],profile,eps); records[name]=rec
        if anchored_a is None: anchored_a,anchored_b=a,b
        else:
            # Each common_value call re-forms image atoms. Anchor to original.
            anchored_a=anchored_a.meet(a.expand(ka))
            anchored_b=anchored_b.meet(b.expand(kb))
    # A later legal call can use another IEEE rounding direction.
    a=anchored_a.expand(ka).meet(I(Q(-2),-Q(1,8)))
    b=anchored_b.expand(kb).meet(I(Q(1,32),Q(8)))
    da=(a.hi-a.lo)/2; db=(b.hi-b.lo)/2
    beta=word("0.1"); mh=word("1.02")-word("0.005")
    ev=db+8*da; ef=da+beta*ev/2; eu=ef/mh
    return {"profile":profile,"epsilon":ratio(eps),"cross_call_bridge":{"A":ratio(ka),"B":ratio(kb)},
      "original_call_A":anchored_a.export(),"original_call_B":anchored_b.export(),
      "reusable_image_A":a.export(),"reusable_image_B":b.export(),
      "reusable_midpoint_A":ratio((a.lo+a.hi)/2),"reusable_midpoint_B":ratio((b.lo+b.hi)/2),
      "image_only_uniform_error":{"delta_A":ratio(da),"delta_B":ratio(db),
          "variance":ratio(ev),"F":ratio(ef),"U":ratio(eu),"U_decimal_upper":dec(eu,True),
          "scope":"Only image moments. New speech/head, scalar-root and LP errors are additional."},
      "saved_training_rows":records}
def reduce_exact(xs,mode,style):
    xs=list(xs)
    if style=="reverse": xs.reverse()
    if style=="pairwise":
        while len(xs)>1:
            xs=[rounded(xs[j]+xs[j+1],mode) if j+1<len(xs) else xs[j]
                for j in range(0,len(xs),2)]
        return xs[0]
    s=Q(0)
    for x in xs: s=rounded(s+x,mode)
    return s
def controls():
    panels={"constant_quarter":[-Q(1,4)]*N,
      "support_endpoints":[Q(-4)]*64+[-Q(1,4)]*64,
      "adjacent_words":[-Q(1,4)-Q(i%7,2**54) for i in range(N)],
      "dyadic_spread":[-Q(1,4)-Q((i*37)%121,32) for i in range(N)]}
    records=[]
    for name,ys in panels.items():
        mu=sum(ys,Q(0))/N; v=sum(((x-mu)**2 for x in ys),Q(0))/N
        for mode in ("nearest","down","up","zero"):
            eps=two(-53) if mode=="nearest" else two(-52)
            for style in ("forward","reverse","pairwise"):
                m=reduce_exact(ys,mode,style)/N
                other="reverse" if style!="reverse" else "pairwise"
                c=reduce_exact(ys,mode,other)/N
                ds=[rounded(x-c,mode) for x in ys]
                vs=[rounded(x*x,mode) for x in ds]
                vh=reduce_exact(vs,mode,style)/N
                mi,vi,_=total_bounds(m,vh,eps)
                if not mi.contains(mu) or not vi.contains(v): raise AssertionError((name,mode,style))
                records.append({"panel":name,"mode":mode,"mean_order":style,
                    "variance_center_order":other,"exact_mean_and_variance_enclosed":True})
    # Known image losses can produce different image words in separate calls.
    image_losses=[Q(1,64)+Q(i,2**58) for i in range(64)]
    cases=[]
    for first_mode,second_mode in (("nearest","nearest"),("down","up"),("up","down"),("zero","down")):
        rows={}; image_atoms={}
        for name,mode,loss in (("original_summary",first_mode,Q(1,32)),
                               ("silence_summary",second_mode,Q(1,64))):
            im=[rounded(-Q(1,4)-x,mode) for x in image_losses]; image_atoms[name]=im
            ys=im+[rounded(-Q(1,4)-loss/2,mode)]*64
            m=reduce_exact(ys,mode,"forward")/N
            c=reduce_exact(ys,mode,"reverse")/N
            vv=reduce_exact([rounded(rounded(x-c,mode)**2,mode) for x in ys],mode,"pairwise")/N
            rows[name]={"common_ndu":{"mean":repr(float(m)),"variance":repr(float(vv))},
                        "per_example_mse":[repr(float(loss))]*64}
        p="round_to_nearest" if first_mode==second_mode=="nearest" else "any_ieee_rounding"
        out=profile_bounds(rows,p,two(-53) if p=="round_to_nearest" else two(-52))
        for target in ("original_call","reusable_image"):
            aa=out[target+"_A"]; bb=out[target+"_B"]
            a=I(Q(int(aa["lo"]["numerator"]),int(aa["lo"]["denominator"])),
                Q(int(aa["hi"]["numerator"]),int(aa["hi"]["denominator"])))
            b=I(Q(int(bb["lo"]["numerator"]),int(bb["lo"]["denominator"])),
                Q(int(bb["hi"]["numerator"]),int(bb["hi"]["denominator"])))
            ims=[image_atoms["original_summary"]] if target=="original_call" else list(image_atoms.values())
            for im in ims:
                if not a.contains(sum(im,Q(0))/N) or not b.contains(sum((x*x for x in im),Q(0))/N):
                    raise AssertionError("image moment recovery")
        cases.append({"original_mode":first_mode,"silence_mode":second_mode,
                      "anchored_and_reusable_moments_enclosed":True})
    return {"two_pass_count":len(records),"cross_call_image_count":len(cases),
            "two_pass_records":records,"cross_call_image_records":cases}
def main():
    raw=(ROOT/"originals"/"RESULT.json").read_bytes()
    freeze=(ROOT/"originals"/"SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=RESULT_PIN or hashlib.sha256(freeze).hexdigest()!=FREEZE_PIN:
        raise ValueError("fixed input bytes")
    data=json.loads(raw,parse_float=str)
    if data["source_freeze_sha256"]!=FREEZE_PIN: raise ValueError("source result linkage")
    train=data["baselines"]["train"]
    out={"schema":"m02.saved-train-image-moment-enclosure.v1",
      "result_sha256":RESULT_PIN,"freeze_sha256":FREEZE_PIN,
      "numpy_tag":"v2.3.5","numpy_methods_blob":"21ad7900016b5f97f3c084ea21829dfa7b62de98",
      "arithmetic_model":"Binary64 two-pass variance; each reduction consumes each term once; basic operations correctly rounded.",
      "original_numpy_binary_or_fp_environment_attested":False,"source_mathematical_bound_only":True,
      "new_model_calls":0,"new_solver_calls":0,"new_roots":0,"private_tensor_reads":0,
      "validation_or_test_used_for_bounds":False,"unknown_image_atom_words_recovered":False,
      "macro_blockers_closed":False,
      "profiles":[profile_bounds(train,"round_to_nearest",two(-53)),
                  profile_bounds(train,"any_ieee_rounding",two(-52))],
      "controls":controls(),"script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
      "python_version":sys.version}
    dest=ROOT/"RESULT_SAVED_TRAIN_MOMENTS.json"
    dest.write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"status":"completed","path":str(dest),"bytes":dest.stat().st_size,
      "sha256":hashlib.sha256(dest.read_bytes()).hexdigest(),
      "two_pass_controls":out["controls"]["two_pass_count"],
      "cross_call_controls":out["controls"]["cross_call_image_count"],
      "profiles":[{"name":p["profile"],
        "A":{k:v for k,v in p["reusable_image_A"].items() if "decimal" in k},
        "B":{k:v for k,v in p["reusable_image_B"].items() if "decimal" in k},
        "image_only_U_error":p["image_only_uniform_error"]["U_decimal_upper"]} for p in out["profiles"]]},
      ensure_ascii=False,indent=2))
if __name__=="__main__": main()
