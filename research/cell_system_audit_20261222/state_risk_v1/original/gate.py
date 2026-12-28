"""Affine supervised gate. Execution inputs are only obs_q24[4] and frozen head.

No payload, time, state, event label, history or target can enter predict().
Exact Q24 shadow follows fixed HIA contract: bias*Q + sum(w*x), ONE final
toward-zero division. It is not a native call or a complete actions+2 ABI frame.
"""
import math
from fractions import Fraction
import numpy as np
Q=1<<24
LIMIT=8*Q
ALPHA=.001

def checked_observation(obs_q24):
    raw=np.asarray(obs_q24)
    if raw.dtype.kind not in "iu" or raw.ndim not in (2,3) or raw.shape[-1]!=4 or any(n==0 for n in raw.shape):
        raise ValueError("nonempty integer observation array [...,4] required")
    if np.any(raw<-(1<<31)) or np.any(raw>(1<<31)-1):
        raise ValueError("measured observation outside int32 domain")
    return raw.astype(np.int32,copy=False)
def checked_float_parameters(weight,bias):
    w=np.asarray(weight); b=np.asarray(bias)
    if w.dtype!=np.float64 or b.dtype!=np.float64 or w.shape!=(3,4) or b.shape!=(3,):
        raise ValueError("frozen binary64 affine head shapes required")
    if not np.isfinite(w).all() or not np.isfinite(b).all():
        raise ValueError("nonfinite frozen affine head")
    return w,b
def checked_integer_parameters(weight,bias):
    w=np.asarray(weight); b=np.asarray(bias)
    if w.dtype.kind not in "iu" or b.dtype.kind not in "iu" or w.shape!=(3,4) or b.shape!=(3,):
        raise ValueError("integer affine head shapes required")
    if any(np.any(a<-(1<<62)) or np.any(a>(1<<62)-1) for a in (w,b)):
        raise ValueError("Q24 head storage range")
    return w.astype(np.int64,copy=False),b.astype(np.int64,copy=False)
def checked_head(head):
    w,b=checked_float_parameters(head["weight"],head["bias"])
    wq,bq=checked_integer_parameters(head["weight_q24"],head["bias_q24"])
    if max(float(np.max(np.abs(w))),float(np.max(np.abs(b))))*Q>=2**62:
        raise ValueError("float head cannot be safely rounded to Q24 storage")
    if not np.array_equal(wq,np.rint(w*Q).astype(np.int64)) or not np.array_equal(bq,np.rint(b*Q).astype(np.int64)):
        raise ValueError("Q24 parameters must equal nearest-even frozen binary64 parameters")
    return w,b,wq,bq

def fit_affine(obs_q24,training_label):
    x=checked_observation(obs_q24).astype(np.float64)/Q
    y=np.asarray(training_label)
    if y.dtype.kind not in "iu" or y.shape!=(1536,) or np.any(y>2) or np.any(y<0):
        raise ValueError("integer training labels 0..2, shape1536 required")
    y=y.astype(np.uint8)
    if x.shape!=(1536,4) or np.bincount(y,minlength=3).tolist()!=[512,512,512]:
        raise ValueError("frozen training shape/balance")
    mean=x.mean(axis=0); std=x.std(axis=0,ddof=0)
    if not np.isfinite(x).all() or np.any(std<=0):
        raise ArithmeticError("invalid training standardization")
    design=np.column_stack(((x-mean)/std,np.ones(len(x))))
    target=np.eye(3,dtype=np.float64)[y]
    gram=design.T@design
    cross=design.T@target
    penalty=np.diag([ALPHA]*4+[0.])
    beta=np.linalg.solve(gram+penalty,cross)  # sole fit; no search/refit
    weight=beta[:4].T/std[None,:]
    bias=beta[4]-weight@mean
    if not np.isfinite(weight).all() or not np.isfinite(bias).all():
        raise ArithmeticError("nonfinite fitted head")
    if max(float(np.max(np.abs(weight))),float(np.max(np.abs(bias))))*Q>=2**62:
        raise ArithmeticError("Q24 parameter storage range")
    return {"mean":mean,"std":std,"beta":beta,"gram":gram,"cross":cross,
            "weight":weight,"bias":bias,
            "weight_q24":np.rint(weight*Q).astype(np.int64),
            "bias_q24":np.rint(bias*Q).astype(np.int64)}

def scores_float_ordered(obs_q24,weight,bias):
    """Four separate float64 multiply+add stages, no unspecified BLAS reduction."""
    raw=checked_observation(obs_q24)
    weight,bias=checked_float_parameters(weight,bias)
    x=raw.reshape(-1,4).astype(np.float64)/Q
    out=np.broadcast_to(np.asarray(bias,dtype=np.float64),(len(x),3)).copy()
    for j in range(4):
        out=out+x[:,j,None]*weight[None,:,j]
    return out.reshape(raw.shape[:-1]+(3,))

def scores_q24(obs_q24,weight_q24,bias_q24):
    raw=checked_observation(obs_q24)
    weight_q24,bias_q24=checked_integer_parameters(weight_q24,bias_q24)
    x=raw.reshape(-1,4).astype(np.int64)
    # Python-integer bound ensures all int64 multiply/add intermediates fit.
    bound=int(np.max(np.abs(bias_q24)))*Q
    bound+=4*int(np.max(np.abs(weight_q24)))*int(np.max(np.abs(x)))
    if bound>=2**63:
        raise ArithmeticError("unsafe int64 shadow; no clipping or saturation")
    acc=np.broadcast_to(bias_q24[None,:]*Q,(len(x),3)).copy()
    for j in range(4):
        acc=acc+x[:,j,None]*weight_q24[None,:,j]
    out=np.where(acc>=0,acc//Q,-((-acc)//Q))
    return out.reshape(raw.shape[:-1]+(3,))

def margin_certificate(obs_q24,head,scores_float):
    """Certify numerical winner parity, not true-event accuracy.

    Q24 coefficient nearest rounding contributes
        E_Q=(sum_j |xq_j|+3Q)/(2Q^2)
    to each row: four weight errors, bias error, one final truncation.
    The evaluated float64 row has a separate gamma_8 absolute error budget.
    Every competing class is checked with outward-rounded bounds/differences.
    Underlying ideal coefficients are the exact rationals of saved float64s.
    """
    raw=checked_observation(obs_q24)
    x=raw.reshape(-1,4).astype(np.float64)/Q
    f=scores_float.reshape(-1,3)
    w,b,_,_=checked_head(head)
    # Coefficients >=2^-900 lie on a 2^-952 binary64 lattice; multiplying
    # Q24 x gives a 2^-976 lattice. Nonzero products and cancellation results
    # remain normal. This is a numeric-range check, not a hardware fenv audit.
    nz=np.abs(np.r_[w.ravel(),b])
    safe=bool(np.all(nz[nz>0]>=2.**-900) and
              np.finfo(np.float64).nmant==52 and np.isfinite(f).all())
    up=lambda z: np.nextafter(z,np.inf)
    magnitude=np.broadcast_to(np.abs(b),(len(x),3)).copy()
    for j in range(4):
        product=up(np.abs(x[:,j,None])*np.abs(w[None,:,j]))
        magnitude=up(magnitude+product)
    u=2.**-53
    gamma=math.nextafter((8*u)/(1-8*u),math.inf)
    e_float=up(gamma*magnitude)
    absq=np.abs(raw.reshape(-1,4).astype(np.int64)).sum(axis=1)
    # These small integers / powers of two are exactly representable here.
    e_quant=(absq+3*Q).astype(np.float64)/(2*Q*Q)
    total=up(e_float+e_quant[:,None])
    winner=np.argmax(f,axis=1)
    rows=np.arange(len(f))
    gap=np.nextafter(f[rows,winner,None]-f,-np.inf)
    budget=up(total[rows,winner,None]+total)
    checks=(gap>budget)
    checks[rows,winner]=True
    certified=checks.all(axis=1)&safe
    return {"certified":certified.reshape(raw.shape[:-1]),
            "quant_error_bound":e_quant.reshape(raw.shape[:-1]),
            "float_error_bound":e_float.reshape(raw.shape[:-1]+(3,)),
            "certificate_numeric_assumptions_checked":safe,
            "rounding_environment_assumption":"IEEE binary64 round-to-nearest; no FTZ/reassociation"}

def predict(obs_q24,head):
    """Only observation + frozen head; labels/payload/state cannot enter."""
    raw=checked_observation(obs_q24)
    if raw.shape[-1]!=4:
        raise ValueError("four measured input channels required")
    checked_head(head)
    sf=scores_float_ordered(raw,head["weight"],head["bias"])
    sq=scores_q24(raw,head["weight_q24"],head["bias_q24"])
    af=np.argmax(sf,axis=-1).astype(np.uint8)
    aq=np.argmax(sq,axis=-1).astype(np.uint8)
    order=np.sort(sq,axis=-1)
    gap=order[...,-1]-order[...,-2]
    conservative=np.where(gap<=Q//8,0,aq).astype(np.uint8)
    # Known generative centroids are a declared prior, not learned information.
    a=np.asarray([[1.,0.],[0.,1.],[.5,-.5],[.5,.5]])
    mu=np.asarray([[-.75,-.75],[.75,-.75],[-.75,.75]])
    cw=mu@a.T; cb=-.5*np.sum(cw*cw,axis=1)
    sc=scores_float_ordered(raw,cw,cb)
    actions={"learned_float":af,"learned_q24":aq,
       "learned_margin_hold_q24":conservative,
       "fixed_centroid":np.argmax(sc,axis=-1).astype(np.uint8),
       "always_hold":np.zeros(raw.shape[:-1],dtype=np.uint8)}
    cert=margin_certificate(raw,head,sf)
    return {"actions":actions,"certified":cert["certified"],
            "float_scores":sf,"q24_scores":sq,
            "q24_gap":gap,"quant_error_bound":cert["quant_error_bound"],
            "float_error_bound":cert["float_error_bound"],
            "certificate_numeric_assumptions_checked":cert["certificate_numeric_assumptions_checked"],
            "abi_range":{"input_abs_q24_max":int(np.max(np.abs(raw.astype(np.int64)))),
               "weight_abs_q24_max":int(np.max(np.abs(head["weight_q24"]))),
               "bias_abs_q24_max":int(np.max(np.abs(head["bias_q24"]))),
               "output_abs_q24_max":int(np.max(np.abs(sq))),
               "limit_q24":LIMIT,
               "score_rows":3,"full_native_rows_if_actions_3":5,
               "actual_native_calls":0}}

def head_report(head):
    """Exact L1 / squared-L2 norms of IEEE coefficients, plus readable values."""
    w,_,_,_=checked_head(head)
    fq=[[Fraction.from_float(float(v)) for v in row] for row in w]
    def norms(row):
        l1=sum(map(abs,row),Fraction(0))
        l2sq=sum((v*v for v in row),Fraction(0))
        return {"l1_exact":str(l1),"l1_float":float(l1),
                "l2_squared_exact":str(l2sq),"l2_float":math.sqrt(float(l2sq))}
    pairs={}
    for i in range(3):
        for j in range(i+1,3):
            pairs[f"{i}-{j}"]=norms([fq[i][k]-fq[j][k] for k in range(4)])
    return {"row_norms":[norms(row) for row in fq],"pair_norms":pairs,
        "sensitivity":"ideal pair contrast changes by <= pair_L1 * ||delta_obs||_inf",
        "parameter_count":15,"float_parameter_bytes":120,"q24_int64_parameter_bytes":120,
        "native_parameter_bytes_three_action_rows_only":60,
        "native_full_five_rows_with_explicit_zero_auxiliary_rows_bytes":100,
        "native_eligibility_not_execution":True,
        "rounding_environment_hardware_verified":False,
        "fit_count":1,"fit_gram_dot_products":25,"fit_cross_dot_products":15,
        "fit_dot_length":1536,"fit_solve_shape":[5,5,3],
        "tie_order":[0,1,2],"quantize":"nearest ties-to-even",
        "native_output_division":"toward-zero once after bias*Q + full sum"}
