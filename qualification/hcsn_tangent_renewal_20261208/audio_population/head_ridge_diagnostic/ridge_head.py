"""Fixed supervised ridge readout, folded into the existing 130 head slots."""
import hashlib
import json

import numpy as np
from scipy.linalg import solve_triangular

REGULARIZATION=.001
STD_FLOOR=1e-8
THETA_SHAPES={'encoder_weight':(16,6),'encoder_bias':(6,),
    'time_raw':(12,),'baseline_raw':(12,),'self_raw':(12,),'boundary_raw':(6,6),
    'head_weight':(12,10),'head_bias':(10,)}
HEAD_KEYS=('head_weight','head_bias')


def array_digest(value):
    value=np.asarray(value)
    identity=json.dumps({'dtype':value.dtype.str,'shape':list(value.shape)},sort_keys=True).encode()
    return hashlib.sha256(identity+b'\0'+value.tobytes(order='C')).hexdigest()


def validate_theta(theta):
    if set(theta)!=set(THETA_SHAPES):raise ValueError('Exactly the original eight parameter groups are required.')
    for key,shape in THETA_SHAPES.items():
        value=np.asarray(theta[key])
        if value.dtype!=np.float64 or value.shape!=shape or not np.isfinite(value).all():
            raise ValueError('Invalid finite float64 parameter group: '+key)


def spectrum(matrix):
    singular=np.linalg.svd(matrix,compute_uv=False)
    energy=singular**2;total=float(energy.sum());nonzero=energy[energy>0]
    effective=float(np.exp(-np.sum((nonzero/total)*np.log(nonzero/total)))) if total else 0.0
    tolerance=np.finfo(float).eps*max(matrix.shape)*(float(singular[0]) if len(singular) else 0.)
    return {'singular_values':singular.tolist(),'numerical_rank':int(np.count_nonzero(singular>tolerance)),
        'rank_tolerance':tolerance,'energy_effective_rank':effective,
        'condition_number':float(singular[0]/singular[-1]) if len(singular) and singular[-1]>0 else None}


def fit_ridge(features,labels):
    features=np.asarray(features,dtype=np.float64);labels=np.asarray(labels)
    if features.ndim!=2 or features.shape[1]!=12 or len(features)<2:
        raise ValueError('Ridge features must have shape [n>=2,12].')
    if labels.shape!=(len(features),) or labels.dtype.kind not in 'iu' or np.any((labels<0)|(labels>=10)):
        raise ValueError('One integer digit label per feature row is required.')
    if not np.isfinite(features).all():raise ValueError('Ridge features must be finite.')
    mean=features.mean(axis=0);std=features.std(axis=0,ddof=0);scale=np.maximum(std,STD_FLOOR)
    z=(features-mean)/scale;target=np.eye(10)[labels];target_mean=target.mean(axis=0)
    centered_target=target-target_mean;n=len(features)
    gram=z.T@z/n+REGULARIZATION*np.eye(12);rhs=z.T@centered_target/n
    lower=np.linalg.cholesky(gram)
    weights=solve_triangular(lower.T,solve_triangular(lower,rhs,lower=True),lower=False)
    head_weight=weights/scale[:,None];head_bias=target_mean-mean@head_weight
    standardized_logits=z@weights+target_mean;folded_logits=features@head_weight+head_bias
    finite=(mean,std,scale,gram,rhs,weights,head_weight,head_bias,standardized_logits,folded_logits)
    if not all(np.isfinite(a).all() for a in finite):raise ArithmeticError('Nonfinite ridge intermediate or folded head.')
    residual=float(np.max(np.abs(gram@weights-rhs))/(1+np.max(np.abs(rhs))))
    fold_error=float(np.max(np.abs(folded_logits-standardized_logits)/(1+np.abs(standardized_logits))))
    if residual>1e-10:raise ArithmeticError('Fixed ridge normal-equation residual gate failed; no fallback.')
    if fold_error>1e-9:raise ArithmeticError('Folded head numerical-equivalence gate failed; no fallback.')
    squared_error=float(np.sum((z@weights-centered_target)**2)/n)
    penalty=float(REGULARIZATION*np.sum(weights**2));eigenvalues=np.linalg.eigvalsh(gram)
    arrays={'feature_mean':mean,'feature_std':std,'feature_scale':scale,'target_mean':target_mean,
        'standardized_weight':weights,'head_weight':head_weight,'head_bias':head_bias,
        'regularized_gram':gram,'right_hand_side':rhs}
    summary={'examples':n,'regularization':REGULARIZATION,'feature_std_floor':STD_FLOOR,
        'floored_components':np.flatnonzero(std<STD_FLOOR).tolist(),
        'feature_mean':mean.tolist(),'feature_std':std.tolist(),'feature_scale':scale.tolist(),
        'target_mean':target_mean.tolist(),'raw_centered_spectrum':spectrum(features-mean),
        'standardized_spectrum':spectrum(z),'regularized_gram_eigenvalues':eigenvalues.tolist(),
        'regularized_gram_condition_number':float(eigenvalues[-1]/eigenvalues[0]),
        'normal_equation_scaled_residual':residual,'fold_max_scaled_error':fold_error,
        'calibration_squared_error_per_example':squared_error,'ridge_penalty':penalty,
        'ridge_objective':squared_error+penalty,'head_weight_frobenius_norm':float(np.linalg.norm(head_weight)),
        'head_weight_operator_norm':float(np.linalg.norm(head_weight,ord=2)),
        'head_bias_norm':float(np.linalg.norm(head_bias)),
        'interpretation':'One fixed supervised linear solve. Conditioning is described by both feature design and the actual positive-regularized system; no BP or lambda search in this operation.'}
    return arrays,summary


def replace_head(theta,solution):
    validate_theta(theta)
    candidate={key:value.copy() for key,value in theta.items()}
    for key in HEAD_KEYS:candidate[key]=np.asarray(solution[key],dtype=np.float64).copy()
    validate_theta(candidate)
    hidden=[key for key in theta if key not in HEAD_KEYS]
    before={key:array_digest(theta[key]) for key in hidden}
    after={key:array_digest(candidate[key]) for key in hidden}
    if before!=after:raise ArithmeticError('A hidden parameter changed during head-only replacement.')
    evidence={'source_head_sha256':{key:array_digest(theta[key]) for key in HEAD_KEYS},
        'new_head_sha256':{key:array_digest(candidate[key]) for key in HEAD_KEYS},
        'hidden_sha256_before':before,'hidden_sha256_after':after,
        'hidden_unchanged':True,'hidden_slots_unchanged':sum(theta[k].size for k in hidden),
        'head_slots_written':sum(candidate[k].size for k in HEAD_KEYS),
        'head_slots_numerically_changed':sum(int(np.count_nonzero(candidate[k]!=theta[k])) for k in HEAD_KEYS)}
    if evidence['hidden_slots_unchanged']!=174 or evidence['head_slots_written']!=130:
        raise AssertionError('Original hidden/head parameter counts changed.')
    return candidate,evidence


def score_logits(logits,labels):
    logits=np.asarray(logits,dtype=np.float64);labels=np.asarray(labels,dtype=np.int64)
    if logits.shape!=(len(labels),10) or not np.isfinite(logits).all():raise ValueError('Invalid finite digit scores.')
    shifted=logits-logits.max(axis=1,keepdims=True)
    ce=np.mean(np.log(np.exp(shifted).sum(axis=1))-shifted[np.arange(len(labels)),labels])
    mse=np.sum((logits-np.eye(10)[labels])**2)/len(labels)
    return {'examples':len(labels),'accuracy':float(np.mean(logits.argmax(axis=1)==labels)),
        'cross_entropy':float(ce),'onehot_squared_error_per_example':float(mse)}
