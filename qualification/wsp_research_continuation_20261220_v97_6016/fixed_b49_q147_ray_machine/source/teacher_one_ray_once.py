"""One retained ray candidate through the unchanged cached original head."""
import os
import resource
import signal
import sys
import time
CPU, WALL = time.process_time(), time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
resource.setrlimit(resource.RLIMIT_AS, (768*1024**2, 768*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS, 0) < 15:
    os.setpriority(os.PRIO_PROCESS, 0, 15)
os.umask(0o077)


def expired(*unused):
    raise TimeoutError('fixed original-head budget')


signal.signal(signal.SIGALRM, expired)
signal.signal(signal.SIGXCPU, expired)
signal.alarm(30)
import gzip
import hashlib
import json
from pathlib import Path
import stat
import struct
import traceback
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
OUT = None
READS, OUTPUTS = {}, {}
COUNTS = dict(cached_head_started=0, cached_head_completed=0, input_bytes_read=0,
              output_bytes=0, Actor_or_PMF_or_new_world_or_gradient_or_solver_or_native_calls=0,
              candidate_generation=0, production_parameter_transactions=0)


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def token(s):
    return tuple(getattr(s, k) for k in
                 ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink'))


def read(path, identity):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size == identity['bytes'] <= 4*1024**2, 'bounded regular input')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as f:
        need(token(os.fstat(f.fileno())) == token(before), 'opened input identity')
        raw = f.read(before.st_size+1)
        need(token(os.fstat(f.fileno())) == token(before), 'stable input descriptor')
    COUNTS['input_bytes_read'] += len(raw)
    need(COUNTS['input_bytes_read'] <= 4*1024**2, 'fixed non-runtime input byte cap')
    need(token(path.lstat()) == token(before) and pin(raw) == {k: identity[k] for k in ('bytes', 'sha256')},
         'complete input identity')
    record = dict(pin(raw), token=list(token(before)))
    need(str(path) not in READS or READS[str(path)] == record, 'same input between reads')
    READS[str(path)] = record
    return raw


def save(name, value):
    need(OUT is not None and Path(name).name == name, 'owned flat output')
    raw = value if isinstance(value, bytes) else encoded(value)
    need(len(raw) <= 4*1024**2 and COUNTS['output_bytes']+len(raw) <= 8*1024**2, 'bounded outputs')
    with (OUT/name).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need((OUT/name).read_bytes() == raw, 'local complete output readback')
    COUNTS['output_bytes'] += len(raw)
    OUTPUTS[name] = pin(raw)
    return dict(file=name, **OUTPUTS[name])


def budget():
    need(time.process_time() < 13 and time.monotonic()-WALL < 27, 'reserve finalization')
    need(COUNTS['cached_head_started'] <= 1236, 'single fixed head endpoint')


def head_bytes(model):
    w, b = model['network']['w2'], model['network']['b2']
    need(len(w) == 4 and all(len(row) == 48 for row in w) and len(b) == 4, 'full head layout')
    return b''.join(struct.pack('<d', x) for row in w for x in row)+b''.join(struct.pack('<d', x) for x in b)


def main():
    global OUT
    need(len(sys.argv) == 3 and Path(sys.argv[1]) == ROOT/'HEAD_PROTOCOL.json', 'fixed protocol arguments')
    protocol_raw = (ROOT/'HEAD_PROTOCOL.json').read_bytes()
    need(len(protocol_raw) < 128*1024 and hashlib.sha256(protocol_raw).hexdigest() == sys.argv[2],
         'external protocol identity')
    cfg = json.loads(protocol_raw)
    need(cfg['schema'] == 'fixed-ray-one-original-head-v97-v1' and cfg['source_root'] == str(ROOT),
         'isolated head namespace')
    sources = {name: read(ROOT/name, identity) for name, identity in cfg['sources'].items()}
    need(sources[Path(__file__).name] == Path(__file__).read_bytes(), 'actual frozen source')
    payload = {name: read(identity['path'], identity) for name, identity in cfg['inputs'].items()}
    out = ROOT/'actual_teacher_v1'
    out.mkdir(mode=0o700)
    OUT = out
    save('PROTOCOL.original.json', protocol_raw)
    proposal, terminal = json.loads(payload['proposal_result']), json.loads(payload['proposal_terminal'])
    need(proposal['analysis_complete'] and proposal['eligible_for_separately_reviewed_original_producer_check']
         and proposal['classification'] == 'ONE_F64_PROPOSAL_REQUIRES_ACTUAL_PRODUCER'
         and proposal['lambda_exact'] == cfg['lambda_exact'] and proposal['counts']['primary_candidates'] == 1,
         'one completed originally selected midpoint')
    need(terminal['completed'] and not terminal['science_after_result']
         and {k: terminal['result'][k] for k in ('bytes', 'sha256')} == pin(payload['proposal_result']),
         'completed exact-proposal receipt')
    body, parent, fixed_b = (payload[k] for k in ('candidate_body', 'parent_body', 'fixed_b_body'))
    need(len(body) == len(parent) == len(fixed_b) == 1568 and pin(body) == proposal['head_body'],
         'actual candidate and original center')
    need(all(body[8*i:8*i+8] == fixed_b[8*i:8*i+8] for i in (*range(144, 192), 195)), 'all49 fixed B words')
    q147 = b''.join(body[r*384:(r+1)*384]+body[(192+r)*8:(193+r)*8] for r in range(3))
    need(pin(q147) == proposal['q147'], 'scattered Q147 identity')
    current = [F(x[0]) for x in struct.iter_unpack('<d', body)]
    original = [F(x[0]) for x in struct.iter_unpack('<d', parent)]
    norm2 = sum(((x-y)**2 for x, y in zip(current, original)), F(0))
    need(str(norm2) == cfg['stored_norm2'] == proposal['stored_joint_norm2']
         and all(norm2 <= F(r) for r in cfg['original_squared_radii']), 'same original196 radius')
    candidate = json.loads(gzip.decompress(payload['candidate_model']))
    parent_model = json.loads(gzip.decompress(payload['parent_model']))
    need(head_bytes(candidate) == body and head_bytes(parent_model) == parent, 'complete checkpoint head bytes')
    need(pin(encoded(candidate)) == proposal['complete_model_canonical']
         and pin(encoded(parent_model)) == cfg['parent_canonical'], 'complete canonical identities')
    candidate['network']['w2'], candidate['network']['b2'] = parent_model['network']['w2'], parent_model['network']['b2']
    need(encoded(candidate) == encoded(parent_model), 'non-head fields exact parent')
    for key in cfg['thread_variables']:
        os.environ[key] = '1'
    sys.path.insert(0, str(ROOT))
    import numpy as np
    import numeric_profile as profile
    from cached_program import CachedProgram, first_legal
    for name in ('numeric_profile', 'cached_program', 'export_inputs'):
        need(Path(sys.modules[name].__file__).resolve() == ROOT/(name+'.py'), 'pinned original helper')
    before = profile.profile(np)
    save('NUMERIC_PROFILE_BEFORE.json', before)
    need(before == json.loads(payload['numeric_profile']), 'original head-only numerical producer')
    axes = json.loads(payload['teacher_axis'])
    need(len(axes) == 1236 and len(payload['teacher_hidden']) == 1236*48*8
         and len(payload['saved_B_scores']) == len(payload['saved_parent_scores']) == 1236*48,
         'whole original teacher support')
    hidden = np.frombuffer(payload['teacher_hidden'], dtype='<f8').reshape(1236, 48)
    need(np.isfinite(hidden).all(), 'finite original hidden48')
    program = CachedProgram(payload['producer_source'])
    need(program.identities == cfg['producer_identities'], 'unchanged out/p/return and sigmoid AST')
    network = program.network(body)
    save('INTENT.json', dict(protocol_sha256=sys.argv[2], candidate=pin(payload['candidate_model']),
                            head=pin(body), lambda_exact=cfg['lambda_exact'], calls=1236,
                            no_second_candidate=True, new_Actor_or_PMF_or_gradient_calls=0))
    parts, actions, wrong, region_wrong, b_word_failures = [], [], [], [], []
    for i, axis in enumerate(axes):
        budget()
        COUNTS['cached_head_started'] += 1
        values, out = program.call(network, hidden[i])
        COUNTS['cached_head_completed'] += 1
        need(np.isfinite(values).all() and np.isfinite(out).all() and values[0] == 0 and values[4] == -values[5],
             'finite original score-channel structure')
        raw = np.asarray(values, dtype='<f8').tobytes()
        need(len(raw) == 48, 'six actual returned F64 words')
        parts.append(raw)
        action = first_legal(values, axis['mask'])
        actions.append(action)
        if action != axis['teacher']:
            wrong.append(dict(support_row=i, teacher=axis['teacher'], actual=action))
        if raw[32:] != payload['saved_B_scores'][i*48+32:(i+1)*48]:
            b_word_failures.append(i)
        continuation = first_legal(values, axis['mask'][:4]+[False, False])
        threshold = values[continuation]
        reduced = 4 if values[4] > threshold else 5 if values[5] > threshold else continuation
        if reduced != action:
            region_wrong.append(i)
    need(COUNTS['cached_head_started'] == COUNTS['cached_head_completed'] == program.calls_completed == 1236,
         'fixed single1236 production extent')
    need(not region_wrong and not b_word_failures, 'unchanged original region and B returned bytes')
    refs = dict(scores=save('RAY_Q6.f64le', b''.join(parts)), actions=save('RAY_ACTIONS.u8', bytes(actions)),
                teacher_errors=save('TEACHER_ERROR_ROWS.json', wrong))
    after = profile.profile(np)
    save('NUMERIC_PROFILE_AFTER.json', after)
    need(after == before, 'original head-only numerical profile unchanged')
    for name, identity in cfg['inputs'].items():
        need(read(identity['path'], identity) == payload[name], 'all inputs unchanged')
    for name, identity in cfg['sources'].items():
        need(read(ROOT/name, identity) == sources[name], 'all source unchanged')
    budget()
    return dict(completed=True, teacher_pass=not wrong,
                classification='COMPLETE_ORIGINAL_TEACHER_PASS' if not wrong else 'COMPLETE_ORIGINAL_TEACHER_REJECT',
                teacher_errors=len(wrong), fixed_B_returned_words_all_equal=True,
                first_legal_region_identity_all=True, candidate=pin(payload['candidate_model']),
                head_body=pin(body), lambda_exact=cfg['lambda_exact'], exact_original_norm2=str(norm2),
                original_radius_pass=True, all_sources_inputs_rechecked=True,
                runtime_hash_bytes=profile.HASH_BYTES_COMPLETED,
                runtime_hash_precharged=profile.HASH_BYTES_CHARGED,
                actual_full_Actor_or_NDU_quality_verified=False, refs=refs)


result = dict(completed=False, teacher_pass=False, classification='UNRESOLVED')
try:
    result = main()
except BaseException as error:
    result.update(completed=False, teacher_pass=False, error_type=type(error).__name__,
                  error=str(error), traceback=traceback.format_exc())
result.update(schema='fixed-ray-original-teacher-result-v97-v1', protocol_sha256=sys.argv[-1],
              counts=dict(COUNTS), CPU_seconds=time.process_time()-CPU,
              whole_process_CPU_seconds=time.process_time(), wall_seconds=time.monotonic()-WALL,
              outputs=dict(OUTPUTS))
within = lambda: time.process_time() < 15 and time.monotonic()-WALL < 30
if not within():
    result.update(completed=False, teacher_pass=False, finalization_budget_exceeded=True)
if OUT is not None:
    save('INPUT_READS.json', READS)
    receipt = save('RESULT.json', result)
    terminal = dict(completed=bool(result['completed'] and within()), teacher_pass=bool(result['teacher_pass'] and within()),
                    result=receipt, science_after_result=False,
                    whole_process_CPU_seconds=time.process_time(), wall_seconds=time.monotonic()-WALL)
    save('TERMINAL.json', terminal)
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if not within():
        terminal.update(completed=False, teacher_pass=False)
        save('LATE_COMPLETION_FAILURE.json', dict(completed=False, reason='final receipt exceeded original budget'))
else:
    terminal = dict(completed=False, failure_before_owned_output=True, result=result)
signal.alarm(0)
print(json.dumps(terminal, sort_keys=True), flush=True)
raise SystemExit(0 if terminal['completed'] else 2)
