"""One fixed HiGHS dual-simplex numerical proposal; no exact optimality claim."""
import hashlib
from pathlib import Path
import time
import warnings
import numpy as np

SCIPY_VERSION = '1.17.0'
HIGHS_VERSION = (1, 8, 0)
CORE_SHA256 = '7661f5a0433c6ab11b6612393f2e8100c7e9e4a05baf724aa861ff051343eb5e'
EXTRA = dict(threads=1, parallel=False, random_seed=0)
OPTIONS = dict(presolve=True, maxiter=10000, time_limit=10.0,
               primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9,
               simplex_dual_edge_weight_strategy='dantzig', **EXTRA)


def source_identity():
    import scipy
    from scipy.optimize._highspy import _core
    from scipy.optimize import _linprog_highs
    from scipy.optimize._highspy import _highs_wrapper
    version = tuple(getattr(_core, 'HIGHS_VERSION_' + key) for key in ('MAJOR', 'MINOR', 'PATCH'))
    native = Path(_core.__file__).read_bytes()
    if scipy.__version__ != SCIPY_VERSION or version != HIGHS_VERSION or hashlib.sha256(native).hexdigest() != CORE_SHA256:
        raise ValueError('one predeclared local SciPy/HiGHS version and native binary')
    return dict(scipy=scipy.__version__, highs=list(version), files={Path(m.__file__).name:
        dict(bytes=Path(m.__file__).stat().st_size, sha256=hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest())
        for m in (_core, _linprog_highs, _highs_wrapper)})


def propose(matrix, rhs, parent, work, budget, prefix):
    from safe_belief_cell import finite, charge
    from scipy.optimize import linprog
    finite(parent, (4, 49)); finite(matrix, (len(rhs), 49)); finite(rhs, (len(rhs),))
    if work.get('numerical_LP_attempted', 0):
        raise RuntimeError('one LP only; no target, margin, scale or solver retry')
    authority = source_identity(); budget()
    if len(rhs) == 0:
        return None, dict(status='NO_REQUIRED_TARGET_ROWS', solver_calls=0), {}
    # Variables are49 deltas and a nonnegative epigraph t. No R/7 box is imposed.
    constraints = np.zeros((len(rhs) + 98, 50), dtype='<f8')
    bounds = np.zeros(len(rhs) + 98, dtype='<f8')
    constraints[:len(rhs), :49] = -matrix; bounds[:len(rhs)] = -rhs
    for j in range(49):
        constraints[len(rhs) + 2*j, j] = 1
        constraints[len(rhs) + 2*j + 1, j] = -1
        constraints[len(rhs) + 2*j:len(rhs) + 2*j + 2, 49] = -1
    objective = np.zeros(50, dtype='<f8'); objective[49] = 1
    record = dict(method='highs-ds', options=OPTIONS.copy(), authority=authority,
                  variables=50, rows=len(bounds), exact_optimality_proved=False,
                  feasibility_of_original_F64_policy_proved=False, original_ball_constraint_in_LP=False)
    work['LP_configuration'] = record
    prefix['report'] = record
    start_cpu, start_wall = time.process_time(), time.monotonic()
    charge(work, 'numerical_LP_attempted')
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter('always')
        result = linprog(objective, A_ub=constraints, b_ub=bounds,
                         bounds=[(None, None)] * 49 + [(0, None)], method='highs-ds', options=dict(OPTIONS))
    charge(work, 'numerical_LP_completed')
    record.update(status=int(result.status), success=bool(result.success), message=str(result.message),
                  iterations=None if result.nit is None else int(result.nit), cpu_seconds=time.process_time()-start_cpu,
                  wall_seconds=time.monotonic()-start_wall, warnings=[str(w.message) for w in observed])
    allowed = f'Unrecognized options detected: {EXTRA}. These will be passed to HiGHS verbatim.'
    record['only_expected_option_forwarding_warning'] = all(str(w.message) == allowed for w in observed)
    vectors = {}
    prefix['vectors'] = vectors
    if result.x is not None:
        vectors['LP_solution'] = np.asarray(result.x, dtype='<f8').copy()
    for name in ('ineqlin', 'eqlin', 'lower', 'upper'):
        for field in ('residual', 'marginals'):
            value = getattr(getattr(result, name, None), field, None)
            if value is not None:
                vectors[name + '_' + field] = np.asarray(value, dtype='<f8').copy()
    if result.fun is not None:
        value = float(result.fun)
        record['objective'] = value if np.isfinite(value) else None
        record['objective_hex'] = value.hex()
    budget()
    if not (result.status == 0 and result.success and record['only_expected_option_forwarding_warning']):
        record['candidate_constructed'] = False
        return None, record, vectors
    finite(vectors['LP_solution'], (50,))
    delta = vectors['LP_solution'][:49].copy(); finite(delta, (49,))
    answer = parent.copy()
    with np.errstate(over='raise', invalid='raise'):
        answer[3] = np.where(delta == 0, parent[3], parent[3] + delta)
    finite(answer, (4, 49)); vectors.update(delta=delta, head=answer)
    record['candidate_constructed'] = True
    record['next_required_gates'] = 'serialized exact full196 ball, original Q/nonhead bytes, all32 original F64 policy/occupancy/fee/value checks'
    return answer, record, vectors
