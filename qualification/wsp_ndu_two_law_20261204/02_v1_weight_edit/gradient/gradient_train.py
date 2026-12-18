"""One fixed information-matched first-order run; no native model calls here."""
import base64
import fractions
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import time

for _name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
              'BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS']:
    os.environ[_name] = '1'

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

_thread_limit = threadpool_limits(limits=1)

F = fractions.Fraction
DELTA = 2. ** -20
MAXIMUM_ITERATIONS = 1_000_000
MAXIMUM_TRAIN_SECONDS = 300.
CHECK_INTERVAL = 1000

def sha(b):
    return hashlib.sha256(b).hexdigest()

def qr(x):
    return f'{x.numerator}/{x.denominator}'

def project(z):
    magnitude = np.minimum(np.abs(z), 16.)
    if float(np.sum(magnitude)) <= 128.:
        return np.copysign(magnitude, z)
    absolute = np.abs(z)
    lo, hi = 0., float(np.max(absolute))
    for _ in range(64):
        mid = (lo + hi) / 2.
        total = float(np.sum(np.minimum(16., np.maximum(absolute - mid, 0.))))
        if total > 128.:
            lo = mid
        else:
            hi = mid
    return np.copysign(np.minimum(16., np.maximum(absolute - hi, 0.)), z)

def run(encoded_input, expected_input_sha256, plan_sha256, output):
    total_start = time.perf_counter()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    marker = output / 'TRAINING_STARTED.json'
    with marker.open('x') as f:
        json.dump({'input_sha256':expected_input_sha256, 'plan_sha256':plan_sha256,
                   'started_unix_ns':time.time_ns()}, f, sort_keys=True)
    input_bytes = base64.b64decode(encoded_input)
    assert sha(input_bytes) == expected_input_sha256
    data = np.load(io.BytesIO(input_bytes), allow_pickle=False)
    A = data['A'].copy()
    b = data['b'].copy()
    original = data['original_head'].copy()
    final_rhs = [F(str(x)) for x in data['final_rhs']]
    assert A.shape == (651, 147) and b.shape == (651,) and original.shape == (147,)
    assert A.dtype == b.dtype == original.dtype == np.dtype('float64')
    assert len(final_rhs) == len(b)
    assert np.all(np.isfinite(A)) and np.all(np.isfinite(b)) and np.all(np.isfinite(original))
    n = len(b)
    result = {'schema':'hepta.fit53-q147-fixed-gradient.v1','status':'running',
        'plan_sha256':plan_sha256,'input_sha256':expected_input_sha256,
        'python':sys.version,'numpy':np.__version__,'platform':platform.platform(),
        'algorithm':'fixed projected FISTA; no restart; step 1/L from exact Frobenius power-of-two bound',
        'initialization':'original checkpoint, zero displacement',
        'lp_candidate_used_in_training':False,'encoder_or_native_quality_calls':0,
        'max_iterations':MAXIMUM_ITERATIONS,'max_training_seconds':MAXIMUM_TRAIN_SECONDS,
        'checks_every_iterations':CHECK_INTERVAL, 'trajectory':[]}
    try:
        prep_start = time.perf_counter()
        pools = threadpool_info()
        assert all(pool.get('num_threads') == 1 for pool in pools)
        result['native_threadpools'] = pools
        aq = [[F(float(x)) for x in row] for row in A]
        bq = [F(float(x)) for x in b]
        frob = sum((x*x for row in aq for x in row), F(0))
        bound = frob/n
        assert bound > 0
        lipschitz_q = F(1)
        while lipschitz_q < bound:
            lipschitz_q *= 2
        while lipschitz_q/2 >= bound:
            lipschitz_q /= 2
        lipschitz = float(lipschitz_q)
        assert F(lipschitz) == lipschitz_q >= bound
        result['exact_frobenius_over_n'] = qr(frob/n)
        result['safe_L_exact'] = qr(lipschitz_q)
        result['safe_L'] = lipschitz
        def objective(x):
            r = np.maximum(A @ x - b, 0.)
            return float(np.dot(r,r)/(2*n))
        analytic = A.T @ np.maximum(-b, 0.) / n
        eps = 2. ** -24
        finite_difference = []
        for j in range(147):
            v = np.zeros(147); v[j] = eps
            finite_difference.append((objective(v)-objective(-v))/(2*eps))
        gradient_error = float(np.max(np.abs(np.array(finite_difference)-analytic)))
        assert gradient_error <= lipschitz*eps + 1e-9
        identity = np.linspace(-1.,1.,147)
        assert np.array_equal(project(identity), identity)
        all_equal = project(np.full(147,20.))
        assert np.max(np.abs(all_equal - 128./147.)) <= 1e-12
        corner = np.zeros(147); corner[:2] = [32.,-32.]
        wanted = np.zeros(147); wanted[:2] = [16.,-16.]
        assert np.array_equal(project(corner), wanted)
        result['arithmetic_controls'] = {'gradient_max_error':gradient_error,
            'gradient_bound':lipschitz*eps + 1e-9,'projection_cases':3,'passed':True}
        result['preparation_and_controls_seconds'] = time.perf_counter()-prep_start
        x = np.zeros(147)
        y = np.zeros(147)
        t = 1.
        train_start = time.perf_counter()
        cpu_start = time.process_time()
        reason = None
        def record(k):
            residual = np.maximum(A @ x - b, 0.)
            gradient = A.T @ residual / n
            item = {'iteration':k,'loss':float(np.dot(residual,residual)/(2*n)),
                'max_positive_violation':float(np.max(residual)),
                'gradient_linf':float(np.max(np.abs(gradient))),
                'working_delta_l1':float(np.sum(np.abs(x))),
                'working_delta_linf':float(np.max(np.abs(x))),
                'train_seconds':time.perf_counter()-train_start}
            result['trajectory'].append(item)
            if k in (0,1000,10000,100000,1000000):
                print(json.dumps({'progress':item}),flush=True)
            return item
        record(0)
        for k in range(1,MAXIMUM_ITERATIONS+1):
            gradient = A.T @ np.maximum(A @ y - b, 0.) / n
            nxt = project(y - gradient/lipschitz)
            tnext = (1. + math.sqrt(1. + 4.*t*t))/2.
            y = nxt + ((t-1.)/tnext)*(nxt-x)
            x = nxt
            t = tnext
            if k % CHECK_INTERVAL == 0 or k == MAXIMUM_ITERATIONS:
                assert np.all(np.isfinite(x))
                item = record(k)
                if item['max_positive_violation'] <= DELTA/4.:
                    reason = 'fixed_training_residual_threshold'
                    break
                if item['train_seconds'] >= MAXIMUM_TRAIN_SECONDS:
                    reason = 'fixed_training_time_limit'
                    break
        if reason is None:
            reason = 'fixed_iteration_limit'
        result['training_seconds'] = time.perf_counter()-train_start
        result['training_cpu_seconds'] = time.process_time()-cpu_start
        result['iterations'] = k
        result['stopping_reason'] = reason
        check_start = time.perf_counter()
        raw = struct.pack('<147d', *[float(a+d) for a,d in zip(original,x)])
        (output/'gradient-head.f64le').write_bytes(raw)
        reloaded = struct.unpack('<147d',(output/'gradient-head.f64le').read_bytes())
        effective = [F(v)-F(float(o)) for v,o in zip(reloaded,original)]
        l1 = sum(map(abs,effective),F(0));linf = max(map(abs,effective))
        loss_sum = F(0);maximum = F(0);final_violations=[]
        for i,(row,rhs,final) in enumerate(zip(aq,bq,final_rhs)):
            value = sum((a*d for a,d in zip(row,effective)),F(0))
            residual = max(F(0),value-rhs)
            loss_sum += residual*residual
            maximum=max(maximum,residual)
            if value > final:
                final_violations.append({'row':i,'residual':qr(value-final)})
        exact_loss = loss_sum/(2*n)
        result['serialized_head_sha256'] = sha(raw)
        result['serialized_head_f64_le_hex'] = raw.hex()
        result['effective_delta_l1_exact'] = qr(l1)
        result['effective_delta_linf_exact'] = qr(linf)
        result['effective_delta_l1'] = float(l1)
        result['effective_delta_linf'] = float(linf)
        result['exact_budgets_pass'] = l1 <= 128 and linf <= 16
        result['final_delta_violation_count'] = len(final_violations)
        result['final_delta_violations'] = final_violations
        result['final_delta_constraints_pass'] = not final_violations
        result['internal_squared_hinge_loss_exact'] = qr(exact_loss)
        result['internal_squared_hinge_loss'] = float(exact_loss)
        result['internal_max_violation_exact'] = qr(maximum)
        result['internal_max_violation'] = float(maximum)
        result['global_objective_gap_upper_bound_exact'] = qr(exact_loss)
        result['global_gap_reason'] = 'nonnegative objective lower bound; no assertion of exact zero internal optimum'
        result['serialization_and_exact_check_seconds'] = time.perf_counter()-check_start
        result['status'] = 'trained_final_candidate_requires_single_native_comparison'
    except BaseException as error:
        result['status'] = 'failed'
        result['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        result['total_seconds'] = time.perf_counter()-total_start
        result['max_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        (output/'result.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
        print(json.dumps({k:v for k,v in result.items() if k not in ('trajectory','serialized_head_f64_le_hex','final_delta_violations')},sort_keys=True),flush=True)
    return result
