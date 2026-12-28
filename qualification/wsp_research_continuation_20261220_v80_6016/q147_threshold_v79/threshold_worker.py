"""One saved-scalar threshold diagnostic; no feature/model/solver invocation.
H=I names the ten raw tap coefficients, not existing checkpoint weight slots.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
from fractions import Fraction

ROOT = Path('/workspace/scratch/601614ff46a5/neuron_semantic_threshold_proposal_v79')
KEY = 'wsp601614-q147-saved-semantic-thresholds-workspace-20261220-v79'
FEATURES = ('remaining_ticks', 'information_age', 'completion_next_boundary',
            'broken_remaining_ticks', 'remaining_latency_charge')
GEOMETRY = 'identity on the ten original raw tap coefficient coordinates'
START_CPU, START_WALL = time.process_time(), time.monotonic()
COUNT = {'saved_scalar_decodes': 0, 'exact_products': 0, 'exact_additions': 0,
         'exact_divisions': 0, 'operations_started': 0, 'operations_returned': 0,
         'absolute_value_constructions': 0, 'zero_initializers': 0,
         'max_normalized_bits': 0}
OWNED, EVENT_FD, LAST_PHASE = False, None, 'not_started'
EVENT_COUNT = 0


def need(value, why):
    if not value:
        raise ValueError(why)


def checkpoint():
    need(time.process_time() - START_CPU <= 1, 'one second cooperative CPU')
    need(time.monotonic() - START_WALL <= 4, 'four seconds cooperative wall')
    need(COUNT['operations_started'] <= 64, 'closed scalar operation count')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, expected, cap=2 << 20):
    checkpoint()
    need(type(path) is str and os.path.isabs(path), 'fixed absolute input')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= cap
             and (expected is None or before.st_size == expected['bytes']),
             'bounded declared ordinary input')
        chunks, left = [], before.st_size
        while left:
            block = os.read(fd, min(65536, left))
            need(bool(block), 'complete original read')
            chunks.append(block)
            left -= len(block)
        need(not os.read(fd, 1), 'unchanged declared input extent')
        after = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(fields(before) == fields(after), 'stable original input descriptor')
        raw = b''.join(chunks)
    finally:
        os.close(fd)
    if expected is not None:
        need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'whole original SHA')
    return raw


def metadata(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'unique metadata keys')
            out[key] = value
        return out
    def bad(_):
        raise ValueError('nonfinite metadata token')
    return json.loads(raw, object_pairs_hook=pairs, parse_float=str, parse_constant=bad)


def emit_bytes(fd, raw):
    at = 0
    while at < len(raw):
        n = os.write(fd, raw[at:])
        need(n > 0, 'complete output write')
        at += n
    os.fsync(fd)


def event(phase, item=None):
    global LAST_PHASE, EVENT_COUNT
    LAST_PHASE = phase
    if EVENT_FD is not None:
        EVENT_COUNT += 1
        need(EVENT_COUNT <= 32, 'finite event count')
        row = {'phase': phase, 'item': item, 'counts': dict(COUNT),
               'CPU_seconds': time.process_time() - START_CPU,
               'wall_seconds': time.monotonic() - START_WALL}
        raw = (json.dumps(row, sort_keys=True) + '\n').encode()
        need(len(raw) <= 4096, 'bounded finite prefix event')
        emit_bytes(EVENT_FD, raw)


def observed(q):
    bits = max(abs(q.numerator).bit_length(), q.denominator.bit_length())
    COUNT['max_normalized_bits'] = max(COUNT['max_normalized_bits'], bits)
    need(bits <= 65536, 'fixed normalized rational bit cap')
    return q


def scalar(value):
    checkpoint()
    need(type(value) is dict and set(value) == {'numerator_hex', 'denominator_hex'},
         'saved rational object')
    tokens = [value['numerator_hex'], value['denominator_hex']]
    need(all(type(t) is str and 2 < len(t) <= 2051 for t in tokens), 'bounded saved tokens')
    n, d = (int(t, 16) for t in tokens)
    need(d > 0 and abs(n).bit_length() <= 8192 and d.bit_length() <= 8192,
         'saved scalar bounds')
    q = Fraction(n, d)
    need(q.numerator == n and q.denominator == d, 'unchanged normalized saved scalar')
    COUNT['saved_scalar_decodes'] += 1
    return observed(q)


def operation(kind, a, b):
    checkpoint()
    need(max(abs(a.numerator).bit_length(), a.denominator.bit_length())
         + max(abs(b.numerator).bit_length(), b.denominator.bit_length()) <= 131072,
         'fixed preoperation bit cap')
    COUNT['operations_started'] += 1
    if kind == 'exact_products':
        value = observed(a * b)
    elif kind == 'exact_additions':
        value = observed(a + b)
    else:
        need(kind == 'exact_divisions' and b != 0, 'nonzero fixed division')
        value = observed(a / b)
    COUNT[kind] += 1
    COUNT['operations_returned'] += 1
    return value


def wire(q):
    return {'numerator_hex': hex(q.numerator), 'denominator_hex': hex(q.denominator)}


def create(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    need(len(raw) <= 1 << 20, 'fixed control output cap')
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        emit_bytes(fd, raw)
    finally:
        os.close(fd)
    return pin(raw)


def timed_out(signum, _frame):
    raise TimeoutError('fixed signal limit %d' % signum)


def run(expected_spec_sha):
    global OWNED, EVENT_FD
    resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, timed_out)
    signal.signal(signal.SIGXCPU, timed_out)
    signal.alarm(5)
    spec_path = ROOT / 'INPUTS_AND_SOURCE_FROZEN.json'
    raw = read(str(spec_path), None, 32768)
    need(pin(raw)['sha256'] == expected_spec_sha and len(raw) <= 32768, 'fixed request spec identity')
    spec = metadata(raw)
    need(spec['key'] == KEY and spec['H'] == GEOMETRY, 'one key and declared coordinate geometry')
    read(str(ROOT / 'threshold_worker.py'), spec['worker'])
    output = ROOT / 'actual'
    os.mkdir(output, mode=0o700)
    OWNED = True
    intent = create(output / 'INTENT.json', {'key': KEY, 'spec': pin(raw), 'worker': spec['worker'],
        'PID': os.getpid(), 'PPID': os.getppid(), 'no_prior_attempt_reused': True,
        'scientific_scope': 'eleven saved scalar decodes; no feature or model execution'})
    EVENT_FD = os.open(str(output / 'EVENTS.jsonl'), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    event('inputs_reading')
    data = {name: metadata(read(p['path'], p)) for name, p in spec['inputs'].items()}
    result, index, bound, manifest, proof, summary = [data[k] for k in
        ('v78_result', 'v78_index', 'v78_bound_identities', 'v78_manifest', 'original_independent_proof', 'v78_summary')]
    need(result['key'] == 'wsp601614-q147-semantic-support-taps-workspace-20261220-v78'
         and result['scientific_completed'] and result['runtime_qualified']
         and not result['errors'] and not result['runtime_denials'] and not result['output_poisoned'],
         'complete actual V78 science')
    need(result['output_index'] == {'name': 'EVIDENCE_INDEX.json',
         **{k: spec['inputs']['v78_index'][k] for k in ('bytes', 'sha256')}}, 'actual output index pin')
    records = {r['name']: r for r in index['records']}
    need(len(records) == len(index['records']) == 305 and not index['poisoned'], 'closed V78 index')
    for role, name in (('v78_summary', 'FEATURE_RESPONSE_SUMMARY.json'),
                       ('v78_bound_identities', 'BOUND_INPUT_IDENTITIES.json')):
        need(records[name]['completed'] and all(records[name][k] == spec['inputs'][role][k]
             for k in ('bytes', 'sha256')), 'complete indexed original object')
    need(all(bound['manifest'][k] == spec['inputs']['v78_manifest'][k] for k in ('bytes', 'sha256')),
         'original manifest was bound by completed V78')
    need(all(manifest['inputs']['proof/INDEPENDENT_FARKAS_RESULT.json'][k]
             == spec['inputs']['original_independent_proof'][k] for k in ('bytes', 'sha256')),
         'same independently saved original gap source')
    need(proof['status'] == 'INDEPENDENT_ORIGINAL_BYTE_FARKAS_CHECK_COMPLETE'
         and proof['normalization_exact'] == '1' and proof['independent_all147_adjoints_zero']
         and proof['layers']['O']['g_sign'] == 1, 'saved normalized positive O gap context')
    need(summary['features'] == list(FEATURES) and summary['heads'] == [1, 2]
         and summary['support_rows'] == 99 and summary['expanded_member_comparisons'] == 129
         and all(summary['within_group_constant'].values()), 'fixed completed feature scope')
    rows = summary['responses']
    need([(x['feature'], x['head']) for x in rows] == [(f, h) for f in FEATURES for h in (1, 2)],
         'all ten unchanged columns in original order')
    event('inputs_bound')
    g = scalar(proof['layers']['O']['g'])
    need(g > 0, 'exact positive saved gap')
    values, thresholds, squared_sum = [], [], Fraction(0)
    COUNT['zero_initializers'] += 1
    for position, row in enumerate(rows):
        event('saved_column_started', position)
        need(row['exact_Ct_lambda'] == row['exact_L'] == row['exact_U'], 'actual constant alias columns')
        mu = scalar(row['exact_Ct_lambda'])
        need((mu > 0) - (mu < 0) == row['sign'], 'saved exact mean sign')
        values.append(mu)
        squared_sum = operation('exact_additions', squared_sum,
                                operation('exact_products', mu, mu))
        if mu:
            absolute = observed(abs(mu))
            COUNT['absolute_value_constructions'] += 1
            thresholds.append({'feature': row['feature'], 'head': row['head'],
                'required_sign': row['sign'], 'strict_abs_coefficient_infimum':
                    wire(operation('exact_divisions', g, absolute)), 'infimum_attained': False})
        event('saved_column_returned', position)
    need(len(thresholds) == 8 and len(values) == 10 and COUNT['saved_scalar_decodes'] == 11,
         'all fixed saved columns accounted for')
    event('joint_necessary_norm_bound_started')
    lower_squared = operation('exact_divisions', operation('exact_products', g, g), squared_sum)
    need(COUNT['exact_products'] == 11 and COUNT['exact_additions'] == 10
         and COUNT['exact_divisions'] == 9 and COUNT['operations_returned'] == 30
         and COUNT['absolute_value_constructions'] == 8 and COUNT['zero_initializers'] == 1,
         'closed thirty binary scalar operations plus listed constructions')
    event('joint_necessary_norm_bound_returned')
    report = {'schema': 'Q147-saved-semantic-strict-coefficient-thresholds-v79', 'key': KEY,
        'status': 'SAVED_SCALAR_THRESHOLDS_COMPLETE', 'intent': intent,
        'original_O_gap': wire(g), 'ten_response_norm_squared': wire(squared_sum),
        'scalar_thresholds': thresholds, 'joint_strict_L2_infimum_squared': wire(lower_squared),
        'joint_bound_tightness_is_conditional_not_new_rank_verification': True,
        'inequality': '||z||_2^2 > g_O^2 / sum(mu_j^2)', 'H': spec['H'],
        'necessary_for_any_feasible_q_even_if_q_is_bounded': True,
        'tight_infimum_requires_inherited_rank98_and_unbounded_q': True,
        'actual_IPM_rank_source_chain_not_newly_reestablished': True,
        'new_rank_or_LU': 0, 'new_features_or_means': 0, 'new_model_or_solver_calls': 0,
        'new_parameter_or_checkpoint_proposal': False, 'actual_checkpoint_norm_budget_tested': False,
        'physical_parameter_slot_mapping_verified': False, 'task_quality_or_NDU_claim': False,
        'actual_limits': {'CPU': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'AS': list(resource.getrlimit(resource.RLIMIT_AS)),
            'FSIZE': list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            'NOFILE': list(resource.getrlimit(resource.RLIMIT_NOFILE)),
            'CORE': list(resource.getrlimit(resource.RLIMIT_CORE)),
            'nice': os.getpriority(os.PRIO_PROCESS, 0), 'affinity': sorted(os.sched_getaffinity(0)),
            'alarm_seconds': 5, 'cooperative_CPU_seconds': 1, 'cooperative_wall_seconds': 4},
        'counts': dict(COUNT), 'self_CPU_seconds': time.process_time() - START_CPU,
        'self_wall_seconds': time.monotonic() - START_WALL}
    checkpoint()
    output_pin = create(output / 'THRESHOLD_RESULT.json', report)
    event('result_written')
    create(output / 'TERMINAL.json', {'key': KEY, 'completed': True, 'result': output_pin,
        'counts': dict(COUNT), 'self_CPU_seconds': time.process_time() - START_CPU,
        'self_wall_seconds': time.monotonic() - START_WALL})
    signal.alarm(0)
    print(json.dumps({'key': KEY, 'completed': True, 'result': output_pin}, sort_keys=True))


if __name__ == '__main__':
    try:
        need(len(sys.argv) == 2, 'one frozen request spec SHA')
        run(sys.argv[1])
    except BaseException as exc:
        if OWNED:
            failure = {'key': KEY, 'completed': False, 'last_phase': LAST_PHASE,
                       'error_type': type(exc).__name__, 'error': str(exc)[:512], 'counts': dict(COUNT),
                       'self_CPU_seconds': time.process_time() - START_CPU,
                       'self_wall_seconds': time.monotonic() - START_WALL,
                       'hard_termination_may_leave_only_last_durable_event': True}
            try:
                create(ROOT / 'actual' / 'FAILURE_PREFIX.json', failure)
            except BaseException:
                pass
        raise
    finally:
        if EVENT_FD is not None:
            os.close(EVENT_FD)
