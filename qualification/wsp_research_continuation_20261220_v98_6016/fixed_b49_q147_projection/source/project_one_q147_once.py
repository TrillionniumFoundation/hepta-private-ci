"""One frozen Q147 numerical projection proposal and exact acceptance pass."""
import os
import resource
import signal
import sys
import time

CPU_START, WALL_START = time.process_time(), time.monotonic()
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU,(90,91))
resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS,0) < 15:
    os.setpriority(os.PRIO_PROCESS,0,15)
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
            'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key] = '1'


def expired(*_):
    raise TimeoutError('fixed projection process budget')


signal.signal(signal.SIGALRM,expired)
signal.signal(signal.SIGXCPU,expired)
signal.alarm(120)
import gzip
import hashlib
import io
import json
from pathlib import Path
import stat
import traceback
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'actual_projection_v1'
READS, OUTPUTS = {}, {}
OWN_OUTPUT = False
COUNTS = dict(input_bytes=0,output_bytes=0,exact_state_rows=0,exact_constraints=0,
              solver_calls=0,solver_returned=0,objective_dot_calls=0,
              constraint_matvec_calls=0,checkpoint_candidates=0,
              Actor_calls=0,cached_producer_calls=0,PMF_calls=0,
              model_gradient_steps=0,native_calls=0,new_worlds=0,production_writes=0)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def checkpoint(phase='exact'):
    cpu,wall = time.process_time(),time.monotonic()-WALL_START
    if phase == 'solver':
        need(cpu < 60 and wall < 85,'solver stop leaves original exact-check/finalization reserve')
    else:
        need(cpu < 82 and wall < 110,'exact science stops before original finalization reserve')


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def parse(raw):
    def reject(_):
        raise ValueError('nonfinite JSON refused')
    return json.loads(raw,parse_constant=reject)


def token(s):
    return tuple(getattr(s,key) for key in
                 ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink'))


def read_bound(path, identity):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         'absolute unique regular fixed object')
    need(before.st_size == identity['bytes'] <= 8*1024**2,'bounded fixed source/input')
    need(COUNTS['input_bytes']+before.st_size+1 <= 64*1024**2,'source/input total read bound')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(token(os.fstat(stream.fileno())) == token(before),'original opened object')
        raw = stream.read(before.st_size+1)
        COUNTS['input_bytes'] += len(raw)
        need(token(os.fstat(stream.fileno())) == token(before),'source/input stable while read')
    need(token(path.lstat()) == token(before)
         and pin(raw) == {k:identity[k] for k in ('bytes','sha256')},'complete original bytes')
    item = dict(pin(raw),token=list(token(before)))
    need(str(path) not in READS or READS[str(path)] == item,'same original on repeated read')
    READS[str(path)] = item
    return raw


def save(name, value):
    need(Path(name).name == name and len(OUTPUTS) < 40,'flat bounded output namespace')
    raw = value if type(value) is bytes else encoded(value)
    need(len(raw) <= 8*1024**2 and COUNTS['output_bytes']+len(raw) <= 32*1024**2,
         'fixed total and per-artifact output bound')
    with os.fdopen(os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need((OUT/name).read_bytes() == raw,'full stored artifact readback')
    COUNTS['output_bytes'] += len(raw)
    record = dict(file=name,**pin(raw))
    OUTPUTS[name] = record
    return record


def save_gzip(name, value, logical_cap=32*1024**2):
    raw = value if type(value) is bytes else encoded(value)
    need(len(raw) <= logical_cap,'bounded logical evidence before compression')
    stored = gzip.compress(raw,mtime=0)
    receipt = save(name,stored)
    return dict(stored=receipt,logical=pin(raw))


def decode_gzip(raw, cap):
    with gzip.GzipFile(fileobj=io.BytesIO(raw),mode='rb') as stream:
        value = stream.read(cap+1)
        need(len(value) <= cap and not stream.read(1),'bounded complete retained gzip')
    return value


def main():
    global OWN_OUTPUT
    need(len(sys.argv) == 3,'fixed protocol path and external SHA')
    path = Path(sys.argv[1])
    need(path == ROOT/'PROTOCOL.json','fixed new protocol path')
    raw = path.read_bytes()
    need(len(raw) <= 128*1024 and hashlib.sha256(raw).hexdigest() == sys.argv[2],
         'external original protocol identity')
    cfg = parse(raw)
    need(cfg['schema'] == 'fixed-B49-Q147-half-margin-projection-v98-v1'
         and cfg['source_root'] == str(ROOT),'new source-only-approved namespace')
    need(sys.dont_write_bytecode and sys.pycache_prefix == str(ROOT/'UNUSED_PYCACHE')
         and not (ROOT/'UNUSED_PYCACHE').exists(),'fresh absent cache prefix; no pycache read/write')
    sources = {name:read_bound(ROOT/name,identity) for name,identity in cfg['sources'].items()}
    need(sources[Path(__file__).name] == Path(__file__).read_bytes(),'executed frozen entry')
    read_bound(Path(sys.executable).resolve(),cfg['python'])
    OUT.mkdir(mode=0o700)
    OWN_OUTPUT = True
    save('PROTOCOL.original.json',raw)
    sys.path.insert(0,str(ROOT))
    import ray_exact
    import projection_exact as exact
    import projection_inputs as binder
    import projection_solver as oracle
    import projection_runtime as runtime
    for module in (ray_exact,exact,binder,oracle,runtime):
        need(Path(module.__file__).resolve() == ROOT/(module.__name__+'.py'),
             'only fixed task arithmetic and input modules')
    payload = {name:read_bound(identity['path'],identity) for name,identity in cfg['inputs'].items()}
    original_cfg = parse(payload['ray_protocol'])
    original_keys = set(original_cfg['inputs'])
    need(original_keys <= set(cfg['inputs'])
         and all(cfg['inputs'][name] == original_cfg['inputs'][name] for name in original_keys),
         'every original ray input binding unchanged')
    for key in ('first_divergence_points','original_squared_radii','parent_q147','parent_canonical'):
        need(cfg[key] == original_cfg[key],'same original mathematical and parent scope: '+key)
    problem = binder.load_original_problem(cfg,payload,checkpoint)
    rows = exact.compile_rows(problem['records'],problem['parent_q'],problem['target_q'],checkpoint)
    COUNTS['exact_state_rows'] = len(problem['records'])
    COUNTS['exact_constraints'] = len(rows)
    need(len(rows) == 4133 and sum(row['strict'] for row in rows) == 2000,
         'same 4,133 comparisons and 2,000 original strict rows')
    old_rows = decode_gzip(payload['ray_constraints'],16*1024**2)
    reconstructed_ray = encoded([exact.original_ray_record(row) for row in rows])
    need(old_rows == reconstructed_ray,'every exact parent gap/direction/witness matches retained ray')
    original_result = parse(payload['ray_result'])
    need(original_result['analysis_complete'] is True
         and original_result['certificate_logical'] == pin(reconstructed_ray)
         and original_result['q147'] == pin(payload['retained_ray_q147']),
         'retained exact proposal evidence, never reused as new machine quality')
    need(parse(payload['ray_terminal'])['completed'] is True,'retained proposal technical completion')
    constraint_receipt = save_gzip('EXACT_HALF_MARGIN_CONSTRAINTS.private.json.gz',
                                   [exact.row_record(row) for row in rows])
    numerical = exact.numerical_problem_words(rows,problem['parent_q'],problem['target_q'],checkpoint)
    numeric_receipts = {name:save_gzip('NUMERIC_'+name.upper()+'.f64le.gz',numerical[name])
                        for name in ('matrix','rhs','displacement')}
    numeric_metadata = {key:value for key,value in numerical.items() if key not in numeric_receipts}
    save('NUMERICAL_ENCODING.json',numeric_metadata)
    admission = parse(sources['NUMERICAL_RUNTIME_ADMISSION.json'])
    # Direct oracle implementation bytes are checked before numerical import.
    runtime_table = {item['path']:item for item in admission['runtime_files']}
    for fixed_path in cfg['preimport_solver_paths']:
        runtime.hash_file(fixed_path,runtime_table[fixed_path])
    checkpoint()
    import numpy as np
    import scipy
    from scipy.optimize import minimize
    before = runtime.observe(np,scipy,admission,ROOT,cfg['sources'],checkpoint)
    save('RUNTIME_BEFORE.json',before)
    displacement,multipliers,solver_report = oracle.solve_once(np,minimize,numerical,
        cfg['solver'],COUNTS,checkpoint,save)
    stored_q,storage = exact.one_stored_candidate(problem['parent_q'],displacement)
    COUNTS['checkpoint_candidates'] += 1
    need(COUNTS['checkpoint_candidates'] == 1,'single final checkpoint candidate')
    dual,dual_mapping = exact.expand_nonnegative_dual(multipliers,
                             numerical['numerical_row_ordinals'],len(rows))
    save('NONNEGATIVE_DUAL.f64le',dual)
    save('STORAGE_AND_DUAL_MAPPING.json',dict(storage=storage,dual_mapping=dual_mapping))
    certificate = exact.primal_dual_certificate(rows,stored_q,problem['parent_q'],
                      problem['target_q'],dual,checkpoint)
    certificate_receipt = save_gzip('EXACT_PRIMAL_DUAL_CERTIFICATE.private.json.gz',certificate)
    body,gates = exact.acceptance(certificate,problem['parent_q'],problem['target_q'],
        stored_q,problem['parent_body'],problem['fixed_b'],payload['retained_ray_q147'],
        problem['squared_radii'],F(cfg['acceptance']['gap_abs']),F(cfg['acceptance']['gap_rel']))
    model = binder.attach_body(problem['parent_model'],body)
    canonical = binder.encoded(model)
    candidate = gzip.compress(canonical,mtime=0)
    need(binder.head_bytes(parse(decode_gzip(candidate,1024**2))) == body,
         'one full checkpoint serialization has the exact candidate words')
    save('CANDIDATE_Q147.f64le',stored_q)
    save('CANDIDATE_BODY196.f64le',body)
    save('CANDIDATE.private.json.gz',candidate)
    after = runtime.observe(np,scipy,admission,ROOT,cfg['sources'],checkpoint)
    save('RUNTIME_AFTER.json',after)
    need(before['numeric_profile'] == after['numeric_profile'], 'original producer numeric environment unchanged')
    for name,identity in cfg['inputs'].items():
        need(read_bound(identity['path'],identity) == payload[name],'complete input unchanged')
    for name,identity in cfg['sources'].items():
        need(read_bound(ROOT/name,identity) == sources[name],'complete source unchanged')
    for name,identity in READS.items():
        need(list(token(Path(name).lstat())) == identity['token'],'source/input endpoint token unchanged')
    checkpoint()
    ok = gates['eligible_for_separate_machine_review']
    return dict(analysis_complete=True,classification='ONE_FEASIBLE_CERTIFIED_PROJECTION_PROPOSAL' if ok
        else 'ONE_NUMERICAL_PROJECTION_REJECTED_BY_EXACT_GATES',
        eligible_for_separately_reviewed_original_producer_check=ok,
        exact_gates=gates,solver=solver_report,certificate=certificate_receipt,
        exact_constraint_artifact=constraint_receipt,numerical_artifacts=numeric_receipts,
        source_input_rechecks_complete=True,complete_model=pin(candidate),
        complete_model_canonical=pin(canonical),head_body=pin(body),q147=pin(stored_q),
        all_B49_words_exact=True,all_non_head_fields_exact_parent=True,
        numerical_success_is_not_exact_optimality=True,
        no_second_candidate_or_solver_on_failure=True,
        native_calls_scope='HIA tool calls; linked SLSQP and BLAS CPU instructions are not excluded',
        distance_to_original_Q_is_not_behavior_or_NDU_improvement=True,
        actual_Actor_quality_verified=False,full_177_PMF_quality_verified=False,
        future_machine_comparators=['parent','q','b','qb','adam','retained_ray'],
        future_quality_must_test_increment_beyond_B_not_only_teacher_accuracy=True,
        fresh64_or_other_confirmation_data_read=False)


result = dict(analysis_complete=False,classification='UNRESOLVED',
              eligible_for_separately_reviewed_original_producer_check=False)
try:
    result = main()
except BaseException as exc:
    result.update(analysis_complete=False,eligible_for_separately_reviewed_original_producer_check=False,
                  error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
result.update(schema='fixed-B49-Q147-projection-result-v98-v1',counts=dict(COUNTS),
    counts_scope='before final INPUT_READS/RESULT/TERMINAL writes; terminal has final resources',
    CPU_seconds=time.process_time()-CPU_START,whole_process_CPU_seconds=time.process_time(),
    wall_seconds=time.monotonic()-WALL_START,outputs=dict(OUTPUTS))
within = lambda: time.process_time() < 90 and time.monotonic()-WALL_START < 120
if not within():
    result.update(analysis_complete=False,eligible_for_separately_reviewed_original_producer_check=False,
                  finalization_budget_failure=True)
if OWN_OUTPUT:
    save('INPUT_READS.json',READS)
    receipt = save('RESULT.json',result)
    terminal = dict(result=receipt,completed=bool(result['analysis_complete'] and within()),
                    whole_process_CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-WALL_START,
                    science_after_result=False)
    save('TERMINAL.json',terminal)
    fd = os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    if not within():
        terminal['completed'] = False
        save('LATE_COMPLETION_FAILURE.json',dict(completed=False,reason='durability exceeded original budget'))
else:
    terminal = dict(completed=False,reason='failure before ownership of new output directory',result=result)
signal.alarm(0)
print(json.dumps(terminal,sort_keys=True,allow_nan=False),flush=True)
raise SystemExit(0 if terminal['completed'] else 2)
