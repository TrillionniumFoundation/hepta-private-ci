"""Fixed 64-step rational feasible-prefix repair of frozen Phase II endpoints.

No new optimizer, model, sampling, or floating-point candidate search runs.
The frozen Phase II admission and exact recursive evaluator are reused intact.
"""
import hashlib, importlib.util, json, os, resource, signal, stat, sys, time
from pathlib import Path
from fractions import Fraction as F

START = time.monotonic()
SCHEMA = 'hepta.two-stage-exact-feasible-prefix.v3'
FILES, READS, TRACE = [], {}, []
COUNTS = {'checks': 0, 'prefix_tests': 0, 'quadratic_rows': 0, 'bisection_steps': 0}
NAMES = {'ADMISSION.json', 'BOUNDARIES.json', 'EXACT_COMPARISONS.json',
         'COMPARISONS.json', 'RESULT.json', 'RECEIPT.json', 'MANIFEST.json'}

def check(ok, why):
    COUNTS['checks'] += 1
    if not ok:
        raise ValueError(why)

def clock(seal=False):
    check(time.process_time() < (28 if seal else 25), 'CPU_budget')
    check(time.monotonic() - START < (43 if seal else 40), 'wall_budget')
    check(COUNTS['bisection_steps'] <= 128 and COUNTS['prefix_tests'] <= 136
          and COUNTS['quadratic_rows'] <= 7616, 'fixed_work_menu')

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def read(role, pin):
    clock(); p = Path(pin['path'])
    check(p.is_absolute() and '..' not in p.parts and not any(q.is_symlink() for q in (p, *p.parents)), 'input_path')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        a = os.fstat(f.fileno())
        check(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 < a.st_size == pin['bytes'] <= 2 << 20, 'bounded_input')
        raw = f.read(pin['bytes'] + 1); b = os.fstat(f.fileno())
    c = p.lstat()
    check(all(getattr(a, k) == getattr(b, k) == getattr(c, k) for k in
              ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')), 'stable_input')
    check(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'], 'input_identity')
    READS[role] = (pin, raw)
    return raw

def publish(out, name, value):
    clock(True); raw = encoded(value)
    check(name in NAMES and name not in {x['name'] for x in FILES}, 'fresh_output_name')
    check(len(raw) <= 1 << 20 and sum(x['bytes'] for x in FILES) + len(raw) <= 4 << 20, 'output_cap')
    with (out / name).open('xb') as f:
        check(f.write(raw) == len(raw), 'complete_output'); f.flush(); os.fsync(f.fileno())
    check((out / name).read_bytes() == raw, 'full_output_readback')
    FILES.append({'name': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                  'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()})

def limits():
    check(sys.platform == 'linux' and sys.version_info[:3] == (3, 12, 16)
          and sys.flags.isolated and sys.dont_write_bytecode, 'fixed_runtime')
    answer = {}
    for name, soft, hard in [('CPU', 30, 31), ('AS', 536870912, 536870912),
                             ('FSIZE', 1048576, 1048576), ('NOFILE', 64, 64), ('CORE', 0, 0)]:
        kind = getattr(resource, 'RLIMIT_' + name); a, b = resource.getrlimit(kind)
        hard = hard if b == resource.RLIM_INFINITY else min(hard, b)
        soft = min(soft, hard) if a == resource.RLIM_INFINITY else min(soft, hard, a)
        resource.setrlimit(kind, (soft, hard)); answer[name] = list(resource.getrlimit(kind))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < 15: os.nice(15 - nice)
    signal.signal(signal.SIGALRM, signal.SIG_DFL); signal.alarm(45)
    return {'limits': answer, 'affinity': sorted(os.sched_getaffinity(0)),
            'nice': os.getpriority(os.PRIO_PROCESS, 0), 'alarm_seconds': 45,
            'cgroup': False, 'external_watchdog': False,
            'work_CPU_seconds': 25, 'work_wall_seconds': 40,
            'wall_START_after_stdlib_imports': True}

def repair_endpoint(M, record, problem):
    raw = [[M.frac(x) for x in row] for row in record['raw_endpoint_q']]
    check(len(raw) == 2 and all(len(x) == 5 for x in raw), 'endpoint_shape')
    fixed, factors = zip(*(M.repair(q) for q in raw))
    check([M.pair(x) for x in factors] == record['P15_repair_factors'], 'same_P15_repair')
    dx = [b - a for a, b in zip(problem['x0'], list(fixed[0][:4]) + list(fixed[1][:4]))]
    original = [M.ray_coefficients(r, problem['x0'], dx) for r in problem['original_poly']]
    guarded = [M.ray_coefficients(r, problem['x0'], dx) for r in problem['guarded_poly']]
    for abc, saved in [(original, 'original_path_polynomials_ABC'), (guarded, 'guarded_path_polynomials_ABC')]:
        check([[M.pair(x) for x in row] for row in abc] == record[saved], 'original_exact_polynomials')
    coefficients = original + guarded
    def predicate(lam):
        clock(); COUNTS['prefix_tests'] += 1; COUNTS['quadratic_rows'] += len(coefficients)
        rows = [M.ray_minimum(abc, lam) for abc in coefficients]
        return all(x[0] >= 0 for x in rows), rows
    check(predicate(F(0))[0], 'feasible_zero_prefix')
    full, full_rows = predicate(F(1)); lo, hi = F(1), F(1); trace = []
    if not full:
        lo, hi = F(0), F(1)
        for k in range(64):
            mid = (lo + hi) / 2; ok, rows = predicate(mid)
            COUNTS['bisection_steps'] += 1
            trace.append({'step': k, 'lambda': M.pair(mid), 'feasible_prefix': ok,
                          'negative_rows': [i for i, x in enumerate(rows) if x[0] < 0]})
            if ok: lo = mid
            else: hi = mid
        check(hi - lo == F(1, 1 << 64), 'exact_parameter_bracket_width')
    feasible, mins = predicate(lo); check(feasible, 'final_whole_prefix_feasible')
    if not full: check(not predicate(hi)[0], 'retained_infeasible_upper')
    q = [[M.bounded(a + lo * (b - a)) for a, b in zip(x, y)] for x, y in zip(problem['q0'], fixed)]
    for stage in q: M.stage(stage)
    summary = {'profile': record['profile'], 'full_endpoint_feasible': full,
               'lambda_feasible_lower': M.pair(lo), 'lambda_upper': M.pair(hi),
               'lambda_bracket_width': M.pair(hi - lo), 'iterations': trace,
               'final_original_32_minima': [M.pair(x[0]) for x in mins[:32]],
               'final_guarded_24_minima': [M.pair(x[0]) for x in mins[32:]],
               'root_q': [M.pair(x) for x in q[0]], 'child_q': [M.pair(x) for x in q[1]],
               'maximal_feasible_prefix_is_not_ray_NDU_optimality': True}
    TRACE.append(summary)
    return {'label': record['profile'] + ':exact_prefix_boundary', 'q': q}

def main():
    out = None; owned = False; runtime = None; M = None; assessments = None; differences = None
    status, reason, code = 'UNKNOWN_PREFIX', None, 1
    try:
        runtime = limits(); raw = sys.stdin.buffer.read(32769); check(len(raw) <= 32768, 'request_cap')
        spec = json.loads(raw); check(spec['schema'] == SCHEMA + '.input', 'schema')
        check(spec['source']['path'] == str(Path(__file__).resolve()), 'source_path'); read('source', spec['source'])
        out = Path(spec['output']); check(out.is_absolute() and not out.exists() and not out.is_symlink(), 'new_output')
        out.mkdir(mode=0o700); owned = True
        check(set(spec['files']) == {'phase2_source', 'phase2_input', 'phase2_candidates', 'phase2_exact', 'phase2_normal'}, 'input_roles')
        saved = {k: read(k, v) for k, v in spec['files'].items()}
        check(hashlib.sha256(saved['phase2_source']).hexdigest() == 'e18a59e375bac7a386f5ea7351b0f321ccb157599fbe9789d5e602f678ac717a', 'fixed_frozen_phase2')
        normal = json.loads(saved['phase2_normal']); check(normal['state'] == 'NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED'
            and normal['terminal']['exit_code'] == 0, 'actual_v2_completed')
        name = 'hepta_frozen_phase2_exact_prefix_helpers'; check(name not in sys.modules, 'fresh_module')
        loader = importlib.util.spec_from_file_location(name, spec['files']['phase2_source']['path'])
        check(loader is not None and loader.loader is not None, 'loader')
        M = importlib.util.module_from_spec(loader); sys.modules[name] = M; loader.loader.exec_module(M)
        # Original clocks and counters are never replaced or reset. Owner clock starts earlier.
        check(M.START >= START, 'earlier_owner_clock')
        original_spec = json.loads(saved['phase2_input']); problem = M.admit(original_spec)
        records = json.loads(saved['phase2_candidates'])['records']
        check([r['profile'] for r in records] == list(M.TRAIN), 'original_two_endpoints')
        publish(out, 'ADMISSION.json', {'schema': SCHEMA + '.admission', 'input_pins': spec,
            'original_phase2_normal_terminal': normal['terminal'], 'kappa_delta_gamma_unchanged': True,
            'gamma': M.pair(problem['gamma']), 'runtime': runtime, 'optimizer_calls': 0,
            'original_v2_clocks_counters_and_R_guards_not_changed': True,
            'clock_origin': 'owner START precedes imported phase2 START; original R gets phase2 START once'})
        selected = [repair_endpoint(M, r, problem) for r in records]
        publish(out, 'BOUNDARIES.json', {'schema': SCHEMA + '.boundaries', 'records': TRACE})
        clock(); assessments = M.exact_comparisons(selected, problem); clock()
        old = json.loads(saved['phase2_exact'])['result']['policies']; new = assessments['policies']
        check(len(old) == len(new) == 4, 'complete_reference_menu')
        differences = []
        for candidate in new[2:]:
            for reference in old:
                profile_rows = {}
                for profile in M.PROFILES:
                    lo, hi = map(M.frac, candidate['profiles'][profile]['global_interval'])
                    blo, bhi = map(M.frac, reference['profiles'][profile]['global_interval'])
                    profile_rows[profile] = {'delta_interval': [M.pair(lo - bhi), M.pair(hi - blo)],
                                             'strictly_positive': lo > bhi, 'strictly_negative': hi < blo}
                differences.append({'candidate': candidate['label'], 'v2_reference': reference['label'], 'profiles': profile_rows})
        for pin, oldraw in READS.values(): check(Path(pin['path']).read_bytes() == oldraw, 'owner_input_postimage')
        for row in M.READS.values(): check(Path(row['pin']['path']).read_bytes() == row['raw'], 'original_input_postimage')
        check(M.COUNTS['SLSQP_entered'] == M.COUNTS['cohorts'] == M.COUNTS['local_float_calls'] == 0, 'no_new_numeric_search')
        check(M.COUNTS['exact_cohorts'] == 12 and M.COUNTS['exact_R_calls'] == 768, 'full_exact_assessment')
        status, code = 'COMPLETE_EXACT_PREFIX_REPAIR_NO_DEPLOYMENT', 0
    except BaseException as e:
        status, reason = 'UNKNOWN_OR_REJECTED_PREFIX', type(e).__name__ + ':' + str(e)[:512]
    try:
        check(owned and out is not None and out.is_dir(), 'owned_output_for_publication')
        publish(out, 'EXACT_COMPARISONS.json', {'schema': SCHEMA + '.exact', 'result': assessments})
        publish(out, 'COMPARISONS.json', {'schema': SCHEMA + '.comparisons', 'records': differences})
        publish(out, 'RESULT.json', {'schema': SCHEMA + '.result', 'status': status, 'reason': reason,
            'exit_code': code, 'counts': COUNTS, 'complete': code == 0,
            'global_optimum': None, 'NDU_along_ray_optimum': None, 'adopted': False,
            'new_optimizer_model_F32_Torch_sampling_calls': 0, 'old_v2_results_preserved': True})
        publish(out, 'RECEIPT.json', {'schema': SCHEMA + '.receipt', 'status': status, 'exit_code': code,
            'counts': COUNTS, 'original_module_counts': M.COUNTS if M else None, 'runtime': runtime,
            'CPU_seconds': time.process_time(), 'wall_seconds': time.monotonic() - START,
            'maxrss_bytes_linux': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024})
        publish(out, 'MANIFEST.json', {'schema': SCHEMA + '.manifest', 'files': list(FILES), 'manifest_excludes_itself': True})
        check(code != 0 or {x.name for x in out.iterdir()} == NAMES, 'complete_seven_file_namespace')
    except BaseException as e:
        code, status, reason = 1, 'UNKNOWN_PUBLICATION_PREFIX', type(e).__name__ + ':' + str(e)[:512]
    signal.alarm(0)
    print(json.dumps({'status': status, 'reason': reason, 'exit_code': code, 'files': len(FILES),
                      'bytes': sum(x['bytes'] for x in FILES)}, sort_keys=True), flush=True)
    return code

if __name__ == '__main__':
    raise SystemExit(main())
