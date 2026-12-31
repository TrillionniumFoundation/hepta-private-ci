"""F64 separable-Jacobian diagnostics; no network/autodiff or deployment."""
import math
import numpy as np
TRAIN, PROTECT = 224, 112

def gelu_and_derivative(a):
    a = np.asarray(a, dtype=np.float64)
    if not np.isfinite(a).all(): raise ValueError("Nonfinite preactivation")
    cdf = np.fromiter((.5*math.erfc(-float(x)/math.sqrt(2)) for x in a.ravel()),
                      dtype=np.float64, count=a.size).reshape(a.shape)
    with np.errstate(over="raise", invalid="raise"):
        density = np.exp(-.5*a*a)/math.sqrt(2*math.pi)
        return a*cdf, cdf+a*density

def spectral_inverse(matrix, eigen_relative, cancellation_scale=0.):
    matrix = np.asarray(matrix, dtype=np.float64)
    if matrix.ndim!=2 or matrix.shape[0]!=matrix.shape[1] or not np.isfinite(matrix).all():
        raise ValueError("Finite square Gram required")
    asymmetry = float(np.max(np.abs(matrix-matrix.T), initial=0.))
    values, vectors = np.linalg.eigh((matrix+matrix.T)*.5)
    scale = float(np.max(np.abs(values), initial=0.))
    roundoff = 64*np.finfo(np.float64).eps*len(matrix)*max(scale,cancellation_scale)
    threshold = max(eigen_relative*scale,roundoff)
    if float(values.min(initial=0.)) < -roundoff:
        raise FloatingPointError("Negative Gram eigenvalue exceeds numerical allowance")
    keep = values>threshold; positive = values[keep]
    inverse = (vectors[:,keep]/positive) @ vectors[:,keep].T if positive.size else np.zeros_like(matrix)
    condition = float(positive[-1]/positive[0]) if positive.size else None
    audit = {"rank":int(keep.sum()),"dimension":len(values),"eigen_relative":eigen_relative,
        "rank_threshold":float(threshold),"roundoff_negative_allowance":float(roundoff),
        "schur_component_scale":float(cancellation_scale),"eigenvalues":values.tolist(),
        "discarded_nonpositive_count":int(np.sum(values<=0)),
        "discarded_positive_count":int(np.sum((values>0)&~keep)),
        "retained_gram_condition":condition,
        "retained_jacobian_condition":math.sqrt(condition) if condition is not None else None,
        "asymmetry_max_abs":asymmetry,"scope":"F64 retained eigenspace, not exact rank or interval proof"}
    return inverse,audit

def protected_equality_delta(u,c_coordinates,residual,eigen_relative):
    """Minimum norm for a declared equality target, not a margin QP."""
    u,c,r=map(lambda x:np.asarray(x,dtype=np.float64),(u,c_coordinates,residual))
    if (u.shape!=(TRAIN+PROTECT,768) or c.ndim!=2 or c.shape[0]!=len(u)
        or r.shape!=(TRAIN,) or not all(np.isfinite(x).all() for x in (u,c,r))):
        raise ValueError("Frozen dimensions or finiteness differ")
    gram=(c @ c.T)*(u @ u.T)
    pp,pt=gram[TRAIN:,TRAIN:],gram[TRAIN:,:TRAIN]
    pp_inverse,pp_report=spectral_inverse(pp,eigen_relative)
    removed=pt.T @ pp_inverse @ pt
    schur=gram[:TRAIN,:TRAIN]-removed
    asymmetry=float(np.max(np.abs(schur-schur.T),initial=0.))
    schur=(schur+schur.T)*.5
    component_scale=max(float(np.linalg.norm(gram[:TRAIN,:TRAIN])),float(np.linalg.norm(removed)))
    schur_inverse,schur_report=spectral_inverse(schur,eigen_relative,component_scale)
    alpha=schur_inverse @ r;eta=pp_inverse @ (pt @ alpha)
    coordinates=c[:TRAIN].T @ (alpha[:,None]*u[:TRAIN])-c[TRAIN:].T @ (eta[:,None]*u[TRAIN:])
    if not all(np.isfinite(x).all() for x in (coordinates,alpha,eta)):
        raise FloatingPointError("Nonfinite Gram reconstruction")
    audit={"protection":pp_report,"protected_training":schur_report,
        "normal_equation_residual_l2":float(np.linalg.norm(schur @ alpha-r)),
        "projected_protection_equation_residual_l2":float(np.linalg.norm(pp @ eta-pt @ alpha)),
        "coordinate_norm_squared":float(np.sum(coordinates*coordinates)),
        "gram_norm_squared":float(alpha @ schur @ alpha),"alpha_l2":float(np.linalg.norm(alpha)),
        "eta_l2":float(np.linalg.norm(eta)),"protected_gram_presymmetry_max_abs":asymmetry,
        "target_scope":"raise-correct-logit equality target; not all margin-feasible targets"}
    return coordinates,schur,audit

def inspect_physical_delta(u,c_full,weight,row_indices,delta_rows,parent_logits,
                           target,labels,norm_cap,schur,atol):
    """Check reconstructed physical matrix on original U,C instead of Gram residuals."""
    rows=np.asarray(row_indices,dtype=np.int64);delta_rows=np.asarray(delta_rows,dtype=np.float64)
    prechange=u @ delta_rows.T
    linear_change=np.sum(c_full[:,rows]*prechange,axis=1)
    norm=math.hypot(*delta_rows.ravel())
    linear_logits=parent_logits+linear_change[:TRAIN].reshape(32,7)
    margins,gains,required,negative_diagonals=[],[],[],0
    for sample,label in enumerate(labels):
        for rival in range(7):
            if rival==label:continue
            i,j=sample*7+int(label),sample*7+rival
            margins.append(float(linear_logits[sample,label]-linear_logits[sample,rival]))
            diagonal=float(schur[i,i]+schur[j,j]-2*schur[i,j])
            negative_diagonals+=int(diagonal<0)
            gains.append(norm_cap*math.sqrt(max(0.,diagonal)))
            required.append(.01-float(parent_logits[sample,label]-parent_logits[sample,rival]))
    write_error=float(np.max(np.abs(linear_logits-target)))
    protect_error=float(np.max(np.abs(linear_change[TRAIN:]),initial=0.))
    with np.errstate(over="raise",invalid="raise"):
        actual_remainder=.4*np.sum(np.abs(weight[rows])[None,:]*prechange*prechange,axis=1)
        cap_remainder=.4*float(np.max(np.abs(weight[rows]),initial=0.))*norm_cap**2*np.sum(u*u,axis=1)
    if not all(np.isfinite(x).all() for x in (prechange,linear_change,actual_remainder,cap_remainder)) or not math.isfinite(norm):
        raise FloatingPointError("Nonfinite original-array physical diagnostic")
    return {"physical_delta_frobenius":norm,"original_first_layer_radius":norm_cap,
        "within_original_radius":norm<=norm_cap,"construction_equality_max_abs":write_error,
        "protection_first_order_max_abs":protect_error,"linearized_training_minimum_margin":min(margins),
        "linearized_equality_target_verified_numerically":bool(norm<=norm_cap and write_error<=atol
            and protect_error<=atol and min(margins)>=.01-atol),
        "numerical_single_pair_gain_diagnostics":{
            "count_exceeding_retained_protection_gain":int(np.sum(np.asarray(required)>np.asarray(gains)+atol)) if negative_diagonals==0 else None,
            "negative_margin_diagonal_count":negative_diagonals,
            "largest_required_change":max(required),"largest_ball_gain":max(gains),
            "scope":"ordinary F64 retained-protection relaxation diagnostic, not exact infeasibility"},
        "taylor_remainder_real_bound_f64":{
            "gelu_second_derivative_upper":.8,
            "candidate_training_max":float(np.max(actual_remainder[:TRAIN],initial=0.)),
            "candidate_protection_max":float(np.max(actual_remainder[TRAIN:],initial=0.)),
            "whole_ball_training_max":float(np.max(cap_remainder[:TRAIN],initial=0.)),
            "whole_ball_protection_max":float(np.max(cap_remainder[TRAIN:],initial=0.)),
            "margin_bound_rule":"sum the two corresponding option bounds",
            "scope":"analytic continuous GELU bound evaluated in F64; not a floating-point enclosure"},
        "accepted_port":False,"nonlinear_quality_checked":False,
        "actual_fp32_suffix_checked":False,"production_adopted":False}
