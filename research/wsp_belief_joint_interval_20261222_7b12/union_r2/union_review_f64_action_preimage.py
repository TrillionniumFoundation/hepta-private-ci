"""Finite F64 preimage for the six-action decoder, independent of any model.

The result is a closed interval of representable probabilities, not an exact
real-arithmetic score interval. Each pairwise predicate is monotone because
round-to-nearest multiplication/subtraction preserve order. No exp/logit or
model forward occurs here; the neural GEMV and sigmoid need separate validation.
"""
import hashlib,json,math,struct,sys,time
from fractions import Fraction as F
from pathlib import Path

ONE_WORD=0x3ff0000000000000
SLOPES=(0,0,0,0,-2,2)
def value(word):return struct.unpack("<d",struct.pack("<Q",word))[0]
def word(x):return struct.unpack("<Q",struct.pack("<d",0. if x==0 else x))[0]
def scores(fixed,p):return [*fixed,1.-2.*p,2.*p-1.]
def first(fixed,legal,p):return max((i for i in range(6) if legal[i]),key=lambda i:scores(fixed,p)[i])

def action_preimage(fixed,legal,target):
    if len(fixed)!=4 or len(legal)!=6 or not any(legal) or not 0<=target<6 or not legal[target]:
        raise ValueError("valid four fixed scores, six legality flags, legal target required")
    if not all(math.isfinite(float(q)) for q in fixed):
        raise ValueError("finite fixed scores required")
    fixed=tuple(float(x) for x in fixed)
    low,high=0,ONE_WORD
    for other in range(6):
        if other==target or not legal[other]:
            continue
        strict=other<target
        def allowed(index):
            s=scores(fixed,value(index))
            return s[target]>s[other] if strict else s[target]>=s[other]
        direction=SLOPES[target]-SLOPES[other]
        if direction==0:
            if not allowed(low):return None
        elif direction>0:
            if not allowed(high):return None
            left,right=low,high
            while left<right:
                middle=(left+right)//2
                if allowed(middle):right=middle
                else:left=middle+1
            low=left
        else:
            if not allowed(low):return None
            left,right=low,high
            while left<right:
                middle=(left+right+1)//2
                if allowed(middle):left=middle
                else:right=middle-1
            high=left
        if low>high:return None
    assert first(fixed,legal,value(low))==first(fixed,legal,value(high))==target
    if low>0:assert first(fixed,legal,value(low-1))!=target
    if high<ONE_WORD:assert first(fixed,legal,value(high+1))!=target
    return value(low),value(high)

def qualify(output):
    wall,cpu=time.monotonic(),time.process_time()
    fixed_cases=[[0.,.98,-1.,-1.],[0.,0.,0.,0.],[0.,-1.,-1.,-1.],
                 [0.,.25,.25,-.1],[0.,1.,-1.,2.]]
    masks=[[True]*6,[False,True,False,False,True,True],
           [True,False,False,False,True,False],[True,False,False,False,False,True],
           [False,False,False,False,True,True]]
    probes=[0.,math.nextafter(0.,1.),.01,.1,.25,math.nextafter(.5,0.),.5,
            math.nextafter(.5,1.),.75,math.nextafter(1.,0.),1.]
    checks=intervals=empty=0
    for fixed in fixed_cases:
        for legal in masks:
            for target in range(6):
                if not legal[target]:continue
                bounds=action_preimage(fixed,legal,target);intervals+=1
                more=list(probes)
                if bounds is not None:
                    lo,hi=bounds
                    more.extend([lo,hi])
                    if lo>0:more.append(math.nextafter(lo,-math.inf))
                    if hi<1:more.append(math.nextafter(hi,math.inf))
                else:empty+=1
                for p in more:
                    inside=bounds is not None and bounds[0]<=p<=bounds[1]
                    assert inside==(first(fixed,legal,p)==target)
                    checks+=1
    p=.01;fixed=[0.,.98,-1.,-1.];legal=[True]*6
    actual=action_preimage(fixed,legal,1)
    real_lower=(F(1)-F(.98))/2
    assert first(fixed,legal,p)==1 and F(p)<real_lower and actual[0]<=p<=actual[1]
    source=Path(__file__).read_bytes()
    result={"schema":"hepta.wsp.f64-action-preimage-review.v1","passed":True,
      "interval_cases":intervals,"empty_cases":empty,"sampled_membership_checks":checks,
      "endpoint_and_adjacent_action_checks":True,"model_forward_calls":0,"gradient_steps":0,
      "confirmation_records_read":0,"new_scientific_data":False,
      "source_sha256":hashlib.sha256(source).hexdigest(),
      "counterexample":{"parent":p,"fixed_q":fixed,"actual_parent_action":1,
        "real_action_lower":str(real_lower),"parent_exact":str(F(p)),
        "analytic_lower_minus_parent":str(real_lower-F(p)),
        "real_action_brier_singleton_empty":True,"actual_f64_interval":list(actual),
        "actual_identity_retained":True},
      "scope":"actual six-action F64 decoder only; separate sigmoid/GEMV/full Actor validation remains required",
      "cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-wall}
    with Path(output).open("x") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":qualify(sys.argv[1])
