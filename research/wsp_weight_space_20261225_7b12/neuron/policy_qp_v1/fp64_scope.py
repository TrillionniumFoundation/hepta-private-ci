"""Exact roundoff-aware exclusion for a declared standard binary64 dot class."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key] = '1'
import ast
import io
import json
import math
import sys
import time
import zipfile
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def upper_sqrt(number):
    scaled = number*(1<<160)
    root = math.isqrt(scaled.numerator//scaled.denominator)
    root += root*root*scaled.denominator < scaled.numerator
    out = F(root,1<<80)
    assert out*out >= number
    return out


def freeze():
    build = c.load(HERE/'BUILD_RECEIPT.json')
    risk = c.load(HERE.parent/'risk159_v1'/'PROTOCOL.json')
    p = dict(schema='hepta-policy159-standard-fp64-contract-v1',source=c.pin(c.read(Path(__file__))),
        verification=c.pin(c.read(HERE/'INDEPENDENT_VERIFICATION.json')),
        execution=c.pin(c.read(HERE/'LOCAL_EXECUTION_RECEIPT.json')),input=build['input'],input_path=build['input_local_path'],
        policy=risk['source_files']['policy.py'],rounding='binary64 round-to-nearest, gradual underflow',
        summation='53 products, each term included once, at most106 product/add error stages; FMA with fewer roundings allowed',
        final_addition='one binary64 q0+dot addition',parameter_domain='all finite F64 delta3x53 with exact norm<=original R',
        unit_roundoff='1/9007199254740992',underflow_half_unit='1/'+str(1<<1075),
        denominator_stages=106,arbitrary_BLAS_or_low_precision_not_claimed=True,
        historical_fenv_not_attested_here=True,actual_CPU_dtype_backend_review_separate=True,
        new_model_or_synthetic_dot_calls=0,new_parameters=0,new_worlds=0)
    c.save(HERE,'FP64_PROTOCOL.json',p)


def run():
    started = time.process_time()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    import numpy as np
    p = c.load(HERE/'FP64_PROTOCOL.json')
    c.read(Path(__file__),p['source'])
    verification = c.load(HERE/'INDEPENDENT_VERIFICATION.json',p['verification'])
    execution = c.load(HERE/'LOCAL_EXECUTION_RECEIPT.json',p['execution'])
    policy_path = HERE.parent/'risk159_v1'/'policy.py'
    policy_raw = c.read(policy_path,p['policy'])
    tree = ast.parse(policy_raw)
    residual = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name == 'residual_q')
    assert isinstance(residual.body[-1],ast.Return)
    assert ast.dump(residual.body[-1].value) == ast.dump(ast.parse('parent_q + delta @ phi',mode='eval').body)
    assert not any(isinstance(n,ast.Attribute) and n.attr in ('astype','float16','float32') for n in ast.walk(residual))
    with zipfile.ZipFile(io.BytesIO(c.read(Path(p['input_path']),p['input']))) as archive:
        meta = json.loads(archive.read('META.json'))
        with np.load(io.BytesIO(archive.read('ARRAYS.npz')),allow_pickle=False) as z:
            data = {key:z[key] for key in z.files}
    with zipfile.ZipFile(io.BytesIO(c.read(Path(execution['output'])/'work/QP_EVIDENCE.private.zip',execution['artifacts']['QP_EVIDENCE.private.zip']))) as archive:
        weights = [F(float(x)) for x in np.frombuffer(archive.read('CLOSURE_LAMBDA.f64le'),dtype='<f8')]
    assert data['phi'].dtype == data['base'].dtype == np.dtype('<f8')
    assert data['phi'].shape == (1052,53) and all(x>=0 for x in weights)
    radius = F(meta['risk_protocol']['fit']['radius'])
    u,tau,n = F(p['unit_roundoff']),F(p['underflow_half_unit']),p['denominator_stages']
    gamma = n*u/(1-n*u)
    errors = []
    largest_sum = largest_q = F(0)
    for phi,base in zip(data['phi'],data['base']):
        norm2 = sum((F(float(x))**2 for x in phi),F(0))
        absolute_sum = radius*upper_sqrt(norm2)
        dot_error = gamma*absolute_sum+n*tau/(1-n*u)
        row = [(1+u)*dot_error+u*(abs(F(float(base[a])))+absolute_sum)+tau for a in (1,2,3)]
        errors.append(row)
        largest_sum = max(largest_sum,absolute_sum)
        largest_q = max(largest_q,max(abs(F(float(base[a]))) for a in (1,2,3))+absolute_sum+dot_error)
    assert largest_q < F(1<<1022)
    weighted_error = F(0)
    for weight,state,a,b in zip(weights,data['row'],data['winner'],data['other']):
        for action in (int(a),int(b)):
            if action in (1,2,3):
                weighted_error += weight*errors[int(state)][action-1]
    beta = F(verification['exact_beta'])
    norm2 = F(verification['exact_combined_norm_squared'])
    corrected = beta-weighted_error
    assert corrected > 0 and corrected*corrected > radius*radius*norm2
    maximum_error = max(x for row in errors for x in row)
    assert maximum_error < F(1,1048576)
    needed2 = corrected*corrected/norm2
    result = dict(schema='hepta-policy159-standard-fp64-exclusion-v1',completed=True,
        protocol=c.pin(c.read(HERE/'FP64_PROTOCOL.json')),policy_source=p['policy'],
        fixed_rows=len(errors),fixed_comparisons=len(weights),parameters=159,
        original_radius=str(radius),source_AST_q0_plus_delta_matmul_phi=True,
        input_F64_verified=True,original_radius_excluded_in_declared_execution_class=True,
        exact_maximum_per_continuation_error=str(maximum_error),
        maximum_per_continuation_error_display=float(maximum_error),
        exact_weighted_error_correction=str(weighted_error),
        weighted_error_correction_display=float(weighted_error),
        exact_corrected_beta=str(corrected),corrected_beta_display=float(corrected),
        corrected_required_radius_integer_lower_bound=math.isqrt(needed2.numerator//needed2.denominator),
        corrected_required_radius_display=math.sqrt(float(needed2)),
        exact_maximum_absolute_product_sum_bound=str(largest_sum),
        maximum_absolute_product_sum_bound_display=float(largest_sum),
        exact_maximum_pre_addition_magnitude_bound=str(largest_q),
        all_intermediate_magnitude_bounds_below_2_to_1022=True,
        per_score_error_strictly_below_sparse_witness_2_to_minus20=True,
        interpretation='All original teacher actions are jointly impossible inside the original exact parameter ball for the declared standard binary64 dot-and-add execution class. This excludes neither other useful policies nor arbitrary numerical backends.',
        historical_fenv_attestation=False,actual_backend_membership_review_required=True,
        new_model_calls=0,new_dot_or_synthetic_dot_calls=0,new_optimizer_iterations=0,
        new_gradients=0,new_worlds=0,new_parameters=0,
        CPU_seconds=time.process_time()-started)
    c.save(HERE,'FP64_RESULT.json',result)
    print(json.dumps({key:result[key] for key in ('completed','maximum_per_continuation_error_display',
        'weighted_error_correction_display','corrected_required_radius_display','CPU_seconds')},sort_keys=True))


if __name__ == '__main__':
    assert len(sys.argv) == 2 and sys.argv[1] in ('--freeze','--run')
    freeze() if sys.argv[1] == '--freeze' else run()
