"""One exact PRICE elimination and necessary full256 ACT budget bounds.

Frozen exposed caches only. No QP, LP, candidate, model, decoder, or training.
The intercept is the saved rounded base-logit difference, not exact W h+b.
"""
from fractions import Fraction as F
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import resource
import signal
import stat
import sys
import time
import traceback


SCHEMA = 'hepta.act-full256-price-lower.v1'
ARMS = ('raw_only', 'ideal_v2_only', 'raw_and_ideal_v2')
REFS = ('historical_parent_base', 'prospective_child_merged')
COUNTS = dict(PRICE_eliminations_started=0, PRICE_eliminations_completed=0,
              saved_affine_identity_rows_verified=0,
              Bareiss_pivots_completed=0, Bareiss_integer_updates=0,
              integer_backsub_RHS_completed=0, integer_backsub_divisions=0,
              solution_residual_rows_checked=0, M_rows_saved=0,
              M_symmetry_pairs_checked=0, centers_saved=0,
              original_coordinate_PRICE_residuals_checked=0,
              bound_rows_saved=0, sqrt_intervals=0,
              QP=0, LP=0, active_faces=0, candidate_directions=0,
              machine_parameter_writes=0, encoder=0, head=0, decoder=0,
              backward=0, native=0, new_labels=0, F32_reconstruction=0)
WORK = {}
SIGNALS = []
START_CPU = time.process_time()
START_WALL = time.monotonic()
FINALIZING = False


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def fq(obj):
    need(isinstance(obj, dict) and set(obj) == {'numerator', 'denominator'},
         'canonical rational object')
    n, d = int(obj['numerator']), int(obj['denominator'])
    need(d > 0, 'positive rational denominator')
    value = F(n, d)
    need(value.numerator == n and value.denominator == d, 'reduced rational input')
    return value


def serial(obj):
    if isinstance(obj, F):
        return dict(numerator=str(obj.numerator), denominator=str(obj.denominator))
    if isinstance(obj, dict):
        return {key: serial(value) for key, value in obj.items()}
    if isinstance(obj, (tuple, list)):
        return [serial(value) for value in obj]
    return obj


def encoded(obj, pretty=True):
    return (json.dumps(serial(obj), ensure_ascii=False, sort_keys=True,
                       indent=2 if pretty else None, allow_nan=False) + '\n').encode()


def dot(a, b):
    need(len(a) == len(b), 'dot dimensions')
    return sum((x*y for x, y in zip(a, b)), F())


def idot(a, b):
    need(len(a) == len(b), 'integer dot dimensions')
    return sum(x*y for x, y in zip(a, b))


def checked_read(path, expected, cap=16*2**20):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, 'bounded regular input')
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(all(getattr(before, x) == getattr(after, x) for x in fields), 'stable input read')
    actual = pin(raw)
    need(actual == expected, 'frozen input identity: '+path.name)
    return raw, dict(path=str(path), **actual,
                     stat={key: str(getattr(after, key)) for key in fields})


class Writer:
    def __init__(self, directory, limits):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.limits = limits
        self.total = 0
        self.entries = {}

    def _reserve(self, name, amount, append):
        need(Path(name).name == name, 'one output basename')
        old = self.entries.get(name, {}).get('bytes', 0)
        need(append or not old, 'no output replacement')
        need(old+amount <= self.limits['per_artifact_bytes'], 'per-artifact output limit')
        need(self.total+amount <= self.limits['total_artifact_bytes'], 'total output limit')

    def write(self, name, obj):
        raw = encoded(obj)
        self._reserve(name, len(raw), False)
        with (self.directory/name).open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.total += len(raw)
        self.entries[name] = pin(raw)
        return self.entries[name]

    def append(self, name, obj):
        raw = encoded(obj, pretty=False)
        self._reserve(name, len(raw), True)
        old = self.entries.get(name, {}).get('bytes', 0)
        mode = 'ab' if name in self.entries else 'xb'
        with (self.directory/name).open(mode) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.total += len(raw)
        self.entries[name] = dict(bytes=old+len(raw), sha256=None)
        return pin(raw)

    def inventory(self):
        result = {}
        for name, expected in self.entries.items():
            raw = (self.directory/name).read_bytes()
            need(len(raw) == expected['bytes'], 'output length before final receipt')
            actual = pin(raw)
            need(expected['sha256'] is None or expected == actual, 'immutable completed output')
            result[name] = actual
        return result


def checkpoint(phase, protocol):
    WORK['phase'] = phase
    limits = protocol['resources']
    if time.process_time()-START_CPU > limits['work_CPU_seconds']:
        raise TimeoutError('predeclared work CPU budget; no scientific continuation')
    if time.monotonic()-START_WALL > limits['work_wall_seconds']:
        raise TimeoutError('predeclared work wall budget; no scientific continuation')


def signal_stop(signum, frame):
    SIGNALS.append(dict(number=signum, name=signal.Signals(signum).name,
                        phase=WORK.get('phase'), finalizing=FINALIZING,
                        CPU_seconds=time.process_time()-START_CPU,
                        wall_seconds=time.monotonic()-START_WALL))
    if FINALIZING:
        raise SystemExit(124)
    raise TimeoutError('resource signal '+signal.Signals(signum).name)


def sqrt_interval(q, bits=80):
    need(q >= 0, 'nonnegative squared bound')
    scale = 1 << bits
    k = math.isqrt(q.numerator*scale*scale//q.denominator)
    lo = F(k, scale)
    hi = lo if lo*lo == q else F(k+1, scale)
    need(lo*lo <= q <= hi*hi, 'independent outward square check')
    COUNTS['sqrt_intervals'] += 1
    return dict(lower=lo, upper=hi)


def configure(protocol):
    limits = protocol['resources']
    need(limits == dict(work_CPU_seconds=75, work_wall_seconds=100,
        CPU_soft_seconds=90, CPU_hard_seconds=110, alarm_seconds=140,
        address_space_bytes=512*2**20, per_artifact_bytes=16*2**20,
        total_artifact_bytes=64*2**20, affinity_count=1, nice=19),
        'fixed bounded resource contract')
    resource.setrlimit(resource.RLIMIT_AS, (limits['address_space_bytes'],)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (limits['CPU_soft_seconds'], limits['CPU_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits['per_artifact_bytes'],)*2)
    allowed = sorted(os.sched_getaffinity(0))
    need(allowed, 'available CPU affinity')
    os.sched_setaffinity(0, {allowed[0]})
    nice_before = os.getpriority(os.PRIO_PROCESS, 0)
    if nice_before < limits['nice']:
        os.nice(limits['nice']-nice_before)
    signal.signal(signal.SIGXCPU, signal_stop)
    signal.signal(signal.SIGALRM, signal_stop)
    signal.alarm(limits['alarm_seconds'])
    return dict(actual_getrlimit=dict(
        CPU=list(resource.getrlimit(resource.RLIMIT_CPU)),
        AS=list(resource.getrlimit(resource.RLIMIT_AS)),
        FSIZE=list(resource.getrlimit(resource.RLIMIT_FSIZE))),
        affinity_before=allowed, affinity_after=sorted(os.sched_getaffinity(0)),
        nice_before=nice_before, nice_after=os.getpriority(os.PRIO_PROCESS, 0),
        enforcement_scope='requested and immediate process readback; no independent kernel/cgroup proof')


def load_inputs(protocol, input_dir, writer):
    documents, before = {}, {}
    for name, entry in protocol['inputs'].items():
        need(Path(entry['file']).name == entry['file'], 'fixed input basename')
        raw, receipt = checked_read(input_dir/entry['file'], entry['identity'])
        before[name] = receipt
        writer.append('INPUTS_BEFORE.jsonl', dict(name=name, **receipt))
        if entry['format'] == 'json':
            documents[name] = json.loads(raw)
        else:
            need(entry['format'] == 'source_identity_only', 'frozen input format')
    WORK['input_names_before_verified'] = list(before)
    return documents, before


def bind_inputs(doc, protocol):
    phase = doc['phase_a_result']
    pp = doc['phase_a_protocol']
    structure = doc['structure']
    anchors = doc['anchors']
    audit = doc['root_audit_result']
    ap = doc['root_audit_protocol']
    noop = doc['noop_result']
    ids = {key: value['identity'] for key, value in protocol['inputs'].items()}
    need(phase['status'] == 'completed_exact_anchor_analysis', 'completed prior phase A')
    need(phase['source'] == ids['phase_a_source'] and phase['protocol'] == ids['phase_a_protocol'],
         'phase-A source and protocol bindings')
    need(phase['structure'] == ids['structure'] and phase['witnesses'] == ids['anchors'],
         'phase-A data bindings')
    need(pp['source_files']['SOURCE.py'] == ids['phase_a_source'], 'original source pin')
    need(audit['passed'] and audit['inputs_unchanged'], 'qualified independent original-coordinate audit')
    need(audit['source'] == ids['root_audit_source'] and audit['protocol'] == ids['root_audit_protocol'],
         'independent audit source and protocol bindings')
    need(audit['rank_proof']['integer_Gram_rebuilt_from_F32'] and
         audit['rank_proof']['rank_K'] == 72 and audit['rank_proof']['rank_PRICE'] == 32 and
         audit['rank_proof']['fixed_prime'] == 65521 and
         audit['rank_proof']['determinant_mod_prime'] == 41083,
         'inherited independent full-rank evidence')
    for audit_name, name in [('original_source', 'phase_a_source'),
        ('original_protocol', 'phase_a_protocol'), ('result', 'phase_a_result'),
        ('structure', 'structure'), ('witnesses', 'anchors')]:
        need(audit['input_pins'][audit_name] == ids[name], 'audit input binding: '+name)
    need(audit['input_pins']['NOOP_archive'] == pp['NOOP_archive'] == structure['NOOP_archive'],
         'same NOOP archive in inherited input chain')
    need(audit['input_pins']['geometry'] == pp['geometry_certificate'] == structure['geometry_certificate'],
         'same original geometry in inherited input chain')
    need(pp['NOOP_result'] == ids['noop_result'], 'same actual NOOP result')
    need(noop['status'] == 'passed' and noop['all_72_noop_word_equal'] and
         noop['parameter_words_unchanged'] and noop['counts']['head_returned'] == 72,
         'actual NOOP observations already qualified')
    need(anchors['structure'] == ids['structure'], 'anchor table source')
    need(structure['K_rank']['rank'] == 72 and
         structure['K_rank']['independent_rows'] == list(range(72)),
         'fixed original Gram row ordering; no adaptive reordering')
    need(anchors['gram']['all_Gram_residuals_zero'], 'inherited exact Gram qualification')
    need([r['name'] for r in anchors['references']] == list(REFS), 'two fixed references')
    need(len(noop['v2_observations']) == 72 and
         [x['index'] for x in noop['v2_observations']] == list(range(72)), 'actual row identities')
    need(all('target' not in row for row in noop['v2_observations'][:32]), 'PRICE has no ACT labels')
    need(structure['targets'][:32] == [None]*32 and
         structure['targets'][32:] == [row['target'] for row in noop['v2_observations'][32:]],
         'same forty exposed targets')
    need(structure['targets'][32:].count(0) == structure['targets'][32:].count(1) == 20,
         'original balanced forty target identities')
    # Reading the pinned audit protocol binds its original bytes without importing its code.
    need(isinstance(ap, dict) and ap, 'nonempty pinned independent audit protocol')
    return structure, anchors, noop


def solve_price_integer(gram, integer_rhs, scales, writer, protocol):
    """One 32x32 positive-definite integer Bareiss elimination; 42 RHS.

    Return Z_j=det(G)*G^{-1}*integer_rhs_j. The actual rational
    solution for RHS j is Z_j/(det(G)*scales[j]). No second factorization.
    """
    n, nrhs = 32, 42
    need(len(gram) == n and all(len(row) == n for row in gram), 'PRICE Gram shape')
    need(len(integer_rhs) == nrhs and all(len(col) == n for col in integer_rhs), 'forty-two RHS')
    matrix = [gram[i][:]+[col[i] for col in integer_rhs] for i in range(n)]
    WORK['price_augmented_matrix'] = matrix
    WORK['price_integer_rhs'] = integer_rhs
    WORK['price_rhs_scales'] = scales
    WORK['current_price_pivot'] = -1
    COUNTS['PRICE_eliminations_started'] += 1
    previous = 1
    for k in range(n-1):
        checkpoint('PRICE Bareiss pivot '+str(k), protocol)
        WORK['current_price_pivot'] = k
        pivot = matrix[k][k]
        need(pivot > 0, 'positive PRICE principal minor; no fallback')
        for i in range(k+1, n):
            factor = matrix[i][k]
            for j in range(k+1, n+nrhs):
                value = pivot*matrix[i][j]-factor*matrix[k][j]
                need(value % previous == 0, 'exact integer Bareiss division')
                matrix[i][j] = value//previous
                COUNTS['Bareiss_integer_updates'] += 1
            matrix[i][k] = 0
        previous = pivot
        COUNTS['Bareiss_pivots_completed'] += 1
        writer.append('ELIMINATION_TRACE.jsonl', dict(pivot_index=k,
            positive_pivot=str(pivot), completed_integer_updates=COUNTS['Bareiss_integer_updates']))
    det = matrix[-1][n-1]
    need(det > 0, 'positive PRICE determinant')
    COUNTS['PRICE_eliminations_completed'] += 1
    need(COUNTS['Bareiss_integer_updates'] == 31248, 'fixed Bareiss work count')
    columns = []
    for j in range(nrhs):
        checkpoint('PRICE back substitution RHS '+str(j), protocol)
        z = [0]*n
        for i in range(n-1, -1, -1):
            value = det*matrix[i][n+j]-sum(matrix[i][k]*z[k] for k in range(i+1, n))
            need(value % matrix[i][i] == 0, 'integer adjugate back substitution')
            z[i] = value//matrix[i][i]
            COUNTS['integer_backsub_divisions'] += 1
        for i in range(n):
            need(idot(gram[i], z) == det*integer_rhs[j][i], 'independent exact PRICE residual')
            COUNTS['solution_residual_rows_checked'] += 1
        columns.append(z)
        COUNTS['integer_backsub_RHS_completed'] += 1
        writer.append('PRICE_SOLVED_RHS.private.jsonl', dict(rhs_index=j,
            denominator_factor=str(scales[j]), determinant=str(det), Z=[str(x) for x in z],
            exact_residual_rows_verified=n))
    WORK.pop('price_augmented_matrix')
    WORK.pop('price_integer_rhs')
    WORK.pop('price_rhs_scales')
    return det, columns


def interval(arm, target, temperature, theta_low, theta_high):
    if arm == 'raw_only':
        return (F(), None, False) if target == 0 else (None, F(), True)
    if target == 0:
        return theta_low, 10*temperature, False
    return -10*temperature, theta_high if arm == 'ideal_v2_only' else F(), True


def original_error(arm, observation):
    raw_bad = observation['raw_action'] != observation['target']
    signal_name = observation['recommendation']
    need(signal_name in ('RESEARCH_ONLY_ACT_CANDIDATE', 'ESCALATE_RESEARCH_ONLY'),
         'only the two actually saved research recommendations')
    recommendation_class = 0 if signal_name == 'RESEARCH_ONLY_ACT_CANDIDATE' else 1
    recommendation_bad = recommendation_class != observation['target']
    return raw_bad if arm == 'raw_only' else recommendation_bad if arm == 'ideal_v2_only' else (raw_bad or recommendation_bad)


def evaluate(doc, protocol, writer, result):
    structure, anchors, noop = bind_inputs(doc, protocol)
    K = structure['primitive_K']
    need(len(K) == 72 and all(len(row) == 256 for row in K) and
         all(type(x) is int for row in K for x in row), 'original primitive 72x256 integer rows')
    scales = [fq(x) for x in structure['row_scales']]
    need(len(scales) == 72 and all(x > 0 for x in scales), 'positive exact original row scales')
    full_gram = anchors['gram']['gram']
    need(len(full_gram) == 72 and all(len(row) == 72 for row in full_gram) and
         all(type(x) is int for row in full_gram for x in row), 'inherited integer Gram shape')
    need(all(full_gram[i][j] == full_gram[j][i] for i in range(72) for j in range(i)),
         'inherited Gram symmetry')
    need(all(full_gram[i][i] > 0 for i in range(72)), 'positive inherited row norms')
    gram = [row[:32] for row in full_gram[:32]]
    cross = [[full_gram[i][32+j] for j in range(40)] for i in range(32)]
    old_v = [fq(x) for x in structure['old_v']]
    base_gap = [fq(x) for x in structure['saved_rounded_base_gaps']]
    old_gap = [fq(x) for x in structure['inherited_ideal_child_gaps']]
    target = structure['targets']
    need(len(old_v) == 256 and all(x == 0 for x in old_v[64:]), 'original supported direction with zero tail')
    need(len(base_gap) == len(old_gap) == len(target) == 72, 'fixed inherited affine row extent')
    B = [fq(x) for x in structure['fixed_B']]
    need(len(B) == 2 and B[0] == -B[1] and B[0] != 0, 'fixed antisymmetric nonzero B')
    temperature = fq(structure['temperature'])
    theta_low, theta_high = fq(structure['frozen_threshold_low']), fq(structure['frozen_threshold_high'])
    need(temperature == F(2753449, 1024) and 0 < theta_low < theta_high < 10*temperature,
         'frozen original temperature and outer threshold bracket')
    limit = fq(protocol['old_ideal_limit'])
    need(limit == F(5764607523034235, 1152921504606846976),
         'original binary64 0.005 value, not substituted by 1/200')
    COUNTS['saved_affine_identity_rows_verified'] = 0
    for i in range(72):
        checkpoint('inherited affine identity '+str(i), protocol)
        need(base_gap[i]+scales[i]*dot(K[i], old_v) == old_gap[i], 'original saved affine identity')
        COUNTS['saved_affine_identity_rows_verified'] += 1
    refs = []
    for item in anchors['references']:
        center = [fq(x) for x in item['center_v']]
        E, N, radius2 = (fq(item[k]) for k in ('perpendicular_residue_squared',
            'reference_squared', 'old_ideal_layer_radius_squared'))
        need(len(center) == 256 and all(x == 0 for x in center[64:]), 'inherited reference zero tail')
        need(E >= 0 and N > 0 and radius2 == limit*limit*N, 'same original ideal budget identity')
        refs.append(dict(name=item['name'], center=center, E=E, N=N, radius2=radius2))
    observations = noop['v2_observations']
    for i in range(32, 72):
        need(observations[i]['raw_action'] in (0, 1) and
             observations[i]['raw_correct'] == (observations[i]['raw_action'] == target[i]),
             'saved actual raw error identity')
    source_bound = dict(schema=SCHEMA+'.inputs', fixed_information=dict(
        direction='v=delta_W_ACT0-delta_W_ESC1', intercept='saved rounded base logit difference',
        PRICE='same 32 ACT-branch ideal outputs; no price-forecast loss or output-byte claim',
        ACT='same exposed forty labels', full_dimension=256, actual_softmax_qualified=False,
        original_norm_gate_evaluated=False), inherited_input_pins={k: v['identity'] for k, v in protocol['inputs'].items()},
        temperature=temperature, theta_low=theta_low, theta_high=theta_high, old_ideal_limit=limit,
        base_gaps=base_gap, old_ideal_gaps=old_gap, original_targets=target,
        original_errors={arm: [i for i in range(32, 72) if original_error(arm, observations[i])] for arm in ARMS},
        row_scales=scales, reference_order=list(REFS), inherited_rank_K=72, inherited_rank_PRICE=32,
        Gram_rebuilt_in_this_run=False, Gram_source='pinned phase A plus pinned independent root audit')
    writer.write('BOUND_INPUTS.private.json', source_bound)
    # RHS 0..39 are the forty primitive ACT cross-Gram columns; 40..41
    # are P_primitive*(old_v-reference_center), integerized independently.
    integer_rhs = [[cross[i][j] for i in range(32)] for j in range(40)]
    rhs_scales = [1]*40
    for ref in refs:
        d = [dot(row, [x-y for x, y in zip(old_v, ref['center'])]) for row in K[:32]]
        scale = math.lcm(*(value.denominator for value in d))
        ints = [int(value*scale) for value in d]
        need(all(F(value, scale) == actual for value, actual in zip(ints, d)), 'exact reference RHS scaling')
        integer_rhs.append(ints)
        rhs_scales.append(scale)
    writer.write('PRICE_SYSTEM.private.json', dict(schema=SCHEMA+'.price_system',
        primitive_Gram=gram, integer_RHS=integer_rhs, RHS_scales=[str(x) for x in rhs_scales],
        RHS_order=[dict(kind='ACT_cross', global_index=i) for i in range(32, 72)]+
                  [dict(kind='reference_displacement', reference=r['name']) for r in refs]))
    det, columns = solve_price_integer(gram, integer_rhs, rhs_scales, writer, protocol)
    writer.write('PRICE_SOLUTION_SUMMARY.json', dict(schema=SCHEMA+'.price_solution', determinant=str(det),
        exact_RHS=42, exact_residual_rows=42*32, formula='actual solution_j = Z_j/(determinant*RHS_scale_j)',
        per_RHS_file='PRICE_SOLVED_RHS.private.jsonl'))
    M = []
    for i in range(40):
        checkpoint('Schur row '+str(i), protocol)
        nums = [det*full_gram[32+i][32+j]-sum(cross[k][i]*columns[j][k] for k in range(32))
                for j in range(40)]
        row = [scales[32+i]*scales[32+j]*F(nums[j], det) for j in range(40)]
        need(row[i] > 0, 'positive exact projected ACT diagonal')
        for j in range(i):
            need(row[j] == M[j][i], 'independent computed Schur symmetry')
            COUNTS['M_symmetry_pairs_checked'] += 1
        M.append(row)
        writer.write('M_ROW_'+str(i).zfill(2)+'.private.json', dict(schema=SCHEMA+'.M_row',
            local_index=i, global_index=32+i, row_scale=scales[32+i],
            primitive_Schur_numerators=[str(x) for x in nums], common_denominator=str(det),
            real_M_row=row, diagonal_positive=True, previous_symmetry_entries_checked=i))
        COUNTS['M_rows_saved'] += 1
    result['M'] = dict(shape=[40, 40], exact_symmetry_pairs=COUNTS['M_symmetry_pairs_checked'],
        positive_diagonals=40, SPD_justification='inherited full rank72 and PRICE rank32; no new M factorization')
    all_summaries = []
    for rindex, ref in enumerate(refs):
        checkpoint('reference center '+ref['name'], protocol)
        z, scale = columns[40+rindex], rhs_scales[40+rindex]
        denominator = det*scale
        displacement_nums = [sum(K[i][j]*z[i] for i in range(32)) for j in range(256)]
        displacement = [F(x, denominator) for x in displacement_nums]
        cbar = [x+y for x, y in zip(ref['center'], displacement)]
        price_distance2 = F(sum(x*x for x in displacement_nums), denominator*denominator)
        need(price_distance2 == F(idot(integer_rhs[40+rindex], z), det*scale*scale),
             'original256 PRICE displacement norm versus dual identity')
        for i in range(32):
            need(idot(K[i], displacement_nums) == det*integer_rhs[40+rindex][i],
                 'original256 PRICE residual; not merely stored Gram evaluation')
            COUNTS['original_coordinate_PRICE_residuals_checked'] += 1
        C = ref['E']+price_distance2/2
        need(C >= ref['E'], 'nonnegative PRICE projection cost')
        common_center_den = math.lcm(*(x.denominator for x in cbar))
        center_ints = [int(x*common_center_den) for x in cbar]
        need(all(F(n, common_center_den) == value for n, value in zip(center_ints, cbar)), 'exact center integerization')
        gbar = [base_gap[i]+scales[i]*F(idot(K[i], center_ints), common_center_den) for i in range(32, 72)]
        center_record = dict(schema=SCHEMA+'.center', reference=ref['name'], center_v=cbar,
            PRICE_displacement=displacement, PRICE_displacement_squared=price_distance2,
            E_perpendicular=ref['E'], PRICE_cost_C=C, reference_squared_N=ref['N'],
            old_radius_squared=ref['radius2'], old_ideal_limit=limit,
            PRICE_alone_excludes_old_ideal_budget=C > ref['radius2'],
            PRICE_only_necessary_relative_squared=C/ref['N'],
            PRICE_only_necessary_relative_interval=sqrt_interval(C/ref['N']),
            gbar_ACT40=gbar, original256_PRICE_residuals_zero=True,
            center_is_nuisance_projection_not_classification_candidate=True)
        center_pin = writer.write('CENTER_'+str(rindex)+'.private.json', center_record)
        COUNTS['centers_saved'] += 1
        for arm in ARMS:
            row_bounds = []
            for j in range(40):
                i = 32+j
                checkpoint(ref['name']+' '+arm+' row '+str(i), protocol)
                ell, upper, upper_open = interval(arm, target[i], temperature, theta_low, theta_high)
                need(ell is None or upper is None or ell < upper, 'nonempty finite-sided outer interval')
                projected = gbar[j]
                if ell is not None and projected < ell:
                    projected = ell
                if upper is not None and projected > upper:
                    projected = upper
                distance = abs(projected-gbar[j])
                bound = C+distance*distance/(2*M[j][j])
                strict_at_bound = upper_open and projected == upper
                excluded_weak = bound > ref['radius2']
                excluded_strict_equal = bound == ref['radius2'] and strict_at_bound
                excluded = excluded_weak or excluded_strict_equal
                err = original_error(arm, observations[i])
                row = dict(schema=SCHEMA+'.row_bound', reference=ref['name'], center_file=center_pin,
                    task=arm, global_index=i, target=target[i], original_actual_target_error=err,
                    original_raw_action=observations[i]['raw_action'],
                    original_research_recommendation=observations[i]['recommendation'],
                    original_ideal_gap=old_gap[i], outer_closed_interval=dict(lower=ell, upper=upper),
                    original_requirement_implies_strict_outer_upper=upper_open,
                    projected_reference_gap=gbar[j], nearest_closed_gap=projected,
                    distance_to_closed_interval=distance, projected_row_norm_squared=M[j][j],
                    single_row_closed_minimum_squared=bound,
                    original_target_has_strict_inequality_at_this_bound=strict_at_bound,
                    necessary_relative_squared=bound/ref['N'],
                    necessary_relative_interval=sqrt_interval(bound/ref['N']),
                    old_radius_squared=ref['radius2'], excluded_by_closed_lower_bound=excluded_weak,
                    excluded_only_by_strict_equality=excluded_strict_equal,
                    excluded_from_old_ideal_budget=excluded,
                    classification='excluded_from_declared_ideal_budget' if excluded else 'not_excluded_by_this_necessary_bound',
                    no_machine_or_simultaneous_feasibility_conclusion=True)
                row_pin = writer.append('ROW_BOUNDS.private.jsonl', row)
                COUNTS['bound_rows_saved'] += 1
                row_bounds.append(dict(index=i, bound=bound, strict=strict_at_bound,
                    original_error=err, excluded=excluded, row_pin=row_pin))
            best = max([C]+[x['bound'] for x in row_bounds])
            witnesses = [x for x in row_bounds if x['bound'] == best]
            strict_best = any(x['strict'] for x in witnesses)
            summary = dict(reference=ref['name'], task=arm, PRICE_cost_C=C,
                task_necessary_squared_lower_bound=best,
                task_necessary_relative_squared=best/ref['N'],
                task_necessary_relative_interval=sqrt_interval(best/ref['N']),
                lower_bound_is_strict_for_original_target=strict_best,
                maximizing_row_indices=[x['index'] for x in witnesses],
                old_radius_squared=ref['radius2'],
                entire_target_excluded_from_old_ideal_budget=(best > ref['radius2'] or
                    (best == ref['radius2'] and strict_best)),
                original_error_indices=[x['index'] for x in row_bounds if x['original_error']],
                excluded_original_error_indices=[x['index'] for x in row_bounds if x['original_error'] and x['excluded']],
                original_error_rows_not_excluded_by_this_bound=[x['index'] for x in row_bounds if x['original_error'] and not x['excluded']],
                excluded_all_row_indices=[x['index'] for x in row_bounds if x['excluded']],
                single_row_bound_records=[dict(index=x['index'], **x['row_pin']) for x in row_bounds],
                maximum_of_single_row_minima_not_claimed_as_joint_minimum=True,
                no_feasible_classification_candidate_generated=True)
            writer.append('TASK_SUMMARIES.private.jsonl', summary)
            all_summaries.append(summary)
    need(COUNTS['PRICE_eliminations_started'] == COUNTS['PRICE_eliminations_completed'] == 1 and
         COUNTS['integer_backsub_RHS_completed'] == 42 and COUNTS['M_rows_saved'] == 40 and
         COUNTS['centers_saved'] == 2 and COUNTS['bound_rows_saved'] == 240, 'complete fixed work counts')
    result['task_summaries'] = all_summaries
    result['all_predeclared_algebra_completed'] = True


def main():
    global FINALIZING
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--input-dir', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--operation-key', required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if hasattr(sys, 'set_int_max_str_digits'):
        sys.set_int_max_str_digits(100000)
    protocol_path = Path(args.protocol)
    protocol_expected = dict(bytes=protocol_path.stat().st_size, sha256=args.protocol_sha256)
    protocol_raw, protocol_receipt = checked_read(protocol_path, protocol_expected, 128*2**10)
    protocol = json.loads(protocol_raw)
    need(protocol['schema'] == 'hepta-act-full256-price-lower-protocol-v1', 'fixed protocol schema')
    need(args.operation_key == protocol['operation_key'] and protocol['max_scientific_runs'] == 1,
         'one stable scientific operation key')
    need(set(protocol['inputs']) == {'phase_a_source', 'phase_a_protocol', 'phase_a_result',
         'structure', 'anchors', 'root_audit_source', 'root_audit_protocol',
         'root_audit_result', 'noop_result'}, 'exact nine original input files')
    input_dir = Path(args.input_dir)
    writer = Writer(args.output, protocol['resources'])
    controls = {
        'source': (Path(__file__), protocol['source_files']['SOURCE.py']),
        'proof': (Path(__file__).parent/'PROOF.zh.md', protocol['source_files']['PROOF.zh.md']),
        'protocol': (protocol_path, pin(protocol_raw))}
    result = dict(schema=SCHEMA+'.result', operation_key=args.operation_key,
        status='incomplete', completed=False, source=protocol['source_files']['SOURCE.py'],
        protocol=pin(protocol_raw), all_predeclared_algebra_completed=False,
        inputs_unchanged_verified=False, after_inputs_attempted=False,
        counts=COUNTS, scope=dict(exposed_ACT=40, PRICE_inputs=32, real_direction_dimension=256,
            no_new_holdout=True, parent_and_child_budget_centers_separate=True,
            no_real_model_quality_claim=True, no_actual_machine_norm_or_softmax_claim=True,
            no_joint_minimum_or_sufficient_budget_claim=True,
            original_design_and_phase_A_artifacts_unchanged=True))
    before_complete = False
    try:
        result['resource_configuration'] = configure(protocol)
        result['environment'] = dict(python=sys.version, executable=sys.executable,
            standard_library_only=True, new_packages=False, pid=os.getpid())
        for name, (path, expected) in controls.items():
            _, receipt = checked_read(path, expected, 128*2**10)
            writer.append('CONTROL_INPUTS_BEFORE.jsonl', dict(name=name, **receipt))
        doc, before = load_inputs(protocol, input_dir, writer)
        before_complete = True
        result['input_names_before_verified'] = list(before)
        evaluate(doc, protocol, writer, result)
    except BaseException as exc:
        result['failure'] = dict(type=type(exc).__name__, message=str(exc), phase=WORK.get('phase'))
        result['traceback'] = traceback.format_exc(limit=16)
        sys.stderr.write(result['traceback'])
    finally:
        FINALIZING = True
        result['phase_when_algebra_stopped'] = WORK.get('phase')
        WORK['phase'] = 'bounded finalization only; no scientific continuation'
        if 'price_augmented_matrix' in WORK:
            try:
                writer.write('ELIMINATION_PARTIAL.private.json', dict(
                    current_pivot=WORK.get('current_price_pivot'),
                    augmented_matrix=WORK['price_augmented_matrix'],
                    integer_RHS=WORK['price_integer_rhs'],
                    RHS_scales=[str(x) for x in WORK['price_rhs_scales']],
                    counts=COUNTS, not_an_additional_solve=True))
            except Exception as exc:
                result['partial_save_failure'] = dict(type=type(exc).__name__, message=str(exc))
        after = []
        result['after_inputs_attempted'] = True
        for name, entry in protocol['inputs'].items():
            try:
                _, receipt = checked_read(input_dir/entry['file'], entry['identity'])
                record = dict(name=name, verified=True, **receipt)
            except Exception as exc:
                record = dict(name=name, verified=False, failure_type=type(exc).__name__, message=str(exc))
            after.append(record)
            try:
                writer.append('INPUTS_AFTER.jsonl', record)
            except Exception as exc:
                result['after_receipt_write_failure'] = dict(type=type(exc).__name__, message=str(exc))
        for name, (path, expected) in controls.items():
            try:
                _, receipt = checked_read(path, expected, 128*2**10)
                record = dict(name=name, verified=True, **receipt)
            except Exception as exc:
                record = dict(name=name, verified=False, failure_type=type(exc).__name__, message=str(exc))
            after.append(record)
            try:
                writer.append('CONTROL_INPUTS_AFTER.jsonl', record)
            except Exception as exc:
                result['after_receipt_write_failure'] = dict(type=type(exc).__name__, message=str(exc))
        result['after_input_results'] = after
        result['inputs_unchanged_verified'] = before_complete and len(after) == 12 and all(x['verified'] for x in after)
        if not result['inputs_unchanged_verified'] and 'failure' not in result:
            result['failure'] = dict(type='InputIdentityFailure', message='before/after original inputs not all verified')
        if 'after_receipt_write_failure' in result and 'failure' not in result:
            result['failure'] = dict(type='ReceiptWriteFailure', message='after-input receipt could not be durably saved')
        result['resource_signals'] = SIGNALS
        result['phase_at_stop'] = WORK.get('phase')
        result['resource_observation'] = dict(CPU_seconds_before_result_write=time.process_time()-START_CPU,
            wall_seconds_before_result_write=time.monotonic()-START_WALL,
            max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            final_getrlimit_CPU=list(resource.getrlimit(resource.RLIMIT_CPU)),
            final_getrlimit_AS=list(resource.getrlimit(resource.RLIMIT_AS)))
        result['artifact_inventory_before_RESULT'] = writer.inventory()
        result['completed'] = (result['all_predeclared_algebra_completed'] and
            result['inputs_unchanged_verified'] and 'failure' not in result)
        result['status'] = 'completed_exact_necessary_bounds' if result['completed'] else 'failed_or_partial_preserved'
        result_pin = writer.write('RESULT.json', result)
        signal.alarm(0)
        print(json.dumps(dict(operation_key=args.operation_key, completed=result['completed'],
            RESULT=result_pin, counts=COUNTS, CPU_seconds_total=time.process_time()-START_CPU,
            wall_seconds_total=time.monotonic()-START_WALL), sort_keys=True), flush=True)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
