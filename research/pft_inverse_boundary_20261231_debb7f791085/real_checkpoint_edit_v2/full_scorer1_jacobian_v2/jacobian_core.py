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

class NumericalGramFailure(FloatingPointError):
    def __init__(self,message,audit):
        super().__init__(message);self.audit=audit

def gram_with_roundoff(u,c):
    """Conservative dot-product model at stored F64 U,C, not GELU/libm enclosure."""
    cp,up=c @ c.T,u @ u.T
    gram=cp*up
    unit=np.finfo(np.float64).eps/2
    tiny=float(np.nextafter(np.float64(0),np.float64(1)))
    def bound(x):
        operations=2*x.shape[1]
        gamma=operations*unit/(1-operations*unit)
        absolute=np.abs(x) @ np.abs(x).T
        upper=np.nextafter((absolute+operations*tiny)/(1-gamma),np.inf)
        return gamma*upper+operations*tiny,gamma
    ec,gc=bound(c);eu,gu=bound(u)
    error=ec*np.abs(up)+eu*np.abs(cp)+ec*eu+unit/(1-unit)*np.abs(gram)
    if not all(np.isfinite(x).all() for x in (gram,error)):
        raise FloatingPointError("Gram or dot-product roundoff bound overflow")
    report={"gamma_2c":gc,"gamma_2u":gu,"entrywise_error_max":float(error.max(initial=0.)),
        "error_frobenius_spectral_upper":float(np.linalg.norm(error)),
        "model":"IEEE binary64 round-to-nearest dot products, no overflow, conservative underflow term",
        "scope":"analytic rounding bound evaluated in F64 at stored U,C; excludes baseline and libm error",
        "interval_enclosure":False,"dot_product_matrix_multiplications":4}
    return gram,report

def protected_equality_delta(u,c_coordinates,residual,eigen_relative):
    """Complete joint Gram square-root trial coordinates; no Schur subtraction in solve."""
    u,c,r=map(lambda x:np.asarray(x,dtype=np.float64),(u,c_coordinates,residual))
    if (u.shape!=(TRAIN+PROTECT,768) or c.ndim!=2 or c.shape[0]!=len(u)
        or r.shape!=(TRAIN,) or not all(np.isfinite(x).all() for x in (u,c,r))):
        raise ValueError("Frozen dimensions or finiteness differ")
    gram,dot_report=gram_with_roundoff(u,c)
    asym=float(np.max(np.abs(gram-gram.T),initial=0.));gram=(gram+gram.T)*.5
    values,vectors=np.linalg.eigh(gram)
    scale=float(np.max(np.abs(values),initial=0.))
    negative_allowance=64*np.finfo(np.float64).eps*len(gram)*scale
    threshold=max(eigen_relative*scale,negative_allowance)
    keep=values>threshold
    report={"joint_gram_eigenvalues":values.tolist(),"joint_gram_dimension":len(gram),
        "joint_gram_rank_threshold":threshold,"negative_eigenvalue_allowance":negative_allowance,
        "joint_gram_min_eigenvalue":float(values.min()),
        "joint_gram_max_eigenvalue":float(values.max(initial=0.)),"joint_gram_scale":scale,
        "retained_joint_rank":int(keep.sum()),"joint_gram_asymmetry_max_abs":asym,
        "discarded_positive_eigenvalues":int(np.sum((values>0)&~keep)),"dot_roundoff":dot_report,
        "rank_rule":"max(1e-12 * eigenscale, 64 * eps * dimension * max(eigenscale, cancellation_scale))",
        "scope":"rank-truncated joint Gram trial space; not exact full-port rank"}
    if report["joint_gram_min_eigenvalue"] < -negative_allowance:
        raise NumericalGramFailure("Joint Gram negativity exceeds original-rule roundoff allowance",report)
    pp,pt=gram[TRAIN:,TRAIN:],gram[TRAIN:,:TRAIN]
    p_values,p_vectors=np.linalg.eigh(pp);p_scale=float(np.max(np.abs(p_values),initial=0.))
    p_allowance=64*np.finfo(np.float64).eps*PROTECT*p_scale
    p_eigen_threshold=max(eigen_relative*p_scale,p_allowance)
    p_keep=p_values>p_eigen_threshold
    p_inverse=(p_vectors[:,p_keep]/p_values[p_keep]) @ p_vectors[:,p_keep].T
    removed=pt.T @ p_inverse @ pt
    old_schur=gram[:TRAIN,:TRAIN]-removed;old_schur=(old_schur+old_schur.T)*.5
    old_values=np.linalg.eigvalsh(old_schur)
    old_scale=float(np.max(np.abs(old_values),initial=0.))
    component_scale=max(float(np.linalg.norm(gram[:TRAIN,:TRAIN])),float(np.linalg.norm(removed)))
    old_allowance=64*np.finfo(np.float64).eps*TRAIN*max(old_scale,component_scale)
    old_threshold=max(eigen_relative*old_scale,old_allowance)
    report["subtractive_reference_and_original_rank_scale"]={
        "protection_eigenvalues":p_values.tolist(),"protection_min_eigenvalue":float(p_values.min()),
        "protection_max_eigenvalue":float(p_values.max()),"protection_scale":p_scale,
        "protection_eigen_threshold":p_eigen_threshold,"protection_rank":int(p_keep.sum()),
        "protection_negative_allowance":p_allowance,
        "protection_would_reject":bool(p_values.min() < -p_allowance),
        "schur_eigenvalues":old_values.tolist(),"schur_min_eigenvalue":float(old_values.min()),
        "schur_max_eigenvalue":float(old_values.max()),"schur_scale":old_scale,
        "schur_component_scale":component_scale,"schur_negative_allowance":old_allowance,
        "schur_eigen_threshold":old_threshold,"schur_retained_positive_rank":int(np.sum(old_values>old_threshold)),
        "schur_would_reject":bool(old_values.min() < -old_allowance),
        "candidate_coefficients_from_subtractive_inverse":False,
        "component_scale_preserved_for_original_rank_gate":True}
    positive=values[keep];basis=vectors[:,keep];root=np.sqrt(positive)
    embedding=basis*root[None,:]
    reconstruction=embedding @ embedding.T
    protection=embedding[TRAIN:]
    _,p_singular,p_right=np.linalg.svd(protection,full_matrices=True)
    p_threshold=math.sqrt(p_eigen_threshold)
    p_rank=int(np.sum(p_singular>p_threshold))
    null=p_right[p_rank:].T
    design=embedding[:TRAIN] @ null
    left,singular,right=np.linalg.svd(design,full_matrices=False)
    stable_scale=float(singular.max(initial=0.))**2
    target_eigen_threshold=max(eigen_relative*stable_scale,
        64*np.finfo(np.float64).eps*TRAIN*max(stable_scale,component_scale))
    target_threshold=math.sqrt(target_eigen_threshold)
    usable=singular>target_threshold
    trial=null @ (right[usable].T @ ((left[:,usable].T @ r)/singular[usable]))
    gamma=basis @ (trial/root)
    coordinates=c.T @ (gamma[:,None]*u)
    schur=design @ design.T
    if not all(np.isfinite(x).all() for x in (coordinates,trial,gamma,schur)):
        raise NumericalGramFailure("Nonfinite square-root reconstruction",report)
    report.update({
        "retained_joint_gram_condition":float(positive[-1]/positive[0]) if positive.size else None,
        "joint_reconstruction_max_abs":float(np.max(np.abs(reconstruction-gram),initial=0.)),
        "joint_reconstruction_frobenius":float(np.linalg.norm(reconstruction-gram)),
        "protection_singular_values":p_singular.tolist(),"protection_rank":p_rank,
        "protection_singular_threshold":p_threshold,"trial_null_dimension":null.shape[1],
        "protection_rank_matches_original_rule":p_rank==int(p_keep.sum()),
        "projection_residual_frobenius":float(np.linalg.norm(protection @ null)),
        "null_orthogonality_residual_frobenius":float(np.linalg.norm(null.T @ null-np.eye(null.shape[1]))),
        "target_singular_values":singular.tolist(),"target_rank":int(usable.sum()),
        "target_singular_threshold":target_threshold,"target_eigen_threshold":target_eigen_threshold,
        "target_scale":stable_scale,"target_component_scale":component_scale,
        "target_condition":float(singular[usable][0]/singular[usable][-1]) if usable.any() else None,
        "square_root_vs_subtractive_schur_frobenius":float(np.linalg.norm(schur-old_schur)),
        "predicted_target_residual_l2":float(np.linalg.norm(embedding[:TRAIN] @ trial-r)),
        "predicted_protection_residual_l2":float(np.linalg.norm(protection @ trial)),
        "gram_vs_embedding_prediction_residual_l2":float(np.linalg.norm(gram @ gamma-embedding @ trial)),
        "trial_euclidean_norm":float(np.linalg.norm(trial)),
        "physical_coordinate_norm":float(np.linalg.norm(coordinates)),
        "reconstruction_coefficient_l2":float(np.linalg.norm(gamma)),
        "target_scope":"fixed raise-correct-logit equality within retained trial space",
        "full_port_infeasibility_inferred":False})
    return coordinates,schur,report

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
        "retained_trial_pair_gain_diagnostics":{
            "count_exceeding_retained_trial_gain":int(np.sum(np.asarray(required)>np.asarray(gains)+atol)) if negative_diagonals==0 else None,
            "negative_margin_diagonal_count":negative_diagonals,
            "largest_required_change":max(required),"largest_ball_gain":max(gains),
            "scope":"rank-truncated trial-space diagnostic; not an upper bound for the full physical port"},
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
