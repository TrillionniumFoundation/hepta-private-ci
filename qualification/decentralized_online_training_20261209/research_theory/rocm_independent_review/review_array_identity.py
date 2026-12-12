"""Two zero-model counterexamples for numeric equality versus FP32 bit identity."""
import hashlib
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parents[1]/'rocm_evaluation/independent_array_review.py'
raw=SOURCE.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='4ecda268ca98809709f6da031884ebfb0d127390bae7c11fa5f5537fa90360f0'
rows=[]
for name,left,right in (
    ('same_numeric_value_different_dtype',np.array([1.0],dtype=np.float32),np.array([1.0],dtype=np.float64)),
    ('positive_zero_negative_zero_same_dtype',np.array([0.0],dtype=np.float32),np.array([-0.0],dtype=np.float32))):
    old=bool(np.array_equal(left,right))
    actual_identity=(right.dtype==np.dtype('float32') and left.tobytes(order='C')==right.tobytes(order='C'))
    assert old and not actual_identity
    rows.append({'name':name,'old_numeric_array_equal':old,'new_strict_FP32_and_bytes_accepts':actual_identity,
        'left_dtype':str(left.dtype),'right_dtype':str(right.dtype),
        'left_raw_hex':left.tobytes(order='C').hex(),'right_raw_hex':right.tobytes(order='C').hex()})
result={'schema':'independent-qualification-array-reader-identity-review.v1',
 'reviewed_source_sha256':hashlib.sha256(raw).hexdigest(),'specific_predicate_false_acceptances':rows,
 'actual_qualification_data_error_claimed':False,'fix':'Strict float32 dtype plus C-order byte equality.',
 'other_review_findings':[
  'The independent KL equation logZ(z+delta)-logZ(z)-E_p[delta] correctly computes KL(parent||candidate).',
  'Removing a common shift is mathematically invariant; Decimal precision100 is a numerical cross-check, not outward-rounded certification.',
  'The 9 singleton groups plus other logsumexp cover the full vocabulary and original target mapping.',
  'Gate booleans are independently recomputed; minnorm remains part of the fixed cohort.',
  'All native shifts are read from collected arrays, not independently reexecuted; the code labels this limitation.',
  'The numerical reader must be composed with separate exact bootstrap and full archive custody verification.'
 ],'model_calls':0,'native_calls':0,'network_calls':0,'real_176_arrays_read_by_this_probe':False,
 'new_80_outputs_read':False,'semantic_execution_authorized':False}
with (HERE/'ARRAY_REVIEW_INDEPENDENT_IDENTITY_FINDING.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result,indent=2))
