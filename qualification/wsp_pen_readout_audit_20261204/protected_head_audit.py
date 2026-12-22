from pathlib import Path
import hashlib
import io
import json
import time
import zipfile

import numpy as np
from sklearn.model_selection import train_test_split

from pen_probe import MODEL, ROOT, forward


def exact_minor(augmented):
    prime = 2147483647
    minor = np.ascontiguousarray(augmented[:49], dtype='<f8')
    matrix = np.array([[num * pow(den, -1, prime) % prime
                        for num, den in (float(x).as_integer_ratio() for x in row)]
                       for row in minor], dtype=np.int64)
    determinant = 1
    swaps = 0
    rank = 0
    pivots = []
    for col in range(49):
        found = np.flatnonzero(matrix[col:, col])
        if not len(found):
            break
        row = col + int(found[0])
        if row != col:
            matrix[[row,col]] = matrix[[col,row]]
            swaps += 1
        pivot = int(matrix[col,col])
        determinant = determinant * pivot % prime
        pivots.append(pivot)
        matrix[col] = matrix[col] * pow(pivot, -1, prime) % prime
        for row in range(col+1,49):
            matrix[row] = (matrix[row] - matrix[row,col] * matrix[col]) % prime
        rank += 1
    if swaps % 2:
        determinant = -determinant % prime
    assert rank == 49 and determinant != 0
    return {'prime':prime, 'rows':list(range(49)), 'columns':49,
            'rank':rank, 'determinant_mod_prime':determinant,
            'pivots':pivots, 'row_swaps':swaps,
            'minor_f64_le_sha256':hashlib.sha256(minor.tobytes()).hexdigest(),
            'meaning':'Exact rational affine-score rank, not a global linearity claim for F32 execution.'}


def main():
    started = time.perf_counter()
    c = np.load(ROOT/'features.npz')
    x = c['train_x'].astype(np.float64)
    y = c['train_y']
    old_logits = c['train_logits'].astype(np.float64)
    phi = np.c_[x, np.ones(len(x))]
    witness = exact_minor(phi)
    sv = np.linalg.svd(phi, compute_uv=False)
    witness['largest_singular_value'] = float(sv[0])
    witness['smallest_singular_value'] = float(sv[-1])
    witness['zero_exact_preservation_nullity'] = 0
    values = np.frombuffer(MODEL,'<f4',offset=8).copy()
    w0 = values[2174:2654].reshape(10,48).T.astype(float)
    b0 = values[2654:].astype(float)
    mu = x.mean(0); sd = x.std(0); z = (x-mu)/sd
    targets = np.eye(10)[y]
    bstar = targets.mean(0)
    objective_comparisons = []
    for name,alpha in [('ridge_17',1e-6),('mse_lbfgs_17',1e-6),('ridge_43',1e-5),('mse_lbfgs_43',1e-5)]:
        raw = np.frombuffer((ROOT/'candidates'/f'{name}.bin').read_bytes(),'<f4',offset=8)
        wr = raw[2174:2654].reshape(10,48).T.astype(float)
        br = raw[2654:].astype(float)
        w = wr*sd[:,None]; b=br+mu@wr
        gram=z.T@z/len(z)+alpha*np.eye(48)
        wstar=np.linalg.solve(gram,z.T@(targets-bstar)/len(z))
        dw=w-wstar;db=b-bstar
        diff=z@dw+db
        gap=np.square(diff).sum()/(2*len(z))+alpha*np.square(dw).sum()/2
        residual=z@w+b-targets
        gradient=np.r_[(z.T@residual/len(z)+alpha*w).ravel(),residual.mean(0)]
        optimal_residual=z@wstar+bstar-targets
        optimal_loss=np.square(optimal_residual).sum()/(2*len(z))+alpha*np.square(wstar).sum()/2
        eig=np.linalg.eigvalsh(gram)
        objective_comparisons.append({'name':name,'alpha':alpha,'optimal_loss':float(optimal_loss),
                                     'serialized_objective_gap':float(gap),
                                     'serialized_gradient_inf':float(np.abs(gradient).max()),
                                     'hessian_condition':float(eig[-1]/eig[0])})
    fit,valid=train_test_split(np.arange(len(x)),test_size=.2,random_state=20261204,stratify=y)
    m=x[fit].mean(0);s=x[fit].std(0)
    aug=np.c_[(x-m)/s,np.ones(len(x))]
    original=np.r_[w0*s[:,None],(b0+m@w0)[None,:]]
    zf=aug[fit];target=targets[fit];residual=target-zf@original
    with zipfile.ZipFile(ROOT/'pendigits.zip') as archive:
        raw_train=np.loadtxt(io.BytesIO(archive.read('pendigits.tra')),delimiter=',',dtype=np.uint8)
    arms=[]
    for count in [0,10,20,40,49]:
        protected=fit[:count]
        if count:
            _,singular,vh=np.linalg.svd(aug[protected],full_matrices=True)
            tol=max(aug[protected].shape)*np.finfo(float).eps*singular[0]
            rank=int(np.sum(singular>tol))
            null=vh[rank:].T
        else:
            rank=0;null=np.eye(49)
        if null.shape[1]:
            a=zf@null
            delta_small=np.linalg.solve(a.T@a/len(a)+1e-6*np.eye(null.shape[1]),a.T@residual/len(a))
            delta=null@delta_small
        else:delta=np.zeros((49,10))
        theta=original+delta
        raw_w=theta[:48]/s[:,None]
        raw_b=theta[48]-m@raw_w
        candidate=values.copy()
        candidate[2174:2654]=raw_w.T.astype(np.float32).ravel()
        candidate[2654:]=raw_b.astype(np.float32)
        # A zero-dimensional nullspace should retain the original bytes exactly.
        if null.shape[1]==0:candidate=values.copy()
        _,new_logits,_=forward(raw_train[:,:16],candidate)
        cp=old_logits.argmax(1)==y;cn=new_logits.argmax(1)==y
        arms.append({'protected_count':count,'constraint_rank':rank,'nullity':int(null.shape[1]),
                     'fit_accuracy':float(cn[fit].mean()),'validation_accuracy':float(cn[valid].mean()),
                     'baseline_validation_accuracy':float(cp[valid].mean()),
                     'validation_old_correct_retention':float(cn[valid][cp[valid]].mean()),
                     'protected_real_affine_drift':float(np.max(np.abs(aug[protected]@delta))) if count else None,
                     'protected_f32_logit_drift':float(np.max(np.abs(new_logits[protected]-old_logits[protected]))) if count else None,
                     'protected_bitwise_logit_equal':bool(np.array_equal(new_logits[protected].view(np.uint32),c['train_logits'][protected].view(np.uint32))) if count else None,
                     'changed_f32_words':int(np.sum(candidate.view(np.uint32)!=values.view(np.uint32))),
                     'candidate_sha256':hashlib.sha256(MODEL[:8]+candidate.tobytes()).hexdigest(),
                     'official_test_evaluated':False})
    result={'model_sha256':hashlib.sha256(MODEL).hexdigest(),
            'followup_plan_sha256':hashlib.sha256((ROOT/'FOLLOWUP_PLAN.md').read_bytes()).hexdigest(),
            'exact_rank_witness':witness,'same_objective_quality':objective_comparisons,
            'protected_exploratory_train_only':arms,'elapsed_seconds':time.perf_counter()-started}
    (ROOT/'protected_head_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
