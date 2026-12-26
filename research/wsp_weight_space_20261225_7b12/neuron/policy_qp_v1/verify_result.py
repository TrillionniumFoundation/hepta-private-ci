"""Independently verify saved QP evidence and a robust score-perturbation bound."""
import hashlib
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


def sqrt_up(value,bits=80):
    scaled = value*(1<<(2*bits))
    root = math.isqrt(scaled.numerator//scaled.denominator)
    if root*root*scaled.denominator < scaled.numerator:
        root += 1
    result = F(root,1<<bits)
    assert result*result >= value
    return result


def main():
    start = time.process_time()
    import numpy as np
    build = c.load(HERE/'BUILD_RECEIPT.json')
    receipt = c.load(HERE/'LOCAL_EXECUTION_RECEIPT.json')
    work = Path(receipt['output'])/'work'
    summary_raw = c.read(work/'SUMMARY.json',receipt['artifacts']['SUMMARY.json'])
    summary = json.loads(summary_raw)
    assert summary['completed'] and summary['source'] == build['source']
    raw = c.read(work/'QP_EVIDENCE.private.zip',receipt['artifacts']['QP_EVIDENCE.private.zip'])
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        manifest = json.loads(archive.read('MANIFEST.json'))
        assert set(archive.namelist()) == set(manifest)|{'MANIFEST.json'}
        assert len(archive.namelist()) == len(set(archive.namelist()))
        for name,pin in manifest.items():
            assert c.pin(archive.read(name)) == pin
        assert archive.read('RESULT.json') == summary_raw
        multiplier_raw = archive.read('CLOSURE_LAMBDA.f64le')
        candidate_raw = archive.read('CLOSURE_DELTA159.f64le')
    with zipfile.ZipFile(io.BytesIO(c.read(Path(build['input_local_path']),build['input']))) as archive:
        data_raw = archive.read('ARRAYS.npz')
        assert c.pin(data_raw) == summary['contract']['arrays']
        metadata = archive.read('META.json')
        assert c.pin(metadata) == summary['contract']['metadata']
    with np.load(io.BytesIO(data_raw),allow_pickle=False) as archive:
        data = {key:archive[key] for key in archive.files}
    lam = [F(float(v)) for v in np.frombuffer(multiplier_raw,dtype='<f8')]
    assert len(lam) == 2765 and all(v >= 0 for v in lam)
    phi = [[F(float(v)) for v in row] for row in data['phi']]
    base = [[F(float(v)) for v in row] for row in data['base']]
    # This verifies each sparse row directly, without the producer's per-state
    # coefficient coalescing. The exact certificate may use a nonconverged dual.
    vector = [F(0)]*159
    beta,score_error_weight = F(0),F(0)
    products = 0
    for weight,n,a,b in zip(lam,data['row'],data['winner'],data['other']):
        n,a,b = int(n),int(a),int(b)
        beta += weight*(base[n][b]-base[n][a])
        score_error_weight += weight*(int(a in (1,2,3))+int(b in (1,2,3)))
        for action,sign in ((a,1),(b,-1)):
            if action in (1,2,3) and weight:
                for j in range(53):
                    vector[(action-1)*53+j] += sign*weight*phi[n][j]
                    products += 1
    norm2 = sum((v*v for v in vector),F(0))
    arm = summary['arms']['closure']
    certificate = arm['certificate']
    radius = F(summary['contract']['radius'])
    assert beta == F(certificate['beta']) and norm2 == F(certificate['dual_vector_norm_squared'])
    assert beta > 0 and beta*beta > radius*radius*norm2
    assert F(certificate['necessary_radius_squared']) == beta*beta/norm2
    candidate = [F(float(v)) for v in np.frombuffer(candidate_raw,dtype='<f8')]
    assert len(candidate) == 159
    assert sum((v*v for v in candidate),F(0)) == F(certificate['candidate']['norm_squared'])
    assert F(certificate['candidate']['norm_squared']) > radius*radius
    assert summary['arms']['strict_margin']['actual_queries'] == 0
    assert summary['actual_F64_decoder_rows_completed'] == 0 and not summary['any_full_PMF_eligible']
    assert summary['real_QP_queries_completed'] == 1
    assert summary['completed_dual_gradient_evaluations'] == arm['function_calls_completed'] == 4116
    assert arm['accepted_iterations'] == 4096 and not arm['optimizer_success']
    conservative_gap = beta-radius*sqrt_up(norm2)
    uniform_error_lower = conservative_gap/score_error_weight
    assert uniform_error_lower > 0
    integer_lower = math.isqrt((beta*beta/norm2).numerator//(beta*beta/norm2).denominator)
    report = dict(schema='hepta-policy159-qp-independent-verification-v1',completed=True,
        package=receipt['artifacts']['QP_EVIDENCE.private.zip'],summary=receipt['artifacts']['SUMMARY.json'],
        archive_members_verified=len(manifest),certificate_summation='direct sparse row accumulation, no per-state coalescing',
        exact_sparse_multiply_adds=products,exact_beta=str(beta),exact_combined_norm_squared=str(norm2),
        exact_original_radius_excluded=True,required_radius_integer_lower_bound=integer_lower,
        required_radius_display=math.sqrt(float(beta*beta/norm2)),
        exact_nonnegative_weighted_score_error_factor=str(score_error_weight),
        uniform_continuation_score_error_lower_bound=str(uniform_error_lower),
        uniform_continuation_score_error_lower_bound_display=float(uniform_error_lower),
        interpretation='Even arbitrary per-continuation score perturbations strictly below this bound cannot rescue the teacher policy inside R; membership of an actual floating backend in that envelope requires a separate rounding proof.',
        solver_convergence_required=False,optimizer_reported_success=False,
        new_QP_queries=0,new_optimizer_iterations=0,new_model_calls=0,new_gradients=0,new_worlds=0,
        CPU_seconds=time.process_time()-start)
    c.save(HERE,'INDEPENDENT_VERIFICATION.json',report)
    c.save(HERE,'QP_RESULT.json',summary_raw,binary=True)
    print(c.encoded(report).decode())


if __name__ == '__main__':
    main()
