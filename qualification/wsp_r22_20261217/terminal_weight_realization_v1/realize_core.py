"""Deterministic shared F64 terminal-row proposals and exact rational admission.

No model, dataset, network, optimizer library, or NumPy import occurs here.
NumPy is injected only for a finite numerical QP proposal. Exact decisions use
the original finite F64 words interpreted as rationals.
"""
from fractions import Fraction as F
import math
import struct

MARGIN = F(1, 1 << 20)
PROPOSAL_MARGIN = MARGIN + F(1, 1 << 30)
RADIUS2 = F(16)
CHECKPOINTS = (1, 4, 16, 64, 256, 1024, 4096)
DIMS = 49
PAYLOAD_BYTES = 34592
ROW_START = 4272 * 8
ROW_STOP = 4320 * 8
BIAS_START = 4323 * 8
ALLOWED = tuple(range(4272, 4320)) + (4323,)

def need(ok, message):
    if not ok:
        raise ValueError(message)

def finite_float(x):
    need(type(x) is float and math.isfinite(x), "finite original Python F64")
    return x

def ff(x):
    return F(finite_float(x))

def fword(x):
    return struct.pack("<d", finite_float(x))

def bounded(q):
    q = F(q)
    need(max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= 16384,
         "exact rational arithmetic cap")
    return q

def show(q):
    return str(bounded(q))

def prepare(hidden, actions, source):
    need(type(hidden) is list and 0 < len(hidden) <= 64
         and len(hidden) == len(actions), "bounded class rows")
    need(type(source) is list and len(source) == DIMS, "exact49 original coordinates")
    origin = [ff(x) for x in source]
    rows, signs, theta = [], [], []
    for h, action in zip(hidden, actions, strict=True):
        need(type(h) is list and len(h) == 48
             and type(action) is int and action in (4, 5), "binary T6 target row")
        x = [ff(v) for v in h] + [F(1)]
        need(all(abs(v) <= 1 for v in x), "cached tanh hidden range")
        y = -1 if action == 4 else 1
        rows.append([y*v for v in x]); signs.append(y)
        theta.append(bounded(sum((a*b for a,b in zip(origin,x,strict=True)),F(0))))
    rhs = [bounded(MARGIN-y*z) for y,z in zip(signs,theta,strict=True)]
    return {"rows":rows, "signs":signs, "theta0":theta, "origin":origin,
            "rhs":rhs, "source":list(source), "hidden":[list(h) for h in hidden],
            "actions":list(actions)}

def admission(problem, candidate, required=MARGIN, bias_only=False):
    need(type(candidate) is list and len(candidate) == DIMS, "candidate49 coordinates")
    values = [ff(x) for x in candidate]
    delta = [bounded(a-b) for a,b in zip(values,problem["origin"],strict=True)]
    if bias_only:
        need(all(v == 0 for v in delta[:48]), "original scalar bias mask")
    norm2 = bounded(sum((d*d for d in delta),F(0)))
    margins = []
    for a,z,y in zip(problem["rows"],problem["theta0"],problem["signs"],strict=True):
        margins.append(bounded(y*z+sum((v*d for v,d in zip(a,delta,strict=True)),F(0))))
    budget = norm2 <= RADIUS2
    target = all(x >= required for x in margins) if required > 0 else all(x > 0 for x in margins)
    return {"exact_squared_distance":show(norm2), "within_radius4":budget,
            "required_margin":show(required), "strict_sign_when_margin_zero":required == 0,
            "minimum_exact_signed_logit":show(min(margins)),
            "all_exact_margins":[show(x) for x in margins],
            "exact_real_target_pass":target, "accepted":budget and target,
            "bias_only":bias_only, "physical_F64_or_NDU_pass_claimed":False}

def bias_interval(problem):
    """Ideal real-affine strict signs, then closest available scalar F64.

    Does not replace actual GEMV/exp/rounding. An empty returned interval is
    not declared to cover every physical F64 decoder input.
    """
    base = problem["origin"][-1]
    lo, hi, lo_open, hi_open = base-4, base+4, False, False
    lower_classes, upper_classes = [], []
    for index,(y,z) in enumerate(zip(problem["signs"],problem["theta0"],strict=True)):
        threshold = bounded(base-z)  # - exact dot(original W2[3], hidden).
        if y == 1:
            if threshold > lo:
                lo,lo_open,lower_classes = threshold,True,[index]
            elif threshold == lo:
                lo_open=True;lower_classes.append(index)
        else:
            if threshold < hi:
                hi,hi_open,upper_classes = threshold,True,[index]
            elif threshold == hi:
                hi_open=True;upper_classes.append(index)
    real_nonempty = lo < hi or (lo == hi and not lo_open and not hi_open)
    report = {"lower":show(lo),"upper":show(hi),
              "lower_open":lo_open,"upper_open":hi_open,
              "binding_lower_class_indices":lower_classes,
              "binding_upper_class_indices":upper_classes,
              "ideal_real_interval_nonempty":real_nonempty,
              "all_physical_F64_bias_infeasibility_claimed":False,
              "candidate":None}
    if not real_nonempty:
        report["status"]="EMPTY_REAL_AFFINE_SIGN_INTERVAL"
        return report
    lower,upper=float(lo),float(hi)
    if not (math.isfinite(lower) and math.isfinite(upper)):
        report["status"]="NO_FINITE_SERIALIZATION_PROPOSAL";return report
    if F(lower)<lo or (F(lower)==lo and lo_open):
        lower=math.nextafter(lower,math.inf)
    if F(upper)>hi or (F(upper)==hi and hi_open):
        upper=math.nextafter(upper,-math.inf)
    if (not math.isfinite(lower) or not math.isfinite(upper) or lower>upper
        or F(lower)<lo or F(upper)>hi
        or (lo_open and F(lower)<=lo) or (hi_open and F(upper)>=hi)):
        report["status"]="NO_F64_WORD_INSIDE_REAL_SIGN_INTERVAL";return report
    b=min(upper,max(lower,problem["source"][-1]))
    candidate=list(problem["source"]);candidate[-1]=b
    accepted=admission(problem,candidate,required=F(0),bias_only=True)
    need(accepted["accepted"],"constructed scalar exact interval witness")
    report.update(status="ONE_SCALAR_PROPOSAL",candidate=candidate,
                  candidate_bias_word_le=fword(b).hex(),admission=accepted)
    return report

def dual_certificate(problem, multipliers, required=MARGIN):
    need(type(multipliers) is list and len(multipliers)==len(problem["rows"]),
         "dual multiplier extent")
    lam=[ff(x) for x in multipliers]
    need(all(x>=0 for x in lam),"nonnegative exact dual")
    rhs=[bounded(required-y*z) for y,z in zip(problem["signs"],problem["theta0"],strict=True)]
    c=bounded(sum((x*b for x,b in zip(lam,rhs,strict=True)),F(0)))
    vector=[bounded(sum((lam[i]*problem["rows"][i][j] for i in range(len(lam))),F(0)))
            for j in range(DIMS)]
    squared=bounded(sum((x*x for x in vector),F(0)))
    if c<=0:
        lower=F(0);infeasible=False;unbounded_infeasible=False
    elif squared==0:
        lower=None;infeasible=True;unbounded_infeasible=True
    else:
        lower=bounded(c*c/squared)
        infeasible=lower>RADIUS2;unbounded_infeasible=False
    return {"required_margin":show(required),"lambda_dot_b":show(c),
            "At_lambda_squared_norm":show(squared),
            "minimum_norm_squared_lower_bound":None if lower is None else show(lower),
            "radius4_real_family_infeasible":infeasible,
            "real_family_infeasible_without_radius":unbounded_infeasible,
            "nonpositive_c_squared_as_positive":False,
            "physical_F64_infeasibility_claimed":False}

def solve(np, problem, emit=lambda record:None, check=lambda:None):
    """Fixed dual-coordinate convex QP proposal, first exact feasible checkpoint.

    Each coordinate is maximized in closed form. This is an optimization
    procedure, not a claim that no computation/search occurred.
    """
    A=np.array([[float(x) for x in row] for row in problem["rows"]],
               dtype="<f8",order="C")
    b=np.array([float(PROPOSAL_MARGIN-y*z)
                for y,z in zip(problem["signs"],problem["theta0"],strict=True)],
               dtype="<f8")
    origin=np.array(problem["source"],dtype="<f8")
    need(A.shape==(len(problem["rows"]),DIMS) and np.isfinite(A).all()
         and np.isfinite(b).all(),"finite numerical proposal")
    row_norm=np.array([float(np.dot(row,row)) for row in A],dtype="<f8")
    need(np.isfinite(row_norm).all() and bool((row_norm>0).all()),"positive augmented row norm")
    lam=np.zeros(len(b),dtype="<f8");v=np.zeros(DIMS,dtype="<f8")
    updates=0;records=[]
    initial=admission(problem,list(problem["source"]))
    if initial["accepted"]:
        return {"status":"ORIGINAL_ROW_ALREADY_REALIZES_MARGIN","candidate":list(problem["source"]),
                "checkpoint":0,"coordinate_updates":0,"records":records,
                "admission":initial,"minimum_norm_optimality_claimed":True}
    for sweep in range(1,CHECKPOINTS[-1]+1):
        check()
        for i in range(len(b)):
            old=float(lam[i])
            new=max(0.0,old+float((b[i]-np.dot(A[i],v))/row_norm[i]))
            need(math.isfinite(new),"finite numerical dual coordinate")
            step=new-old
            lam[i]=new
            v += step*A[i]
            updates+=1
        # A new numeric realization of A^T lambda, never an exact certificate.
        v=A.T@lam
        need(np.isfinite(v).all() and np.isfinite(lam).all(),"finite numerical iterate")
        if sweep not in CHECKPOINTS:
            continue
        # Materialize the exact eventual parameter words before any admission.
        candidate=[float(x) for x in (origin+v).astype("<f8",copy=False)]
        primal=admission(problem,candidate)
        multipliers=[float(x) for x in lam]
        dual=dual_certificate(problem,multipliers,MARGIN)
        zero=dual_certificate(problem,multipliers,F(0))
        record={"sweep":sweep,"coordinate_updates":updates,"candidate_words_le":[fword(x).hex() for x in candidate],
                "lambda_words_le":[fword(x).hex() for x in multipliers],
                "exact_primal":primal,"exact_dual_margin":dual,"exact_dual_zero_margin":zero}
        emit(record);records.append(record)
        if primal["accepted"]:
            return {"status":"EXACT_REAL_MARGIN_AND_BUDGET_CANDIDATE","candidate":candidate,
                    "checkpoint":sweep,"coordinate_updates":updates,"records":records,
                    "admission":primal,"minimum_norm_optimality_claimed":False}
        if dual["radius4_real_family_infeasible"]:
            return {"status":"EXACT_DUAL_EXCLUDES_REQUIRED_REAL_MARGIN_FAMILY",
                    "candidate":None,"checkpoint":sweep,"coordinate_updates":updates,
                    "records":records,"minimum_norm_optimality_claimed":False,
                    "physical_F64_infeasibility_claimed":False}
    return {"status":"NUMERICAL_SEARCH_CAP_UNRESOLVED","candidate":None,
            "checkpoint":CHECKPOINTS[-1],"coordinate_updates":updates,"records":records,
            "minimum_norm_optimality_claimed":False,
            "no_candidate_is_not_infeasibility":True}

def source_coordinates(raw):
    need(type(raw) is bytes and len(raw)==PAYLOAD_BYTES,"whole F64 branch bytes")
    values=struct.unpack("<4324d",raw)
    need(all(math.isfinite(x) for x in values),"complete finite branch")
    return [values[j] for j in ALLOWED]

def serialize(original,candidate,bias_only=False):
    source=source_coordinates(original)
    need(type(candidate) is list and len(candidate)==DIMS,"serialize49 coordinates")
    need(not bias_only or all(fword(a)==fword(b) for a,b in zip(candidate[:48],source[:48],strict=True)),
         "original scalar arm must preserve48 row words")
    out=bytearray(original)
    for index,value in zip(ALLOWED,candidate,strict=True):
        out[index*8:(index+1)*8]=fword(value)
    raw=bytes(out)
    verify_image(original,raw,bias_only)
    return raw

def verify_image(original,candidate,bias_only=False):
    before=source_coordinates(original);after=source_coordinates(candidate)
    allowed={4323} if bias_only else set(ALLOWED)
    changed=0
    for index in range(4324):
        a,b=original[index*8:(index+1)*8],candidate[index*8:(index+1)*8]
        if a!=b:
            need(index in allowed,"unauthorized serialized word")
            changed+=1
    norm2=sum(((ff(a)-ff(b))**2 for a,b in zip(after,before,strict=True)),F(0))
    need(norm2<=RADIUS2,"exact serialized49 radius")
    return {"changed_F64_words":changed,"protected_F64_words":4324-len(allowed),
            "all_protected_bytes_equal":True,"exact_squared_distance":show(norm2),
            "payload_bytes":len(candidate),"bias_only":bias_only,
            "finite_all4324_words":True}

def parse_head(np,raw):
    """Parse one actual immutable private image once, preserving full4-row shape."""
    source_coordinates(raw)
    w2=np.frombuffer(raw[4128*8:4320*8],dtype="<f8").copy(order="C").reshape(4,48)
    b2=np.frombuffer(raw[4320*8:4324*8],dtype="<f8").copy(order="C")
    w2.flags.writeable=False;b2.flags.writeable=False
    return {"w2":w2,"b2":b2}

def head_forward(np,parsed,hidden):
    """Actual original four-row GEMV shape and original scalar probability path."""
    need(type(parsed) is dict and set(parsed)=={"w2","b2"}
         and parsed["w2"].shape==(4,48) and parsed["b2"].shape==(4,),
         "complete parsed4-row head")
    need(type(hidden) is bytes and len(hidden)==384,"complete cached hidden bytes")
    h=np.frombuffer(hidden,dtype="<f8").copy(order="C")
    need(h.shape==(48,) and np.isfinite(h).all(),"finite48 hidden")
    out=parsed["w2"]@h+parsed["b2"]
    need(out.shape==(4,) and np.isfinite(out).all(),"finite original4x48 output")
    p=float(1/(1+np.exp(-np.clip(out[3],-700,700))))
    need(math.isfinite(p) and 0<=p<=1,"original finite sigmoid")
    return {"out4":out.tolist(),"out4_words":out.astype("<f8",copy=False).tobytes(order="C"),
            "belief":p,"logit":float(out[3])}
