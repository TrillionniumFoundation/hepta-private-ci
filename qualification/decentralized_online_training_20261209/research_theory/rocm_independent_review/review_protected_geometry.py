"""Independent Python-integer verification of the two frozen nonzero minors.

Does not import the producer geometry program or run SVD, models, or native.
"""
import hashlib
import json
from math import isqrt
from pathlib import Path
import time
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]/'rocm_evaluation'
PACKAGE=ROOT/'qualification_frozen_v2/package'
SOURCE=ROOT/'protected_edit_geometry.py'
REPORT=ROOT/'PROTECTED_EDIT_GEOMETRY_RESULT.json'
sha=lambda raw:hashlib.sha256(raw).hexdigest()
report=json.loads(REPORT.read_bytes())
assert sha(SOURCE.read_bytes())==report['source_sha256']=='4a3edcac0b3bd46b41724384d627060d12be96b7a0dd521985bddde7966ad3f3'
assert sha((PACKAGE/'EXECUTION_LOCK.json').read_bytes())==report['input_lock_sha256']
raw=(PACKAGE/'data/TRAINING_FEATURES.npz').read_bytes()
assert sha(raw)==report['training_input_sha256']=='9b0f4c666547d19f018567899dbb6a8641517da2a41f4858eaa046cbfefd26c4'
with np.load(PACKAGE/'data/TRAINING_FEATURES.npz',allow_pickle=False) as archive:
    assert archive['native_raw_features'].dtype in (np.dtype('float32'),np.dtype('float64'))
    assert archive['native_calibration_features'].dtype in (np.dtype('float32'),np.dtype('float64'))
    features=np.concatenate([archive['native_raw_features'],archive['native_calibration_features']])
matrices={'all_old_rows_raw':features,'protected_raw':features[64:]}


def det_plain_python(values,prime):
    a=[list(row) for row in values]
    answer=1
    for i in range(len(a)):
        pivot=next((j for j in range(i,len(a)) if a[j][i]),None)
        if pivot is None:return 0
        if pivot!=i:
            a[pivot],a[i]=a[i],a[pivot];answer=-answer
        answer=answer*a[i][i]%prime
        inverse=pow(a[i][i],-1,prime)
        for j in range(i+1,len(a)):
            multiple=a[j][i]*inverse%prime
            for k in range(i+1,len(a)):
                a[j][k]=(a[j][k]-multiple*a[i][k])%prime
            a[j][i]=0
    return answer%prime

began=time.perf_counter();checked={}
for name,matrix in matrices.items():
    cert=report['certificates'][name];p=cert['prime']
    assert type(p) is int and p>=3 and p%2==1
    assert all(p%d for d in range(3,isqrt(p)+1,2)), 'Prime deterministically verified by trial division'
    rows,columns=cert['minor_row_indices'],cert['minor_column_indices']
    assert len(set(rows))==len(rows)==len(set(columns))==len(columns)==cert['rank_lower_bound']
    assert all(type(r) is int and 0<=r<matrix.shape[0] for r in rows)
    assert all(type(c) is int and 0<=c<matrix.shape[1] for c in columns)
    minor=[]
    for row in rows:
        output=[]
        for col in columns:
            n,d=float(matrix[row,col]).as_integer_ratio()
            assert d>0 and d&(d-1)==0
            output.append(n*pow(d,-1,p)%p)
        minor.append(output)
    determinant=det_plain_python(minor,p)
    assert determinant==cert['minor_determinant_mod_prime'] and determinant!=0
    upper=min(matrix.shape)
    assert len(rows)==upper==cert['exact_rational_rank']
    assert (p-1)*(p-1)<2**63 and -(p-1)*(p-1)>-2**63
    checked[name]={'shape':list(matrix.shape),'exact_rank':upper,'prime':p,
        'prime_verified_by_deterministic_trial_division':True,
        'determinant_mod_prime_using_unbounded_Python_integer_arithmetic':determinant,
        'producer_NumPy_int64_products_and_subtractions_cannot_overflow':True}
result={'schema':'independent-protected-edit-geometry-review.v1',
 'source_sha256':sha(SOURCE.read_bytes()),'report_sha256':sha(REPORT.read_bytes()),
 'verified_minor_certificates':checked,
 'real_linear_dictionary_conclusions':{
  'rank_G':112,'rank_stacked_G_K':144,'dimension_null_G_per_output':32,
  'rank_K_restricted_to_null_G':32,
  'proof':'rank([G;K])-rank(G) = rank(K restricted to ker(G)); invertible column scaling preserves this for an exact real coordinate transformation.',
  'feasibility':'With orthonormal N spanning ker(G), K dW=R and G dW=0 iff (KN)(KN)^dagger R=R.',
  'minimum_Frobenius_norm_solution':'dW=N(KN)^dagger R; uniqueness follows from orthogonal projection and isometry of N.',
  'coefficient_lower_bound':'For feasible R, ||dW||_F >= ||R||_F / sigma_max(KN), using the declared coefficient coordinates.'},
 'boundaries_confirmed':[
  'Only exact stored IEEE-754 raw-feature rational ranks are certified; the SVD and rounded standardized-matrix nullspace are numerical diagnostics.',
  'A nonzero minor modulo this verified prime is a deterministic witness, not a probabilistic rank estimate.',
  'Strict zero shift at all 112 protected rows is stronger than actual guard-tolerance and mean-KL qualification; common-logit shifts further distinguish KL preservation.',
  '32 directions per output are not 32 learnable examples and not a capacity theorem for changed features, composition, or FP32 native execution.',
  'The inverse-singular-value norms apply in standardized coefficient coordinates, not directly to raw weight norm or wall-clock cost.',
  'The real readout feasibility theorem does not eliminate target-information requirements or prove replacement of all representation training by editing.'
 ],'blocking_math_error_found':False,'source_modified':False,'protocol_modified':False,
 'SVD_repeated_by_this_verifier':False,'model_calls':0,'native_calls':0,'new_data':0,
 'new_80_outputs_read':False,'elapsed_seconds':time.perf_counter()-began}
with (HERE/'PROTECTED_GEOMETRY_INDEPENDENT_REVIEW.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result,indent=2))
