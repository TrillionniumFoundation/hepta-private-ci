"""Prepared-only fresh E6/candidate holdout. A null candidate/seed cannot run.

No entropy, world, model or fit is executed at module import. The one actual
run needs a separate bound request and original root approval.
"""
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types

HERE = Path(__file__).resolve().parent
OPERATION = 'wsp-3b67-e6-three-bias-fresh-holdout-v1-q1'
LIMITS = {'CPU_soft_seconds': 1800, 'CPU_hard_seconds': 1810, 'alarm_seconds': 1860,
          'outer_seconds': 1900, 'outer_grace_seconds': 5,
          'address_space_bytes': 2147483648, 'cgroup_memory_max_bytes': 2147483648,
          'cgroup_cpu_percent_max': 100, 'affinity_cpus': 1, 'nice_minimum': 19,
          'artifact_file_bytes': 134217728, 'artifact_total_bytes': 536870912,
          'host_mem_available_min_bytes': 6442450944, 'output_fs_free_min_bytes': 1073741824}
REQUEST_KEYS = {'schema', 'operation_key', 'prepared_unbound', 'entry', 'freeze', 'protocol',
                'input_binding', 'input_root', 'candidate_identity', 'limits',
                'trusted_full_actor_job_id', 'full_actor_source', 'seed_identity'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def document(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'DUPLICATE_JSON_KEY')
            out[key] = value
        return out
    def bad(_):
        raise ValueError('NONFINITE_JSON_TOKEN')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def version(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)


def bootstrap_read(path, cap):
    need(path.is_absolute() and path.resolve(strict=True) == path, 'CANONICAL_BOOTSTRAP_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap,
             'BOUNDED_BOOTSTRAP_FILE')
        raw = f.read(cap + 1)
        b = os.fstat(f.fileno())
    need(version(a) == version(b) == version(path.lstat()) and len(raw) == a.st_size <= cap,
         'SAME_BOOTSTRAP_SNAPSHOT')
    return raw, version(a)


def bootstrap_module(name, raw):
    need(name not in sys.modules, 'FRESH_BOOTSTRAP_MODULE')
    module = types.ModuleType(name)
    module.__file__ = str(HERE / (name + '.py'))
    sys.modules[name] = module
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    return module


def lower_limit(which, soft, hard):
    prior = resource.getrlimit(which)
    need((prior[0] == resource.RLIM_INFINITY or prior[0] >= soft)
         and (prior[1] == resource.RLIM_INFINITY or prior[1] >= hard), 'NO_RESOURCE_LIMIT_WEAKENING')
    resource.setrlimit(which, (soft, hard))


def proc_text(path, cap=65536):
    with open(path, 'rb') as f:
        raw = f.read(cap + 1)
    need(len(raw) <= cap, 'BOUNDED_RESOURCE_METADATA')
    return raw.decode('ascii')


def resource_record(require_headroom):
    need(sys.platform == 'linux', 'LINUX_RESOURCE_PROFILE')
    lines = proc_text('/proc/self/cgroup').splitlines()
    groups = [line[3:] for line in lines if line.startswith('0::')]
    need(len(groups) == 1 and groups[0].startswith('/') and '..' not in Path(groups[0]).parts,
         'ONE_ACTUAL_CGROUP_V2')
    cg = Path('/sys/fs/cgroup') / groups[0].lstrip('/')
    need(cg.resolve(strict=True) == cg, 'CANONICAL_CGROUP_METADATA_PATH')
    values = {n: proc_text(cg / n).strip() for n in
              ('memory.max', 'memory.current', 'cpu.max', 'cpu.stat', 'pids.current')}
    need(values['memory.max'].isdigit() and 0 < int(values['memory.max']) <= LIMITS['cgroup_memory_max_bytes'],
         'REAL_CGROUP_MEMORY_CAP')
    cpu = values['cpu.max'].split()
    need(len(cpu) == 2 and all(x.isdigit() for x in cpu) and int(cpu[1]) > 0
         and 0 < int(cpu[0]) <= int(cpu[1]), 'REAL_SINGLE_CPU_CGROUP_CAP')
    available = [line.split()[1:] for line in proc_text('/proc/meminfo').splitlines()
                 if line.startswith('MemAvailable:')]
    need(len(available) == 1 and len(available[0]) == 2 and available[0][1] == 'kB', 'MEMAVAILABLE_SCHEMA')
    available_bytes = int(available[0][0]) * 1024
    fs = os.statvfs(HERE)
    free_bytes = fs.f_bavail * fs.f_frsize
    if require_headroom:
        need(available_bytes >= LIMITS['host_mem_available_min_bytes']
             and free_bytes >= LIMITS['output_fs_free_min_bytes'], 'DECLARED_RESOURCE_HEADROOM')
    return {'cgroup_path': str(cg), 'cgroup_files': values, 'MemAvailable_bytes': available_bytes,
            'filesystem_available_bytes': free_bytes, 'affinity': sorted(os.sched_getaffinity(0)),
            'nice': os.getpriority(os.PRIO_PROCESS, 0),
            'rlimits': {n: list(resource.getrlimit(getattr(resource, n))) for n in
                        ('RLIMIT_CPU', 'RLIMIT_AS', 'RLIMIT_FSIZE')},
            'scope': 'This process cgroup and rlimits; SSH/control/host services are not a whole-host bound.'}


def no_other_models():
    need(not any(n.split('.')[0] in {'torch', 'jax', 'scipy', 'tensorflow'} for n in sys.modules),
         'NO_OTHER_MODEL_OR_FIT_LIBRARY')


def source_bytes(guard, freeze):
    need(type(freeze) is dict and freeze.get('schema') == 'hepta.e6.fresh-holdout.source-freeze.v1'
         and type(freeze.get('members')) is list and 1 <= len(freeze['members']) <= 160,
         'FRESH_HOLDOUT_SOURCE_FREEZE')
    raw, total = {}, 0
    for entry in freeze['members']:
        need(type(entry) is dict and set(entry) == {'path', 'bytes', 'sha256'}, 'FREEZE_ENTRY')
        name = entry['path']
        need(type(name) is str and name and str(Path(name)) == name
             and not Path(name).is_absolute() and '..' not in Path(name).parts and name not in raw,
             'UNIQUE_CANONICAL_SOURCE_NAME')
        raw[name] = guard.checked_file(HERE/name, {k: entry[k] for k in ('bytes', 'sha256')}, 2 << 20)
        total += len(raw[name])
        need(total <= 8 << 20, 'COMPLETE_SOURCE_BYTE_CAP')
    return raw


def main():
    need(len(sys.argv) == 3 and all(len(h) == 64 and all(c in '0123456789abcdef' for c in h)
                                  for h in sys.argv[1:]), 'REQUEST_APPROVAL_SHA_ARGUMENTS')
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
         and not sys.flags.optimize and sys.implementation.name == 'cpython', 'ISOLATED_NO_SITE_NO_PYC')
    req_raw, req_version = bootstrap_read(HERE/'REQUEST.json', 1 << 20)
    app_raw, app_version = bootstrap_read(HERE/'ROOT_EXECUTION_APPROVAL.json', 1 << 20)
    need(pin(req_raw)['sha256'] == sys.argv[1] and pin(app_raw)['sha256'] == sys.argv[2], 'ORIGINAL_CONTROL_HASHES')
    request, approval = document(req_raw), document(app_raw)
    need(type(request) is dict and set(request) == REQUEST_KEYS
         and request['schema'] == 'hepta.e6.fresh-holdout.request.v1'
         and request['operation_key'] == OPERATION and request['prepared_unbound'] is False
         and json.dumps(request['limits'], sort_keys=True) == json.dumps(LIMITS, sort_keys=True)
         and type(request['candidate_identity']) is dict and request['candidate_identity'].get('bytes') == 32
         and request['seed_identity'] is None and type(request['input_binding']) is dict
         and type(request['full_actor_source']) is dict
         and type(request['trusted_full_actor_job_id']) is str,
         'BOUND_CANDIDATE_WITH_NEW_UNCHOSEN_ENTROPY_REQUIRED')
    need(type(approval) is dict and approval.get('schema') == 'hepta.e6.fresh-holdout.root-approval.v1'
         and approval.get('operation_key') == OPERATION and approval.get('request') == pin(req_raw)
         and approval.get('entry') == request['entry'] and approval.get('freeze') == request['freeze']
         and approval.get('candidate_identity') == request['candidate_identity']
         and approval.get('trusted_full_actor_job_id') == request['trusted_full_actor_job_id']
         and approval.get('full_actor_source') == request['full_actor_source']
         and approval.get('authorized') is True and type(approval.get('allowed_runs')) is int
         and approval['allowed_runs'] == 1 and approval.get('source_and_synthetic_qualification_reviewed') is True
         and approval.get('prior_full_actor_original_trusted_terminal_independently_verified') is True
         and approval.get('prior_full_actor_source_and_input_provenance_reviewed') is True
         and approval.get('fresh_worlds') == 2048 and approval.get('conditional_PMFs') == 8192
         and approval.get('maximum_new_entropy_acquisitions') == 1
         and approval.get('model_adoption_authorized') is False,
         'ONE_ROOT_REVIEWED_FRESH_HOLDOUT_EXECUTION')
    out_root = HERE/'run_q1'
    out_root.mkdir(mode=0o700, exist_ok=False)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    counts, clocks = Counter(), defaultdict(float)
    guard = out = np = env = profile = fenv_module = fenv = actors = actor_module = None
    env_contract = dependency = fenv_contract = numeric_before = resource_before = None
    source = interfaces = admission = binding = actor_before = None
    failure, after_errors, source_after = None, [], {}
    result = {'schema': 'hepta.e6.fresh-holdout.result.v1', 'operation_key': OPERATION,
        'completed': False, 'phase': 'preflight', 'decision': None, 'production_eligible': False,
        'adoption_authorized': False, 'checkpoint_writes': 0, 'candidate_search_or_fit_calls': 0,
        'old_TEST_or_TRAIN_observation_reads': 0, 'Core_calls': 0, 'HIA_native_calls': 0,
        'bootstrap_replicates': 0, 'automatic_retry': False, 'candidate': request['candidate_identity'],
        'request': pin(req_raw), 'root_approval': pin(app_raw), 'population_quality_confirmed': False,
        'root_entropy_independence_assumption_required': True}
    try:
        lower_limit(resource.RLIMIT_CPU, 1800, 1810)
        lower_limit(resource.RLIMIT_AS, 2 << 30, 2 << 30)
        lower_limit(resource.RLIMIT_FSIZE, 128 << 20, 128 << 20)
        allowed = os.sched_getaffinity(0)
        need(allowed, 'ACTUAL_AFFINITY')
        os.sched_setaffinity(0, {min(allowed)})
        need(os.getpriority(os.PRIO_PROCESS, 0) >= 19, 'SUPERVISED_LOW_PRIORITY')
        def expired(*_):
            raise TimeoutError('FROZEN_FRESH_HOLDOUT_BUDGET')
        signal.signal(signal.SIGALRM, expired); signal.signal(signal.SIGXCPU, expired)
        signal.alarm(1860)
        sys.set_int_max_str_digits(100000)
        no_other_models()
        need('numpy' not in sys.modules, 'NO_MODEL_OR_SEED_BEFORE_CANDIDATE_BINDING')
        resource_before = resource_record(True)
        frozen_raw, frozen_version = bootstrap_read(HERE/'FREEZE_PREPARED.json', 2 << 20)
        need(pin(frozen_raw) == request['freeze'], 'BOUND_FRESH_SOURCE_FREEZE')
        freeze = document(frozen_raw)
        entries = {x['path']: {k: x[k] for k in ('bytes', 'sha256')} for x in freeze['members']}
        need(len(entries) == len(freeze['members']) and entries['RUN.py'] == request['entry']
             and entries['PROTOCOL_PREPARED.json'] == request['protocol'], 'EXACT_ENTRY_AND_PROTOCOL')
        bootstrap = {}
        for name in ('RUN.py', 'evidence_io.py', 'bound_io.py'):
            raw, ver = bootstrap_read(HERE/name, 2 << 20)
            need(pin(raw) == entries[name], 'VERIFIED_BOOTSTRAP_BYTES')
            bootstrap[name] = raw, ver
        io_module = bootstrap_module('evidence_io', bootstrap['evidence_io.py'][0])
        bound = bootstrap_module('bound_io', bootstrap['bound_io.py'][0])
        guard = bound.Guard()
        for name, raw, ver, cap in (
                ('REQUEST.json', req_raw, req_version, 1 << 20),
                ('ROOT_EXECUTION_APPROVAL.json', app_raw, app_version, 1 << 20),
                ('FREEZE_PREPARED.json', frozen_raw, frozen_version, 2 << 20)):
            guard.remember(HERE/name, raw, ver, cap)
        for name, (raw, ver) in bootstrap.items():
            guard.remember(HERE/name, raw, ver, 2 << 20)
        source = source_bytes(guard, freeze)
        out = io_module.Artifacts(out_root, total=512 << 20, per_file=128 << 20)
        out.progress({'phase': 'SOURCE_COMPLETE', 'freeze': pin(frozen_raw)})
        for name, path in (('rn64_reference', 'reference/rn64_reference.py'),
                           ('selection_contract', 'selection_contract.py'), ('domain', 'domain.py'),
                           ('controls', 'controls.py')):
            guard.load_checked_module(name, source[path], HERE/path)
        controls = sys.modules['controls']
        binding_raw = guard.checked_file(HERE/'INPUT_BINDING.json', request['input_binding'], 2 << 20)
        binding = document(binding_raw)
        need(binding.get('candidate_identity') == request['candidate_identity']
             and binding.get('full_actor_source') == request['full_actor_source'], 'FRESH_INPUT_CANDIDATE_BINDING')
        data = bound.input_tree(guard, Path(request['input_root']), binding, controls.INPUT_NAMES)
        artifact, admission = controls.admit(data, request['candidate_identity'],
            request['trusted_full_actor_job_id'], request['full_actor_source'], counts)
        out.put_json('CANDIDATE_ADMISSION.private.json', admission)
        result.update(phase='numeric_environment', candidate_admission=admission,
                      input_binding=pin(binding_raw))
        env_contract = document(source['ENVIRONMENT_CONTRACT.private.json'])
        dependency = document(source['DEPENDENCY_BINARIES.private.json'])
        fenv_contract = document(source['FENV_CONTRACT.private.json'])
        env = guard.load_checked_module('environment', source['environment.py'], HERE/'environment.py')
        np, profile, numeric_profile_before = env.open_numpy(guard, HERE, source, env_contract, counts)
        fenv_module = guard.load_checked_module('fp_environment', source['fp_environment.py'], HERE/'fp_environment.py')
        fenv, numeric_before = fenv_module.before(guard, dependency, fenv_contract, counts)
        out.put_json('NUMERIC_PROFILE_BEFORE.private.json', numeric_profile_before)
        out.put_json('FLOAT_CONTROLS_BEFORE.private.json', numeric_before)
        for name, path in (('common', 'reference/common.py'),
                           ('original_loader', 'reference/original_loader.py'),
                           ('capture_head', 'reference/capture_head.py'),
                           ('actor_loader', 'actor_loader.py'), ('actor_check', 'actor_check.py'),
                           ('actual_policy', 'actual_policy.py'), ('policy_flow', 'policy_flow.py'),
                           ('empirical', 'empirical.py'), ('sampling', 'sampling.py'),
                           ('one_pair_statistics', 'one_pair_statistics.py'), ('orchestrate', 'orchestrate.py')):
            guard.load_checked_module(name, source[path], HERE/path)
        assets = document(source['reference/original_ASSETS.json'])
        old = sys.modules['original_loader']
        interfaces = old.load_learned(np, HERE/'reference/assets/learned',
                                      assets['learned_sources'], assets['generator'])
        loader, actor_module = sys.modules['actor_loader'], sys.modules['actor_check']
        policy_class, original_legal, original_action, capsule = loader.load(
            np, {n: source['reference/'+n] for n in loader.PINS}, counts)
        head = document(source['reference/PARENT_HEAD_IDENTITIES.private.json'])
        parent, candidate, actor_before = actor_module.construct(np, policy_class, artifact,
            data['B2_CANDIDATE.f64le'], head, counts)
        actors = parent, candidate
        out.put_json('ACTOR_IDENTITIES_BEFORE.private.json', actor_before)
        out.put_json('ORIGINAL_ACTOR_CAPSULE.private.json', capsule)
        # The original evaluation-law loader reads only the two already pinned
        # evaluation assets, after this new immutable candidate seal.
        seal = io_module.json_bytes({'stage': 'candidates_frozen', 'selection_law': 'learned',
            'candidate': request['candidate_identity'], 'full_Actor_result': admission['full_Actor_result'],
            'new_entropy_acquisitions_so_far': counts['entropy_acquisition_attempts']})
        out.put('CANDIDATE_BEFORE_ENTROPY_SEAL.private.json', seal)
        independent = old.load_independent_tables(np, interfaces, parent,
            Path(request['input_root'])/'evaluation', assets['evaluation_sources'], seal, pin(seal))
        counts['independent_saved_table_loads'] += 1
        result['phase'] = 'new_entropy_worlds_and_complete_PMFS'
        scientific = sys.modules['orchestrate'].run_worlds(np, interfaces, parent, candidate,
            independent, original_legal, original_action, request['candidate_identity'], pin(app_raw),
            fenv, numeric_before['fenv']['controls'], sys.modules['one_pair_statistics'].FreshPairStatistics,
            HERE/'reference/statistics_assets', out, counts, clocks)
        result.update(phase='pending_after', scientific_result=scientific,
                      source_law_checked_matmul_audit=dict(interfaces.checked_audit))
    except BaseException as exc:
        failure = {'type': type(exc).__name__, 'message': str(exc)[:8192],
                   'traceback': traceback.format_exc(limit=20)[-16384:]}
    finally:
        alarm_remaining = signal.alarm(0)
        finalization = time.monotonic()
        if actors is not None and actor_module is not None:
            try:
                after = tuple(actor_module.actor_fingerprint(np, a) for a in actors)
                need(guard.json_bytes(after) == guard.json_bytes(actor_before), 'BOTH_COMPLETE_ACTORS_UNCHANGED')
                if out is not None: out.put_json('ACTOR_IDENTITIES_AFTER.private.json', after)
            except BaseException as exc:
                after_errors.append({'gate': 'actors', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        if np is not None and profile is not None:
            try:
                after = env.after(guard, np, profile, env_contract, counts)
                if out is not None: out.put_json('NUMERIC_PROFILE_AFTER.private.json', after)
            except BaseException as exc:
                after_errors.append({'gate': 'numeric_profile', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        if fenv is not None and numeric_before is not None:
            try:
                after = fenv_module.after(guard, dependency, fenv_contract, counts, fenv, numeric_before)
                if out is not None: out.put_json('FLOAT_CONTROLS_AFTER.private.json', after)
            except BaseException as exc:
                after_errors.append({'gate': 'floating_controls', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        file_errors = []
        if guard is not None:
            source_after, file_errors = guard.after()
            after_errors.extend(file_errors)
        try:
            no_other_models()
            resource_after = resource_record(False)
            if resource_before is not None:
                need(resource_after['cgroup_path'] == resource_before['cgroup_path']
                     and all(resource_after['cgroup_files'][n] == resource_before['cgroup_files'][n]
                             for n in ('memory.max', 'cpu.max')), 'RESOURCE_CAPS_UNCHANGED')
        except BaseException as exc:
            resource_after = None
            after_errors.append({'gate': 'resources', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        file_equal = guard is not None and not file_errors and guard.json_bytes(guard.records) == guard.json_bytes(source_after)
        complete = failure is None and result['phase'] == 'pending_after' and not after_errors and file_equal
        predicts = counts['e6_full_Actor_predict_returns'] + counts['candidate_full_Actor_predict_returns']
        if complete:
            expected_fenv = 2 + 2*predicts
            need_counts = (counts['fenv_observations'] == expected_fenv
                and counts['libm_readonly_fegetmode_attempts'] == counts['libm_readonly_fegetmode_returns'] == expected_fenv
                and counts['libm_readonly_fegetround_attempts'] == counts['libm_readonly_fegetround_returns'] == expected_fenv
                and counts['policy_callback_attempts'] == counts['policy_callback_returns'] == predicts
                and counts['complete_conditional_PMFs'] == counts['conditional_PMF_attempts'] == 8192
                and counts['fresh_worlds_complete'] == 2048 and counts['paired_statistics_updates'] == 1024)
            if not need_counts:
                complete = False
                after_errors.append({'gate': 'complete_counts', 'message': 'FULL_PIPELINE_COUNTS_INCONSISTENT'})
        primary = complete and result['scientific_result']['primary_component_bounds_all_pass']
        checkpoint_equal = None
        if guard is not None and type(request.get('input_root')) is str:
            key = str(Path(request['input_root'])/'CHECKPOINT.json.gz')
            if key in guard.records:
                checkpoint_equal = source_after.get(key) == guard.records[key]
        result.update(completed=complete, phase='completed' if complete else 'NOT_COMPLETED',
            failure=failure, after_errors=after_errors, counters=dict(counts), timings=dict(clocks),
            source_and_inputs_before={} if guard is None else guard.records,
            source_and_inputs_after=source_after, source_and_inputs_after_equal=file_equal,
            original_checkpoint_unchanged=checkpoint_equal,
            conditional_primary_bounds_and_inprocess_gates_pass=bool(primary),
            confirmation_status=('PENDING_TRUSTED_TERMINAL' if primary else
                                 'INCONCLUSIVE' if complete else 'NOT_COMPLETED'),
            failed_confirmation_is_not_proof_of_no_improvement=True,
            population_quality_confirmed=False,
            external_original_trusted_terminal_and_entropy_provenance_still_required=True,
            statistical_scope='One preselected candidate, two fixed laws, 1024 paired IID/OOD blocks; complete world mixtures before CVaR.',
            bootstrap_replicates=0, bootstrap_is_approximate_design_interface_not_executed=True,
            other_BP_comparator=None,
            resource_before=resource_before, resource_after=resource_after,
            actual_python=sys.version, actual_command_executable=sys.executable,
            CPU_seconds=time.process_time()-start_cpu, wall_seconds=time.monotonic()-start_wall,
            maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            alarm_remaining_when_cancelled=alarm_remaining, alarm_excludes_final_after_and_output=True,
            finalization_wall_before_output_seconds=time.monotonic()-finalization,
            source_implied_completed_predict_work={
                'scope': 'Derived from original predict returns, not instrumented BLAS calls.',
                'W1_48_by_85_GEMV': predicts, 'hidden48_tanh': predicts,
                'W2_complete_4_by_48_GEMV': predicts, 'four_bias_add': predicts,
                'scalar_sigmoid': predicts, 'renewal_transition_matvecs': 6*predicts,
                'evaluation_law_checked_matmul_has_separate_counts': True})
        try:
            if out is not None:
                result['artifacts_before_result'] = out.finish()
                out.put_json('RESULT.json', result)
                observed = {str(p.relative_to(out_root)): pin(p.read_bytes()) for p in out_root.rglob('*') if p.is_file()}
                need(sum(p['bytes'] for p in observed.values()) <= LIMITS['artifact_total_bytes'], 'FINAL_OUTPUT_BYTE_CAP')
                out.put_json('MANIFEST.private.json', {'schema': 'hepta.e6.fresh-holdout.artifacts.v1',
                    'files': observed, 'original_trusted_terminal_external': True})
            else:
                raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
                need(len(raw) <= 1 << 20, 'BOUNDED_PREFLIGHT_FAILURE')
                with (out_root/'RESULT.json').open('xb') as f:
                    f.write(raw); f.flush(); os.fsync(f.fileno())
        except BaseException as exc:
            result['completed'] = False
            sys.stderr.write('PUBLICATION_FAILURE '+type(exc).__name__+': '+str(exc)[:2048]+'\n')
        print(json.dumps({'operation_key': OPERATION, 'completed': result['completed'],
            'phase': result['phase'], 'fresh_worlds': counts['fresh_worlds_complete'],
            'conditional_PMFS': counts['complete_conditional_PMFs'],
            'actual_Actor_returns': predicts, 'new_entropy_returns': counts['entropy_acquisition_returns']}, sort_keys=True))
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())


