"""Projected ridge solver for a separate F32 phone readout.

Target masks and protection masks are independent. An absent target with no
protection is UNKNOWN, not a negative label or an automatic zero constraint.
Explicit protection imposes equality to the previous readout output. All untrained rows and receipt/unknown
feature coefficients remain exactly zero. This module has no evidence or action
authority; the caller must bind supervision to verified historical effect events.
More than two targets use a bounded NumPy SVD, without normal equations.
The original one/two-target arithmetic remains unchanged for frozen replay.
"""
import hashlib, math, struct

FEATURES=71
HEADS=28
PHONE_HEAD_ABI="hepta.phone-effect-support-28x71.v1"
TRAINABLE_HEADS=(21,22,23)
FREE_COLUMNS=tuple(range(68))+(70,)
PROTECTED_COLUMNS=(68,69)
RANK_RELATIVE_TOL=1e-11
RIDGE=1e-10
F32_FIT_ATOL=1e-4
PROTECTION_ATOL=1e-4
class EditRefused(ValueError): pass
def need(v,why):
    if not v: raise EditRefused(why)
def dot(a,b):return math.fsum(x*y for x,y in zip(a,b))
def norm(v):return math.sqrt(max(0.0,dot(v,v)))
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def project(v,basis):
    r=list(v)
    # Repeat orthogonalization, never truncate a protected source observation.
    for unused in range(3):
        for b in basis:
            s=dot(r,b)
            r=[x-s*y for x,y in zip(r,b)]
    return r
def row_basis(rows):
    if not rows:return [],{"rank":0,"max_discarded_residual":0.0,"orthogonality_error":0.0}
    scale=max(1.0,max(norm(r) for r in rows));threshold=RANK_RELATIVE_TOL*scale
    basis=[];discarded=[]
    for row in rows:
        r=project(row,basis);n=norm(r)
        if n>threshold:basis.append([x/n for x in r])
        else:discarded.append(n)
    error=max([abs(dot(a,b)-(1.0 if i==j else 0.0)) for i,a in enumerate(basis) for j,b in enumerate(basis)] or [0.0])
    need(error<=1e-8,"PROTECTION_BASIS_ORTHOGONALITY")
    return basis,{"rank":len(basis),"threshold":threshold,"max_discarded_residual":max(discarded or [0.0]),"orthogonality_error":error}
def solve_linear(a,b):
    n=len(b);m=[list(row)+[y] for row,y in zip(a,b)]
    need(n>0 and all(len(row)==n+1 for row in m),"LINEAR_SYSTEM_SHAPE")
    for k in range(n):
        p=max(range(k,n),key=lambda i:abs(m[i][k]))
        need(abs(m[p][k])>1e-30 and math.isfinite(m[p][k]),"PROJECTED_SYSTEM_SINGULAR")
        m[k],m[p]=m[p],m[k];pivot=m[k][k]
        m[k]=[x/pivot for x in m[k]]
        for i in range(n):
            if i!=k:
                factor=m[i][k];m[i]=[x-factor*y for x,y in zip(m[i],m[k])]
    v=[m[i][-1] for i in range(n)];need(all(math.isfinite(x) for x in v),"FINITE_SOLUTION")
    return v
def matrix(rows,n,why):
    need(type(rows) in (list,tuple) and len(rows)>0,why)
    need(all(type(r) in (list,tuple) and len(r)==n and all(finite(x) for x in r) for r in rows),why)
def outputs(weights,features):return [[dot(w,x) for w in weights] for x in features]
def as_f32(weights):
    try:raw=struct.pack("<"+str(HEADS*FEATURES)+"f",*(x for row in weights for x in row))
    except (OverflowError,struct.error):raise EditRefused("F32_WEIGHTS_UNREPRESENTABLE")
    flat=struct.unpack("<"+str(HEADS*FEATURES)+"f",raw)
    need(all(math.isfinite(x) for x in flat),"F32_WEIGHTS_UNREPRESENTABLE")
    return [list(flat[i*FEATURES:(i+1)*FEATURES]) for i in range(HEADS)],raw
def multi_target_svd(rows):
    """Decompose at most 512 projected observations and 69 free columns."""
    need(1<=len(rows)<=512 and 1<=len(rows[0])<=len(FREE_COLUMNS),"BOUNDED_PROJECTED_DESIGN")
    matrix(rows,len(rows[0]),"FINITE_PROJECTED_DESIGN")
    try:
        import numpy as np
    except ImportError as exc:
        raise EditRefused("NUMPY_REQUIRED_FOR_MULTI_TARGET_EDIT") from exc
    try:
        u,s,vh=np.linalg.svd(np.asarray(rows,dtype=np.float64),full_matrices=False)
    except np.linalg.LinAlgError as exc:
        raise EditRefused("PROJECTED_SVD_DID_NOT_CONVERGE") from exc
    need(all(np.isfinite(a).all() for a in (u,s,vh)),"FINITE_PROJECTED_SVD")
    return u,s,vh,np.__version__
def multi_target_spectrum(values,rows,columns):
    values=[float(v) for v in values]
    largest,smallest=values[0],values[-1]
    threshold=RANK_RELATIVE_TOL*max(1.0,largest)
    rank=sum(v>threshold for v in values)
    deficient=rank<min(rows,columns)
    return {"matrix":"supervised feature rows after explicit protection projection",
      "singular_values":values,"min_singular_value":smallest,"max_singular_value":largest,
      "identifiable_rank":rank,"rank_threshold":threshold,
      "condition_number":None if deficient else largest/smallest,
      "condition_unbounded":deficient,"rows":rows,"columns":columns,
      "condition_scope":"numerical rank under the reported threshold"}
def projected_spectrum(rows):
    """Frozen one/two-row spectrum, general bounded SVD for larger corpora."""
    need(1<=len(rows)<=512,"BOUNDED_IDENTIFIABILITY_ROWS")
    if len(rows)>2:
        unused,s,unused_v,unused_version=multi_target_svd(rows)
        return multi_target_spectrum(s,len(rows),len(rows[0]))
    if len(rows)==1:
        values=[norm(rows[0])]
    else:
        aa,bb,dd=dot(rows[0],rows[0]),dot(rows[0],rows[1]),dot(rows[1],rows[1])
        high=max(0.0,(aa+dd+math.hypot(aa-dd,2*bb))/2)
        # Area/high avoids cancellation in aa*dd-bb*bb for almost parallel rows.
        if aa>0:
            unit=[v/math.sqrt(aa) for v in rows[0]]
            perpendicular=project(rows[1],[unit])
            area=math.sqrt(aa)*norm(perpendicular)
        else:area=0.0
        low=(area*area)/high if high else 0.0
        values=[math.sqrt(high),math.sqrt(max(0.0,low))]
    largest=values[0];smallest=values[-1]
    threshold=RANK_RELATIVE_TOL*max(1.0,largest)
    rank=sum(v>threshold for v in values)
    return {"matrix":"supervised feature rows after explicit protection projection",
      "singular_values":values,"min_singular_value":smallest,"max_singular_value":largest,
      "identifiable_rank":rank,"rank_threshold":threshold,
      "condition_number":largest/smallest if smallest>0 else None,
      "condition_unbounded":smallest==0}

def masked_edit(before,features,targets,mask,protection,*,ridge=RIDGE):
    matrix(before,FEATURES,"READOUT28X71")
    need(len(before)==HEADS,"READOUT28X71")
    matrix(features,FEATURES,"FEATURE_ROWS71")
    need(type(targets) in (list,tuple) and type(mask) in (list,tuple) and len(targets)==len(mask)==len(features),"MASKED_ROW_COUNT")
    need(type(protection) in (list,tuple) and len(protection)==len(features),"PROTECTION_ROW_COUNT")
    need(finite(ridge) and ridge>0 and ridge<=1.0,"POSITIVE_BOUNDED_RIDGE")
    for y,m,p in zip(targets,mask,protection):
        need(type(y) in (list,tuple) and len(y)==HEADS and type(m) in (list,tuple) and len(m)==HEADS,"MASKED_HEADS28")
        need(all(type(k) is bool for k in m),"EXACT_BOOLEAN_MASK")
        need(type(p) in (list,tuple) and len(p)==HEADS and all(type(k) is bool for k in p),"EXACT_PROTECTION_MASK")
        need(not any(a and b for a,b in zip(m,p)),"TARGET_AND_PROTECTION_MUST_BE_DISJOINT")
        for h,(value,supervised) in enumerate(zip(y,m)):
            if supervised:need(h in TRAINABLE_HEADS and finite(value) and value==1.0,"ONLY_VERIFIED_POSITIVE_ACTION_COORDINATES")
            else:need(value is None,"UNSUPERVISED_TARGET_MUST_BE_ABSENT")
    need(any(any(m) for m in mask),"AT_LEAST_ONE_REAL_TARGET_REQUIRED")
    need(len(features)<=512,"BOUNDED_FEATURE_ROWS")
    for h,row in enumerate(before):
        if h not in TRAINABLE_HEADS:need(all(x==0 for x in row),"UNTRAINED_HEADS_REMAIN_ZERO")
        need(row[68]==row[69]==0,"FACT_COLUMNS_NOT_PHONE_ACTIONS")
    stored,raw=as_f32(before);need(stored==before,"ORIGINAL_READOUT_F32_STORAGE")
    old=outputs(before,features)
    need(all(finite(v) for row in old for v in row),"FINITE_PRIOR_OUTPUTS")
    after=[list(r) for r in before];reports=[]
    for h in TRAINABLE_HEADS:
        selected=[i for i in range(len(features)) if mask[i][h]]
        if not selected:
            reports.append({"head":h,"target_count":0,"changed":False});continue
        protected=[i for i in range(len(features)) if protection[i][h]]
        basis,binfo=row_basis([[features[i][j] for j in FREE_COLUMNS] for i in protected])
        x=[project([features[i][j] for j in FREE_COLUMNS],basis) for i in selected]
        residual=[targets[i][h]-old[i][h] for i in selected]
        if len(selected)>2:
            u,s,vh,numpy_version=multi_target_svd(x)
            spectrum=multi_target_spectrum(s,len(x),len(FREE_COLUMNS))
            # s/(s*s+ridge), written without squaring large singular values.
            gains=[1.0/(float(v)+ridge/float(v)) if v>0 else 0.0 for v in s]
            projected_rhs=u.T @ residual
            delta=[float(v) for v in vh.T @ (projected_rhs*gains)]
            need(all(finite(v) for v in delta),"FINITE_SOLUTION")
            solver={"method":"thin_svd_projected_ridge","numpy_version":numpy_version,
              "singular_values_truncated":False,"normal_equations_formed":False}
        else:
            spectrum=projected_spectrum(x)
            gram=[[dot(a,b)+(ridge if i==j else 0) for j,b in enumerate(x)] for i,a in enumerate(x)]
            dual=solve_linear(gram,residual)
            delta=[math.fsum(dual[i]*x[i][j] for i in range(len(x))) for j in range(len(FREE_COLUMNS))]
            solver={"method":"frozen_one_two_target_dual_ridge"}
        # Reproject before storage; verify every original protection below.
        delta=project(delta,basis)
        for j,value in zip(FREE_COLUMNS,delta):after[h][j]+=value
        reports.append({"head":h,"target_count":len(selected),"protected_feature_count":len(protected),
            "changed":True,"ridge":ridge,"basis":binfo,"projected_target_norms":[norm(v) for v in x],
            "delta_l2_f64":norm(delta),"projected_design":spectrum,
            "solver":solver,
            "free_parameters_after_protection":len(FREE_COLUMNS)-len(basis),
            "remaining_unidentified_dimensions":len(FREE_COLUMNS)-len(basis)-spectrum["identifiable_rank"]})
    after32,raw=as_f32(after);f64=outputs(after,features);f32=outputs(after32,features)
    def errors(values):
        fit=[];protect=[];unknown=[]
        for i in range(len(features)):
            for h in range(HEADS):
                if mask[i][h]:fit.append(abs(values[i][h]-targets[i][h]))
                elif protection[i][h]:protect.append(abs(values[i][h]-old[i][h]))
                else:unknown.append(abs(values[i][h]-old[i][h]))
        return {"max_target_residual":max(fit or [0.0]),"max_protected_output_delta":max(protect or [0.0]),"target_count":len(fit),"protected_coordinates":len(protect),"unknown_unconstrained_coordinates":len(unknown),"max_unknown_output_delta":max(unknown or [0.0])}
    e64,e32=errors(f64),errors(f32)
    norms={"before_frobenius":norm([x for r in before for x in r]),"after_f64_frobenius":norm([x for r in after for x in r]),"after_f32_frobenius":norm([x for r in after32 for x in r]),"max_abs_stored_weight":max(abs(x) for r in after32 for x in r)}
    for h in range(HEADS):
        if h not in TRAINABLE_HEADS:need(after32[h]==before[h],"UNTRAINED_ROWS_CHANGED")
        need(after32[h][68]==after32[h][69]==0,"FACT_COLUMNS_CHANGED")
    return after32,raw,{"schema":"hepta.phone-stem.explicit-target-protection-ridge.v3",
      "phone_head_abi":PHONE_HEAD_ABI,"algorithm":"three-pass MGS protection projection; frozen dual ridge for <=2 targets; thin SVD ridge for >2; direct F32 storage",
      "ridge":ridge,"rank_relative_tolerance":RANK_RELATIVE_TOL,"head_reports":reports,
      "f64":e64,"f32":e32,"weight_norms":norms,"stored_weights_sha256":hashlib.sha256(raw).hexdigest(),
      "f32_fit_atol":F32_FIT_ATOL,"protection_atol":PROTECTION_ATOL,
      "f32_local_fit_pass":e32["max_target_residual"]<=F32_FIT_ATOL and e32["max_protected_output_delta"]<=PROTECTION_ATOL,
      "untrained_rows_byte_preserved":True,"receipt_and_unknown_columns_zero":True,
      "unexecuted_candidates_are_negative_labels":False,"unknown_is_not_automatic_zero_protection":True,"optimizer_steps":0,"gradient_calls":0,
      "business_adoption_allowed":False,"generalization_claimed":False}
