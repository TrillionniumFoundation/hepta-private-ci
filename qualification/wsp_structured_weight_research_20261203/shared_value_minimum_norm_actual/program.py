"""One bounded sparse minimum-delta-norm QP proposal and exact certificate.

Numerical PDHG is only a multiplier proposal. Original exact rows and finite
auxiliary boxes, not numerical convergence or objective, establish any no-go.
No neural backward/forward, RN replay, new DP, checkpoint or action selection.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import types

N = 8634
M = 24891
NNZ = 723758
DELTA = 147
MAX_UPDATES = 8192
FIXED_CHECKPOINTS = (0, 256, 1024, 4096, 8192)
PHASE_CPU = 20
PHASE_WALL = 30
RHO = F(15, 16)
DIAGNOSTIC_SOURCE_SHA = 'abd94ff754555c74449af8231727814239e70f971b028beae8b22422d85cba29'
B_SOURCE_SHA = 'c806c79d0298d5fa47413add637f1ee7e60b2a62f3f131d4d82a2d086d647256'
INITIAL_POINT_SHA = '9552f6a01a8da3e5a427590eb8b518d8d8a8454bf6876dde464a70082d807311'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def packed(value):
    return {'numerator_hex': format(value.numerator, 'x'), 'denominator_hex': format(value.denominator, 'x')}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def read(spec):
    need(type(spec) is dict and set(spec) == {'path', 'bytes', 'sha256'}, 'whole input identity')
    raw = Path(spec['path']).read_bytes()
    need(len(raw) == spec['bytes'] and sha(raw) == spec['sha256'], 'same complete bytes: '+spec['path'])
    return raw


def save(path, value, binary=False, compressed=False):
    raw = value if binary else canonical(value)+b'\n'
    if compressed:
        raw = gzip.compress(raw, mtime=0)
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def module(name, spec):
    value = types.ModuleType(name)
    value.__file__ = spec['path']
    sys.modules[name] = value
    exec(compile(read(spec), value.__file__, 'exec'), value.__dict__)
    return value


class Budget:
    def __init__(self):
        self.wall = time.monotonic()
        self.cpu = time.process_time()

    def spent(self):
        u = resource.getrusage(resource.RUSAGE_SELF)
        return {'whole_child_CPU_seconds_so_far': u.ru_utime+u.ru_stime,
                'phase_CPU_seconds': time.process_time()-self.cpu,
                'phase_wall_seconds': time.monotonic()-self.wall, 'maxrss_KiB': u.ru_maxrss}

    def check(self):
        v = self.spent()
        need(v['whole_child_CPU_seconds_so_far'] < 58 and v['phase_wall_seconds'] < 87,
             'fixed overall reserve reached; retain prefix and stop without retry')
        need(v['maxrss_KiB'] < 1500000, 'fixed periodic resident memory guard')


def numeric_profile(p):
    for spec in p['numeric_profile']['file_pins']:
        read(spec)
    np = importlib.import_module('numpy')
    scipy = importlib.import_module('scipy')
    sparse = importlib.import_module('scipy.sparse')
    need(np.__version__ == p['numeric_profile']['numpy'] and scipy.__version__ == p['numeric_profile']['scipy'],
         'fixed installed numerical proposal profile, no fallback or install')
    return np, sparse


def original_matrix(method, diag, system, stored, prior_rows, p, np, sparse, out, work, budget):
    """Bind every original exact recipe to the prior numeric CSR word order."""
    arrays = p['B_numeric_arrays']
    raw_data = read(arrays['CSR_DATA.f64le'])
    raw_index = read(arrays['CSR_INDICES.i32le'])
    raw_ptr = read(arrays['CSR_INDPTR.i32le'])
    raw_rhs = read(arrays['B_UB.f64le'])
    need(len(raw_data) == (NNZ+M)*8 and len(raw_index) == (NNZ+M)*4 and
         len(raw_ptr) == (M+1)*4 and len(raw_rhs) == M*8, 'exact original elastic matrix extents')
    data = np.frombuffer(raw_data, dtype='<f8')
    indices = np.frombuffer(raw_index, dtype='<i4')
    pointer = np.frombuffer(raw_ptr, dtype='<i4')
    negative_rhs = np.frombuffer(raw_rhs, dtype='<f8')
    need(np.isfinite(data).all() and np.isfinite(negative_rhs).all() and pointer[0] == 0 and
         pointer[-1] == len(data) and np.all(pointer[1:] > pointer[:-1]), 'finite bounded original CSR')
    need(np.all((0 <= indices) & (indices <= N)), 'all original variable indices')
    row_number = 0
    skipped = 0
    singletons, singleton_indices = [], []
    h_matrix = hashlib.sha256()
    for recipe, equality in diag.all_recipes(system):
        if (row_number+skipped) % 128 == 0:
            budget.check()
        co, rhs = system.exact_row(recipe)
        if not co:
            need(rhs <= 0 and (not equality or rhs == 0), 'unchanged exact constant tautology')
            skipped += 1
            continue
        need(row_number < M, 'no extra original row')
        power = method.normalization_power(co, rhs)
        record = {'recipe': recipe, 'rhs': packed(rhs), 'normalization_power': power,
                  'exact_nonzero_coefficients': len(co)}
        need(record == stored['rows'][row_number], 'same original exact row and normalization')
        begin, end = int(pointer[row_number]), int(pointer[row_number+1])
        need(end-begin == len(co)+1 and int(indices[end-1]) == N and
             raw_data[8*(end-1):8*end] == struct.pack('<d', -1.0), 'exactly one final elastic column')
        scale = F(1, 1 << power)
        for offset, (j, value) in enumerate(sorted(co.items())):
            position = begin+offset
            need(int(indices[position]) == j and
                 raw_data[8*position:8*(position+1)] == struct.pack('<d', -float(value*scale)),
                 'same numeric original coefficient word and column')
        need(raw_rhs[8*row_number:8*(row_number+1)] == struct.pack('<d', -float(rhs*scale)),
             'same numeric original right hand side')
        work['original_numeric_coefficient_words_bound'] += len(co)
        if recipe['kind'] == 'score':
            wi, state, action, competitor = (recipe[k] for k in ('world', 'state', 'action', 'competitor'))
            w = system.worlds[wi]
            if len(w['choices'][state]) == 1:
                singletons.append({'world_index': wi, 'world': w['id'], 'state': state, 'preferred': action,
                    'competitor': competitor, 'rhs': packed(rhs),
                    'h_row_sha256': sha(w['hraw'][392*state:392*(state+1)])})
                singleton_indices.append(row_number)
                h_matrix.update(struct.pack('<147d', *(float(co.get(j, F())) for j in range(147))))
        row_number += 1
    need(row_number == M and skipped == 12780 and work['original_numeric_coefficient_words_bound'] == NNZ,
         'all original rows, nonzero coefficients and eliminated constants')
    need(singletons == prior_rows['rows'] and singleton_indices == stored['singleton_score_row_indices'] and
         h_matrix.hexdigest() == prior_rows['matrix_f64le_sha256'], 'same2730 exact singleton score subsystem')
    work['original_linear_rows_bound'] = M
    work['constant_original_rows_verified'] = skipped
    remove = np.ones(len(data), dtype=bool)
    remove[pointer[1:]-1] = False
    # A and b are the rounded original s*[G B] and s*d. No elastic epsilon.
    a_data = -data[remove].copy()
    a_indices = indices[remove].copy()
    a_pointer = (pointer-np.arange(M+1, dtype=np.int32)).astype('<i4')
    b = -negative_rhs.copy()
    need(len(a_data) == NNZ and a_pointer[-1] == NNZ and np.all(np.abs(a_data) <= 1),
         'fixed row-normalized sparse matrix without elastic variable')
    A = sparse.csr_array((a_data, a_indices, a_pointer), shape=(M, N), copy=False)
    need(A.has_canonical_format and A.nnz == NNZ, 'no duplicate coefficients or hidden summation')
    AT = A.transpose().tocsr(copy=True)
    files = {
        'A_DATA': save(out/'NUMERIC_A_DATA.f64le', a_data.astype('<f8').tobytes(), binary=True),
        'A_INDICES': save(out/'NUMERIC_A_INDICES.i32le', a_indices.astype('<i4').tobytes(), binary=True),
        'A_INDPTR': save(out/'NUMERIC_A_INDPTR.i32le', a_pointer.astype('<i4').tobytes(), binary=True),
        'RHS': save(out/'NUMERIC_RHS.f64le', b.astype('<f8').tobytes(), binary=True)}
    return A, AT, b, files


def ceil_magnitude_units(word):
    """Smallest power-of-two >= |stored F64|, in exact 2^-1074 units."""
    word &= (1 << 63)-1
    need(word <= 0x3ff0000000000000, 'each stored row-normalized coefficient has magnitude<=1')
    if word == 0:
        return 0
    exponent, fraction = word >> 52, word & ((1 << 52)-1)
    if exponent:
        power = exponent-1023+(fraction != 0)
    else:
        power = fraction.bit_length()-1-1074
        if fraction & (fraction-1):
            power += 1
    need(-1074 <= power <= 0, 'finite dyadic magnitude upper bound')
    return 1 << (power+1074)


def upper_power(units):
    # Zero and very small rows/columns get D=1, never zero or infinity.
    units = max(units, 1 << 1074)
    top = units.bit_length()-1
    if units != 1 << top:
        top += 1
    power = top-1074
    need(0 <= power <= 20 and (1 << (power+1074)) >= units, 'finite positive exact diagonal majorant')
    return power


def precondition(A, np, out, work, budget):
    rows, columns = [0]*M, [0]*N
    words = A.data.astype('<f8', copy=False).view('<u8')
    for i in range(M):
        if i % 128 == 0:
            budget.check()
        for k in range(int(A.indptr[i]), int(A.indptr[i+1])):
            units = ceil_magnitude_units(int(words[k]))
            rows[i] += units
            columns[int(A.indices[k])] += units
            work['exact_preconditioner_coefficient_words'] += 1
    row_power = [upper_power(x) for x in rows]
    col_power = [upper_power(x) for x in columns]
    sigma = np.asarray([math.ldexp(15.0, -4-e) for e in row_power], dtype='<f8')
    tau = np.asarray([math.ldexp(15.0, -4-e) for e in col_power], dtype='<f8')
    for powers, steps in ((row_power, sigma), (col_power, tau)):
        for e, value in zip(powers, steps):
            need(math.isfinite(float(value)) and value > 0 and F.from_float(float(value)) == F(15, 1 << (4+e)),
                 'stored positive dyadic steps exactly implement15/16 divided by the power-of-two upper bound')
    need(work['exact_preconditioner_coefficient_words'] == NNZ, 'all sparse coefficients included')
    files = {
        'ROW_POWER': save(out/'D_ROW_POWER.i32le', struct.pack('<'+str(M)+'i', *row_power), binary=True),
        'COLUMN_POWER': save(out/'D_COLUMN_POWER.i32le', struct.pack('<'+str(N)+'i', *col_power), binary=True),
        'SIGMA': save(out/'SIGMA.f64le', sigma.tobytes(), binary=True),
        'TAU': save(out/'TAU.f64le', tau.tobytes(), binary=True)}
    proof = {'scope': 'exact-real interpretation of the retained rounded numeric A, not the unrounded original G/B or floating iteration trajectory',
        'coefficient_unit': '2^-1074', 'individual_bound': 'ceil power of two of each finite F64 magnitude',
        'row_and_column_sum_method': 'integer superaccumulation of these individual upper bounds',
        'zero_row_or_column_D': 1, 'rho': packed(RHO), 'squared_operator_norm_upper': packed(RHO*RHO),
        'strict_operator_bound_less_than_one': True, 'row_power_min_max': [min(row_power), max(row_power)],
        'column_power_min_max': [min(col_power), max(col_power)],
        'no_floating_convergence_or_optimality_claim': True, 'files': files}
    return sigma, tau, files, proof


def numeric_bounds(system, p, np):
    raw = read(p['B_numeric_bounds'])
    need(len(raw) == N*2*8, 'all original nonelastic numeric bound pairs')
    bounds = np.frombuffer(raw, dtype='<f8').reshape(N, 2).copy()
    need(np.isfinite(bounds).all() and np.all(bounds[:, 0] <= bounds[:, 1]), 'all proposal boxes finite and nonempty')
    for j, variable in enumerate(system.variables):
        need(F.from_float(float(bounds[j, 0])) <= variable['lower'] <= variable['upper'] <=
             F.from_float(float(bounds[j, 1])), 'same outward numeric box around exact auxiliary domain')
    # Delta is unbounded in its prox. Original t>=+/-delta and finite t boxes
    # retain the same implied coordinate bound; no original row is removed.
    return bounds


def trajectory(A, AT, b, sigma, tau, bounds, p, np, out, work, budget):
    initial_raw = read(p['B_primal'])
    need(sha(initial_raw) == INITIAL_POINT_SHA and len(initial_raw) == (N+1)*8, 'one fixed original B initialization')
    initial = np.frombuffer(initial_raw, dtype='<f8')
    need(np.isfinite(initial).all() and initial[-1] == 0, 'original epsilon0 is removed, not optimized')
    x = initial[:N].copy()
    xbar = x.copy()
    lam = np.zeros(M, dtype='<f8')
    denominator = 1.0+tau[:DELTA]
    need(np.isfinite(denominator).all() and np.all(denominator > 1), 'finite diagonal quadratic proximal denominator')
    trace = []
    files = {}
    phase_cpu, phase_wall = time.process_time(), time.monotonic()
    work['numeric_QP_trajectories'] = 1

    def snapshot(iteration):
        residual = b-A.dot(x)
        work['diagnostic_sparse_matvecs'] += 1
        objective = .5*float(np.dot(x[:DELTA], x[:DELTA]))
        upper_violation = np.maximum(bounds[DELTA:, 0]-x[DELTA:], x[DELTA:]-bounds[DELTA:, 1])
        measure = {'iteration': iteration, 'numeric_objective': objective,
            'numeric_max_original_row_violation': max(0.0, float(np.max(residual))),
            'numeric_max_auxiliary_box_violation': max(0.0, float(np.max(upper_violation))),
            'nonzero_normalized_dual': int(np.count_nonzero(lam)),
            'phase_CPU_seconds': time.process_time()-phase_cpu,
            'phase_wall_seconds': time.monotonic()-phase_wall,
            'not_a_feasibility_or_optimality_certificate': True}
        need(all(math.isfinite(value) for value in measure.values() if type(value) is float), 'finite descriptive iteration statistics')
        prefix = 'ITER_%05d' % iteration
        xp = save(out/(prefix+'.PRIMAL.f64le'), x.astype('<f8').tobytes(), binary=True)
        lp = save(out/(prefix+'.DUAL_NORMALIZED.f64le'), lam.astype('<f8').tobytes(), binary=True)
        files[prefix+'_PRIMAL'], files[prefix+'_DUAL'] = xp, lp
        measure['primal'], measure['dual_normalized'] = xp, lp
        files[prefix+'_TRACE'] = save(out/(prefix+'.TRACE.json'), measure)
        trace.append(measure)

    snapshot(0)
    status = None
    iteration = 0
    while iteration < MAX_UPDATES:
        budget.check()
        if iteration and (time.process_time()-phase_cpu >= PHASE_CPU or time.monotonic()-phase_wall >= PHASE_WALL):
            status = 'FIXED_NUMERIC_PHASE_LIMIT_LAST_COMPLETE_ITERATE'
            break
        dual_next = np.maximum(0.0, lam+sigma*(b-A.dot(xbar)))
        gradient = AT.dot(dual_next)
        proposal = x+tau*gradient
        proposal[:DELTA] /= denominator
        proposal[DELTA:] = np.clip(proposal[DELTA:], bounds[DELTA:, 0], bounds[DELTA:, 1])
        extrapolated = 2.0*proposal-x
        need(np.isfinite(dual_next).all() and np.isfinite(proposal).all() and np.isfinite(extrapolated).all(),
             'finite complete PDHG update; nonfinite state is a retained computational failure, never replaced')
        x, lam, xbar = proposal, dual_next, extrapolated
        iteration += 1
        work['numeric_QP_updates'] = iteration
        work['optimizer_sparse_matvecs'] += 2
        work['quadratic_objective_prox_evaluations'] += 1
        work['auxiliary_box_projections'] += 1
        work['dual_nonnegative_projections'] += 1
        if iteration in FIXED_CHECKPOINTS:
            snapshot(iteration)
    if status is None:
        status = 'FIXED_8192_UPDATES_COMPLETE'
    if trace[-1]['iteration'] != iteration:
        snapshot(iteration)
    need(1 <= iteration <= MAX_UPDATES and work['optimizer_sparse_matvecs'] == 2*iteration,
         'one finite trajectory and only its terminal multiplier direction')
    expected = [k for k in FIXED_CHECKPOINTS if k <= iteration]
    if iteration not in expected:
        expected.append(iteration)
    need([r['iteration'] for r in trace] == expected, 'fixed descriptive checkpoints, never selected by objective or certificate')
    result = {'status': status, 'iterations': iteration, 'max_iterations': MAX_UPDATES,
        'fixed_phase_CPU_limit': PHASE_CPU, 'fixed_phase_wall_limit': PHASE_WALL,
        'phase_CPU_seconds': time.process_time()-phase_cpu, 'phase_wall_seconds': time.monotonic()-phase_wall,
        'terminal': trace[-1], 'trace': trace, 'only_terminal_dual_is_exactly_checked': True,
        'minimum_norm_objective': '0.5*||original-anchor delta147||^2',
        'initialization': 'whole original B numeric primal excluding epsilon, unchanged; normalized dual exactly zero',
        'delta_not_projected_to_ball': True, 'no_neural_training_or_parameter_materialization': True,
        'convergence_or_global_optimum_claimed': False}
    files['TRAJECTORY'] = save(out/'NUMERIC_TRAJECTORY.json', result)
    return x, lam, files, result


def terminal_boxes(system, point, words, diag, work, budget):
    norm2 = sum((x*x for x in point[:DELTA]), F())
    result, kinds = [], {}
    violations, maximum = 0, F()
    for j, variable in enumerate(system.variables):
        if j % 256 == 0:
            budget.check()
        lo, hi = point[j]-variable['lower'], variable['upper']-point[j]
        violation = max(F(), -lo, -hi)
        item = kinds.setdefault(variable['kind'], {'count': 0, 'outside': 0, 'max_violation': F()})
        item['count'] += 1
        item['outside'] += violation > 0
        item['max_violation'] = max(item['max_violation'], violation)
        violations += violation > 0
        maximum = max(maximum, violation)
        result.append({'variable': j, 'word': words[j], 'lower_slack': packed(lo),
                       'upper_slack': packed(hi), 'inside': violation == 0})
    work['terminal_exact_variable_boxes_checked'] = N
    summary = {'delta_squared': packed(norm2), 'original_R0_squared': packed(system.radius),
        'delta_squared_minus_R0_squared': packed(norm2-system.radius),
        'delta_squared_over_R0_squared': packed(norm2/system.radius),
        'inside_original_ball': norm2 <= system.radius, 'box_violations': violations,
        'maximum_box_violation': packed(maximum),
        'by_kind': {kind: diag.serial_summary(value) for kind, value in kinds.items()},
        'no_checkpoint_created_from_this_numeric_vector': True}
    return summary, result, norm2


def exact_terminal(method, diag, system, stored, xraw, lraw, np, out, work, budget):
    # Never use CSR floating values, numerical convergence, or solver stationarity
    # in this certificate. Rebuild every original exact row and auxiliary box.
    x = np.frombuffer(xraw, dtype='<f8')
    raw_lambda = np.frombuffer(lraw, dtype='<f8')
    need(len(x) == N and len(raw_lambda) == M and np.isfinite(x).all() and
         np.isfinite(raw_lambda).all() and np.all(raw_lambda >= 0), 'finite terminal point and nonnegative normalized multipliers')
    point = [F.from_float(float(v)) for v in x]
    words = ['%016x' % u[0] for u in struct.iter_unpack('<Q', xraw)]
    mapped = []
    g, h = [F() for _ in range(DELTA)], [F() for _ in range(N-DELTA)]
    beta = F()
    row_records = []
    total = diag.blank_residual_summary()
    by_kind = {}
    for i, record in enumerate(stored['rows']):
        if i % 128 == 0:
            budget.check()
        co, rhs = system.exact_row(record['recipe'])
        need(record['rhs'] == packed(rhs) and record['normalization_power'] == method.normalization_power(co, rhs)
             and record['exact_nonzero_coefficients'] == len(co), 'same unrounded original row for proof and point residual')
        weight = F.from_float(float(raw_lambda[i]))/ (1 << record['normalization_power'])
        need(weight >= 0, 'original-scale exact dyadic lambda')
        mapped.append(packed(weight))
        beta += weight*rhs
        residual = -rhs
        for j, value in co.items():
            residual += value*point[j]
            if weight:
                if j < DELTA:
                    g[j] += weight*value
                else:
                    h[j-DELTA] += weight*value
        diag.add_residual(total, residual)
        diag.add_residual(by_kind.setdefault(record['recipe']['kind'], diag.blank_residual_summary()), residual)
        row_records.append({'row': i, 'slack_Ax_minus_d': packed(residual), 'exactly_satisfied': residual >= 0})
        work['exact_terminal_original_rows_checked'] += 1
        work['terminal_exact_row_coefficient_products'] += len(co)
    need(len(row_records) == M and work['terminal_exact_row_coefficient_products'] == NNZ, 'complete original-row proof accumulation')
    support_terms = [max(value*variable['lower'], value*variable['upper'])
                     for value, variable in zip(h, system.variables[DELTA:])]
    need(len(support_terms) == N-DELTA, 'every finite auxiliary coordinate in the support')
    support = sum(support_terms, F())
    T = beta-support
    g2 = sum((value*value for value in g), F())
    D = T-g2/2
    strict = T > 0 and T*T > system.radius*g2
    ray = T*T/(2*g2) if T > 0 and g2 > 0 else None
    alpha = T/g2 if T > 0 and g2 > 0 else None
    norm_lower = T*T/g2 if T > 0 and g2 > 0 else None
    files = {'USED_LAMBDA': save(out/'USED_LAMBDA_PRIVATE.json.gz', {'original_scale_nonnegative_lambda': mapped}, compressed=True),
             'POINT_ROWS': save(out/'POINT_ROWS_PRIVATE.json.gz', {'rows': row_records}, compressed=True)}
    sphere, box_records, norm2 = terminal_boxes(system, point, words, diag, work, budget)
    files['POINT_BOXES'] = save(out/'POINT_BOXES_PRIVATE.json.gz', {'rows': box_records}, compressed=True)
    product, selectors, products, nonlinear = diag.selectors_and_products(system, point, words, work, budget)
    files['POINT_SELECTORS'] = save(out/'POINT_SELECTORS_PRIVATE.json.gz', {'rows': selectors}, compressed=True)
    files['POINT_PRODUCTS'] = save(out/'POINT_PRODUCTS_PRIVATE.json.gz', {'rows': products}, compressed=True)
    files['POINT_FRACTIONAL_BELLMAN'] = save(out/'POINT_FRACTIONAL_BELLMAN_PRIVATE.json.gz', {'rows': nonlinear}, compressed=True)
    exact_primal_polyhedron = total['negative'] == 0 and sphere['box_violations'] == 0
    need(not (exact_primal_polyhedron and g2 == 0 and T > 0),
         'a zero-g positive-T contradiction cannot coexist with a verified exact primal')
    best_bound = max(F(), D, ray if ray is not None else F())
    gap = norm2/2-best_bound if exact_primal_polyhedron else None
    if gap is not None:
        need(gap >= 0, 'a certified exact primal cannot have negative weak-duality gap')
    certificate = {'beta': packed(beta), 'g': [packed(v) for v in g], 'h': [packed(v) for v in h],
        'finite_box_support': packed(support), 'T_beta_minus_support': packed(T), 'g_squared': packed(g2),
        'original_R0_squared': packed(system.radius), 'cauchy_squared_difference': packed(T*T-system.radius*g2),
        'strict_original_ball_goal_exclusion': strict,
        'Farkas_zero_g_positive_T': g2 == 0 and T > 0,
        'raw_QP_weak_dual_bound': packed(D), 'same_ray_best_QP_weak_dual_bound': packed(ray) if ray is not None else None,
        'same_ray_exact_scale': packed(alpha) if alpha is not None else None,
        'linear_necessary_system_norm_squared_lower': packed(norm_lower) if norm_lower is not None else None,
        'no_larger_neural_ball_extrapolation': True,
        'only_one_terminal_multiplier_direction': True, 'nonzero_original_multipliers': int(np.count_nonzero(raw_lambda)),
        'lambda_map': 'Fraction(stored nonnegative normalized lambda_i) * 2^(-original row normalization power)',
        'used_lambda': files['USED_LAMBDA'], 'exact_auxiliary_support_dimensions': N-DELTA,
        'finite_numerical_iterations_are_not_evidence_for_the_certificate': True}
    files['EXACT_CERTIFICATE'] = save(out/'EXACT_CERTIFICATE_PRIVATE.json', certificate)
    diagnostic = {'sphere_and_boxes': sphere, 'selectors_and_products': product,
        'original_row_residual': diag.serial_summary(total),
        'original_row_residual_by_kind': {kind: diag.serial_summary(value) for kind, value in by_kind.items()},
        'exact_primal_polyhedron_feasible_at_this_stored_point': exact_primal_polyhedron,
        'exact_primal_in_original_ball': exact_primal_polyhedron and norm2 <= system.radius,
        'exact_QP_primal_dual_gap_only_if_point_is_exactly_feasible': packed(gap) if gap is not None else None,
        'numeric_objective_minus_dual_is_not_reported_as_a_gap_when_primal_infeasible': True,
        'even_exact_relaxation_feasibility_would_not_certify_a_neural_model': True}
    files['TERMINAL_DIAGNOSTIC'] = save(out/'TERMINAL_POINT_DIAGNOSTIC_PRIVATE.json', diagnostic)
    work['exact_certificate_direction_checks'] = 1
    work['exact_auxiliary_support_dimensions'] = N-DELTA
    return certificate, diagnostic, files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, 'complete frozen protocol')
    p = json.loads(raw)
    need(p['review_status'] == 'APPROVED_FIXED_METHOD' and p['budget'] == {'cpu_seconds': 60, 'wall_seconds': 90},
         'one approved bounded mathematical QP proposal')
    need(read(p['source']) == Path(__file__).read_bytes() and p['diagnostic_source']['sha256'] == DIAGNOSTIC_SOURCE_SHA and
         p['B_source']['sha256'] == B_SOURCE_SHA and p['B_primal']['sha256'] == INITIAL_POINT_SHA,
         'same fixed coefficient authority and initial numeric point')
    need(p['numeric_trajectory'] == {'maximum_updates': MAX_UPDATES, 'phase_CPU_seconds': PHASE_CPU,
         'phase_wall_seconds': PHASE_WALL, 'checkpoints': list(FIXED_CHECKPOINTS), 'rho': packed(RHO)},
         'no changed solver schedule or step ratio')
    out = Path(p['output'])
    out.mkdir(parents=True, exist_ok=False)
    work, budget = Counter(), Budget()
    work.update({key: 0 for key in ('LP_calls', 'external_QP_solver_calls', 'new_model_forwards', 'new_RN_replays',
        'new_hidden_forwards', 'new_policy_DP', 'new_upper_DP', 'new_materialized_checkpoints',
        'neural_backward', 'neural_optimizer_steps', 'new_worlds', 'new_branch_nodes')})
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed88second overall wall guard')))
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed59second whole child CPU guard')))
    resource.setrlimit(resource.RLIMIT_CPU, (59, 60))
    signal.setitimer(signal.ITIMER_REAL, 88)
    try:
        claim = save(out/'CLAIM.json', {'source': p['source'], 'protocol_sha256': args.protocol_sha256,
            'same_original16_goal_and_ball': True, 'initial_point': p['B_primal'],
            'one_bounded_numeric_QP_trajectory_and_one_terminal_direction_check': True,
            'mathematical_optimizer_work_is_not_claimed_zero_gradient': True,
            'no_parameter_model_or_policy_materialization': True})
        previous = json.loads(read(p['preceding_diagnostic_result']))
        previous_cost = json.loads(read(p['preceding_diagnostic_cost']))
        need(previous_cost['status'] == 'COMPLETE_WITHIN_BUDGET' and
             previous_cost['child_result'] == p['preceding_diagnostic_result'] and
             previous['point'] == p['B_primal'] and previous['B_result'] == p['B_result'] and
             previous['source'] == p['diagnostic_source'] and
             previous['status'] == 'COMPLETE_EXACT_STORED_PRIMAL_DIAGNOSTIC_NO_MODEL_CLAIM',
             'same completed diagnostic that motivated this predeclared new convex arm')
        diag = module('minnorm_fixed_original_diagnostic_authority', p['diagnostic_source'])
        method, system, stored, _, _, prior_rows = diag.bind_and_reconstruct(p, work, budget)
        np, sparse = numeric_profile(p)
        A, AT, b, artifacts = original_matrix(method, diag, system, stored, prior_rows, p, np, sparse, out, work, budget)
        artifacts['CLAIM'] = claim
        sigma, tau, step_files, step_proof = precondition(A, np, out, work, budget)
        artifacts.update(step_files)
        bounds = numeric_bounds(system, p, np)
        artifacts['NUMERIC_BOUNDS'] = save(out/'NUMERIC_BOUND_PAIRS.f64le', bounds.astype('<f8').tobytes(), binary=True)
        artifacts['MATRIX_AND_STEPS_BINDING'] = save(out/'MATRIX_AND_STEPS_BINDING.json', {
            'original_rows': M, 'nonelastic_variables': N, 'nonelastic_nnz': NNZ,
            'original_elastic_column_removed_and_nothing_else_changed': True,
            'exact_preconditioner_proof': step_proof, 'matrix_and_step_files': dict(artifacts),
            'complete_original_exact_recipe': p['B_exact_recipes'], 'source': p['source'],
            'protocol_sha256': args.protocol_sha256})
        reserve = budget.spent()
        need(reserve['whole_child_CPU_seconds_so_far'] < 30 and reserve['phase_wall_seconds'] < 50,
             'fixed reserve for one numeric phase and one exact terminal check; no phase launched if exceeded')
        x, lam, trajectory_files, proposal = trajectory(A, AT, b, sigma, tau, bounds, p, np, out, work, budget)
        artifacts.update(trajectory_files)
        terminal_xraw = read(proposal['terminal']['primal'])
        terminal_lraw = read(proposal['terminal']['dual_normalized'])
        need(terminal_xraw == x.astype('<f8').tobytes() and terminal_lraw == lam.astype('<f8').tobytes(),
             'verify only the fully retained final numerical iterate')
        certificate, diagnostic, exact_files = exact_terminal(method, diag, system, stored, terminal_xraw,
            terminal_lraw, np, out, work, budget)
        artifacts.update(exact_files)
        budget.check()
        result = {'status': 'COMPLETE_FIXED_MINIMUM_NORM_QP_PROPOSAL_AND_EXACT_CHECK',
            'source': p['source'], 'protocol_sha256': args.protocol_sha256, 'B_result': p['B_result'],
            'initial_point': p['B_primal'], 'numeric_phase_status': proposal['status'],
            'numeric_iterations': proposal['iterations'], 'numeric_trajectory': artifacts['TRAJECTORY'],
            'strict_original_ball_goal_exclusion': certificate['strict_original_ball_goal_exclusion'],
            'exact_certificate': artifacts['EXACT_CERTIFICATE'],
            'certificate_aggregates': {key: value for key, value in certificate.items() if key not in ('g', 'h', 'used_lambda')},
            'terminal_diagnostic': artifacts['TERMINAL_DIAGNOSTIC'],
            'terminal_diagnostic_aggregates': diagnostic,
            'artifacts': artifacts, 'work': dict(work), 'phase_cost_before_final_write': budget.spent(),
            'all_original16_seen_dev': True, 'fixed_original_ball_floor_and_goal_dependent_cut_unchanged': True,
            'same_fractional_selector_and_McCormick_relaxations_retained': True,
            'no_gradient_free_optimizer_claim': True, 'no_neural_backward_or_neural_optimizer_training': True,
            'numeric_objective_or_convergence_never_substitutes_for_exact_certificate': True,
            'no_actual_policy_value_or_deployment_claim': True,
            'limits': ['If the exact direction check is not strict, the original goal remains unresolved.',
                'An exact no-go would cover the original-ball goal because the system is necessary, not just one INNER witness.',
                'A smaller terminal objective does not show a realizable parameter edit; selectors/products and original exact rows still require separate interpretation.',
                'Fixed-R0 BigM and source49 envelopes do not justify a larger-ball neural-distance theorem.',
                'This one mathematical-optimization arm does not establish which retained relaxation alone is sufficient.']}
        save(out/'RESULT.json', result)
        budget.check()
        print(json.dumps({'status': result['status'], 'iterations': proposal['iterations'],
            'numeric_phase_status': proposal['status'], 'strict_original_ball_goal_exclusion': result['strict_original_ball_goal_exclusion'],
            'terminal_inside_original_ball': diagnostic['sphere_and_boxes']['inside_original_ball'],
            'terminal_exact_primal_feasible': diagnostic['exact_primal_polyhedron_feasible_at_this_stored_point'],
            'work': dict(work)}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'FAILURE.json', {'type': type(error).__name__, 'message': str(error), 'work': dict(work),
            'no_solver_retry_repair_or_new_direction_selection': True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'COMPLETE_COST.json', {**budget.spent(), 'source': p['source'],
            'protocol_sha256': args.protocol_sha256, 'work': dict(work)})


if __name__ == '__main__':
    main()
