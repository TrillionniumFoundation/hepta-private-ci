"""Bounded, original full-Actor word verification of one preselected bias vector.

The prepared request contains no candidate pin. A separately reviewed final
binding and a new single-run root approval are mandatory before any model call.
"""
from collections import Counter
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
OPERATION = 'wsp-3b67-e6-full-actor-bias-equivalence-v1-q1'
LIMITS = {'CPU_soft_seconds': 60, 'CPU_hard_seconds': 65, 'alarm_seconds': 75,
          'outer_seconds': 90, 'outer_grace_seconds': 5,
          'address_space_bytes': 1073741824, 'cgroup_memory_max_bytes': 1073741824,
          'cgroup_cpu_percent_max': 100, 'affinity_cpus': 1, 'nice_minimum': 19,
          'artifact_file_bytes': 8388608, 'artifact_total_bytes': 67108864,
          'host_mem_available_min_bytes': 4294967296, 'output_fs_free_min_bytes': 268435456}
REQUEST_KEYS = {'schema', 'operation_key', 'prepared_unbound', 'entry', 'freeze', 'protocol',
                'input_binding', 'input_root', 'candidate_identity', 'limits'}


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


def main():
    need(len(sys.argv) == 3 and all(len(h) == 64 and all(c in '0123456789abcdef' for c in h)
                                  for h in sys.argv[1:]), 'REQUEST_AND_APPROVAL_SHA_ARGUMENTS')
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
         and not sys.flags.optimize and sys.implementation.name == 'cpython', 'ISOLATED_NO_SITE_NO_PYC')
    req_raw, req_version = bootstrap_read(HERE / 'REQUEST.json', 1 << 20)
    app_raw, app_version = bootstrap_read(HERE / 'ROOT_EXECUTION_APPROVAL.json', 1 << 20)
    need(pin(req_raw)['sha256'] == sys.argv[1] and pin(app_raw)['sha256'] == sys.argv[2], 'ORIGINAL_CONTROL_HASHES')
    request, approval = document(req_raw), document(app_raw)
    need(type(request) is dict and set(request) == REQUEST_KEYS
         and request['schema'] == 'hepta.e6.full-actor-bias.request.v1'
         and request['operation_key'] == OPERATION and request['prepared_unbound'] is False
         and request['limits'] == LIMITS and type(request['candidate_identity']) is dict
         and request['candidate_identity'].get('bytes') == 32
         and type(request['input_binding']) is dict, 'BOUND_FINAL_REQUEST_REQUIRED')
    need(type(approval) is dict and approval['schema'] == 'hepta.e6.full-actor-bias.root-approval.v1'
         and approval['operation_key'] == OPERATION and approval['request'] == pin(req_raw)
         and approval['entry'] == request['entry'] and approval['freeze'] == request['freeze']
         and approval['candidate_identity'] == request['candidate_identity']
         and approval['authorized'] is True and type(approval['allowed_runs']) is int
         and approval['allowed_runs'] == 1 and approval['upstream_original_trusted_receipts_reviewed'] is True
         and approval['full_Actor_calls_maximum'] == 2772 and approval['model_adoption_authorized'] is False,
         'SINGLE_BOUND_ROOT_REVIEWED_EXECUTION')
    out = HERE / 'run_q1'
    out.mkdir(mode=0o700, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    counts = Counter()
    guard = artifacts = np = env_module = profile_module = fenv_module = fenv = None
    env_contract = dependency = fenv_contract = numeric_before = resource_before = None
    raw_source = data = binding = admission = actors = fingerprints = actor_module = None
    result = {'schema': 'hepta.e6.full-actor-bias.result.v1', 'operation_key': OPERATION,
        'passed': False, 'phase': 'preflight', 'decision': None, 'adoption_authorized': False,
        'production_eligible': False, 'automatic_retry': False, 'new_candidate_generation': 0,
        'checkpoint_writes': 0, 'TRAIN_fit_calls': 0, 'TEST_reads': 0, 'new_worlds': 0,
        'new_PMF_or_DP_calls': 0, 'threshold_search_calls': 0, 'Core_calls': 0, 'HIA_native_calls': 0,
        'underlying_BLAS_instruction_trace_verified': False, 'fresh_holdout_evaluated': False,
        'full_Actor_equivalence_verified': False, 'saved_event_PMF_candidate_identity_established': False,
        'request': pin(req_raw), 'root_approval': pin(app_raw), 'candidate': request['candidate_identity']}
    failure = None
    after_errors = []
    fingerprints_after = None
    try:
        lower_limit(resource.RLIMIT_CPU, 60, 65)
        lower_limit(resource.RLIMIT_AS, 1 << 30, 1 << 30)
        lower_limit(resource.RLIMIT_FSIZE, 8 << 20, 8 << 20)
        allowed = os.sched_getaffinity(0)
        need(allowed, 'NONEMPTY_ACTUAL_AFFINITY')
        os.sched_setaffinity(0, {min(allowed)})
        need(os.getpriority(os.PRIO_PROCESS, 0) >= 19, 'SUPERVISED_LOW_PRIORITY')
        def expired(*_):
            raise TimeoutError('FROZEN_FULL_ACTOR_BUDGET')
        signal.signal(signal.SIGALRM, expired)
        signal.signal(signal.SIGXCPU, expired)
        signal.alarm(75)
        sys.set_int_max_str_digits(100000)
        no_other_models()
        need('numpy' not in sys.modules, 'NO_MODEL_BEFORE_BINDING')
        resource_before = resource_record(True)
        freeze_raw, freeze_version = bootstrap_read(HERE / 'FREEZE_PREPARED.json', 2 << 20)
        need(pin(freeze_raw) == request['freeze'], 'APPROVED_SOURCE_FREEZE')
        freeze = document(freeze_raw)
        need(type(freeze) is dict and freeze['schema'] == 'hepta.e6.full-actor-bias.source-freeze.v1',
             'SOURCE_FREEZE_SCHEMA')
        entries = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in freeze['members']}
        need(len(entries) == len(freeze['members']) and entries['RUN.py'] == request['entry']
             and entries['PROTOCOL_PREPARED.json'] == request['protocol'], 'APPROVED_ENTRY_AND_PROTOCOL')
        bootstrap = {}
        for name in ('RUN.py', 'evidence_io.py', 'bound_io.py'):
            raw, ver = bootstrap_read(HERE / name, 2 << 20)
            need(pin(raw) == entries[name], 'EXACT_BOOTSTRAP_SOURCE')
            bootstrap[name] = (raw, ver)
        io_module = bootstrap_module('evidence_io', bootstrap['evidence_io.py'][0])
        bounded = bootstrap_module('bound_io', bootstrap['bound_io.py'][0])
        guard = bounded.Guard()
        for name, raw, ver, cap in (
                ('REQUEST.json', req_raw, req_version, 1 << 20),
                ('ROOT_EXECUTION_APPROVAL.json', app_raw, app_version, 1 << 20),
                ('FREEZE_PREPARED.json', freeze_raw, freeze_version, 2 << 20)):
            guard.remember(HERE / name, raw, ver, cap)
        for name, (raw, ver) in bootstrap.items():
            guard.remember(HERE / name, raw, ver, 2 << 20)
        raw_source = bounded.source_tree(guard, HERE, freeze)
        artifacts = io_module.Artifacts(out, total=64 << 20, per_file=8 << 20)
        artifacts.progress({'phase': 'SOURCE_GATE_COMPLETE', 'freeze': pin(freeze_raw)})
        binding_raw = guard.checked_file(HERE / 'INPUT_BINDING.json', request['input_binding'], 2 << 20)
        binding = bounded.document(binding_raw)
        need(binding['candidate_identity'] == request['candidate_identity'], 'APPROVED_CANDIDATE_INPUT_BINDING')
        for name, filename in (('rn64_reference', 'reference/rn64_reference.py'),
                               ('selection_contract', 'selection_contract.py'),
                               ('source_graph', 'reference/source_graph.py'), ('data_bind', 'data_bind.py')):
            guard.load_checked_module(name, raw_source[filename], HERE / filename)
        c, db = sys.modules['selection_contract'], sys.modules['data_bind']
        data = bounded.input_tree(guard, Path(request['input_root']), binding, db.NAMES)
        cache, origins, package, threshold_rows, admission = db.metadata(data, binding, raw_source, counts)
        result.update(phase='original_environment', admission=admission, input_binding=pin(binding_raw))
        env_contract = bounded.document(raw_source['ENVIRONMENT_CONTRACT.private.json'])
        dependency = bounded.document(raw_source['DEPENDENCY_BINARIES.private.json'])
        fenv_contract = bounded.document(raw_source['FENV_CONTRACT.private.json'])
        env_module = guard.load_checked_module('environment', raw_source['environment.py'], HERE / 'environment.py')
        np, profile_module, environment_before = env_module.open_numpy(guard, HERE, raw_source, env_contract, counts)
        fenv_module = guard.load_checked_module('fp_environment', raw_source['fp_environment.py'], HERE / 'fp_environment.py')
        fenv, numeric_before = fenv_module.before(guard, dependency, fenv_contract, counts)
        artifacts.put_json('ENVIRONMENT_BEFORE.private.json', environment_before)
        artifacts.put_json('NUMERIC_CONTROLS_BEFORE.private.json', numeric_before)
        result['phase'] = 'source_and_original_support_bind'
        for name in ('capture_head', 'actor_loader', 'actor_check'):
            filename = 'reference/capture_head.py' if name == 'capture_head' else name + '.py'
            guard.load_checked_module(name, raw_source[filename], HERE / filename)
        loader, actor_module = sys.modules['actor_loader'], sys.modules['actor_check']
        policy_class, original_legal, original_action, source_capsules = loader.load(
            np, {n: raw_source['reference/' + n] for n in loader.PINS}, counts)
        artifacts.put_json('ORIGINAL_SOURCE_CAPSULES.private.json', source_capsules)
        checkpoint_raw = db.expanded(data['CHECKPOINT.json.gz'], 1 << 20)
        need(c.pin(checkpoint_raw) == c.DECODED_CHECKPOINT_PIN, 'ORIGINAL_DECODED_CHECKPOINT_BYTES')
        original_artifact = c.document(checkpoint_raw)
        counts['original_checkpoint_JSON_decodes'] += 1
        parent_head = c.document(raw_source['reference/PARENT_HEAD_IDENTITIES.private.json'])
        parent, candidate, fingerprints = actor_module.construct(
            np, policy_class, original_artifact, data['B2_CANDIDATE.f64le'], parent_head, counts)
        actors = (parent, candidate)
        artifacts.put_json('ACTOR_IDENTITIES_BEFORE.private.json', fingerprints)
        rows = db.prepare_rows(data, raw_source, cache, origins, package, threshold_rows, admission, counts)
        result['phase'] = 'full_actor_pairs'
        parent_words, candidate_words, reference_words = bytearray(), bytearray(), bytearray()
        parent_actions, candidate_actions, predicted_actions = bytearray(), bytearray(), bytearray()
        world_outputs, previous_world = [], None
        for item in rows:
            row = item['row']
            if previous_world is not None and row['world'] != previous_world:
                artifacts.gzip_lines('rows/' + previous_world + '.jsonl.gz', world_outputs)
                world_outputs = []
            checked = actor_module.verify_one(np, parent, candidate, original_legal, original_action,
                item['public'], item['state'], item['mask'], row, item['parent4'],
                item['candidate4_reference'], admission, fenv, numeric_before['fenv']['controls'],
                counts, artifacts.progress)
            world_outputs.append(checked)
            previous_world = row['world']
            parent_words.extend(bytes.fromhex(checked['parent4_actual_f64le_hex']))
            candidate_words.extend(bytes.fromhex(checked['candidate4_actual_f64le_hex']))
            reference_words.extend(item['candidate4_reference'])
            parent_actions.append(checked['parent_action'])
            candidate_actions.append(checked['candidate_action'])
            predicted_actions.append(checked['event_predicted_action'])
        need(previous_world == '0127' and len(parent_words) == len(candidate_words) == len(reference_words) == 44352,
             'ALL_128_WORLDS_COMPLETE_FOUR_WORD_OUTPUTS')
        artifacts.gzip_lines('rows/' + previous_world + '.jsonl.gz', world_outputs)
        need(bytes(parent_words) == data['PARENT4.f64le'] and bytes(candidate_words) == bytes(reference_words)
             and candidate_actions == predicted_actions and len(candidate_actions) == 1386,
             'FINAL_GLOBAL_OUTPUT_AND_EVENT_ACTION_BYTES')
        for name, values in (('PARENT4_ACTUAL.f64le', parent_words),
                             ('CANDIDATE4_ACTUAL.f64le', candidate_words),
                             ('CANDIDATE4_REFERENCE.f64le', reference_words),
                             ('PARENT_ACTIONS.u8', parent_actions), ('CANDIDATE_ACTIONS.u8', candidate_actions),
                             ('EVENT_PREDICTED_ACTIONS.u8', predicted_actions)):
            artifacts.put(name, bytes(values))
        expected_counts = {'state_pair_attempts': 1386, 'state_pairs_verified': 1386,
            'parent_full_Actor_predict_attempts': 1386, 'parent_full_Actor_predict_returns': 1386,
            'candidate_full_Actor_predict_attempts': 1386, 'candidate_full_Actor_predict_returns': 1386,
            'parent_original_argmax_attempts': 1386, 'parent_original_argmax_returns': 1386,
            'candidate_original_argmax_attempts': 1386, 'candidate_original_argmax_returns': 1386,
            'candidate_score_reference_RN_attempts': 5544, 'candidate_score_reference_RN_returns': 5544,
            'candidate_binding_RN_attempts': 3, 'candidate_binding_RN_returns': 3,
            'prefix_preserving_actions_verified': 1386, 'input_payloads_verified_before': 524}
        need(all(counts[k] == v for k, v in expected_counts.items()), 'EXACT_COMPLETE_SCIENTIFIC_CALL_COUNTS')
        result.update(phase='pending_after', complete_rows=1386, complete_worlds=128,
                      positive_rows_by_tick=list(c.EXPECTED_TICKS), original_parent_output=c.pin(data['PARENT4.f64le']),
                      event_result=c.pin(data['EVENT_RESULT.json']), frontier_result=c.pin(data['FRONTIER_RESULT.json']),
                      full_curve=c.pin(data['CURVE.private.jsonl.gz']), expected_complete_counts=expected_counts)
    except BaseException as exc:
        failure = {'type': type(exc).__name__, 'message': str(exc)[:8192],
                   'traceback': traceback.format_exc(limit=20)[-16384:]}
    finally:
        alarm_remaining = signal.alarm(0)
        finalization_started = time.monotonic()
        # This section only checks identities and environment, never retries a
        # forward, computes a substitute candidate, or grants rollback rights.
        if actors is not None and actor_module is not None:
            try:
                fingerprints_after = tuple(actor_module.actor_fingerprint(np, a) for a in actors)
                need(guard.json_bytes(fingerprints_after) == guard.json_bytes(fingerprints), 'ACTUAL_ACTORS_UNCHANGED_AFTER')
                if artifacts is not None:
                    artifacts.put_json('ACTOR_IDENTITIES_AFTER.private.json', fingerprints_after)
            except BaseException as exc:
                after_errors.append({'gate': 'actors', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        if np is not None and profile_module is not None:
            try:
                env_after = env_module.after(guard, np, profile_module, env_contract, counts)
                if artifacts is not None: artifacts.put_json('ENVIRONMENT_AFTER.private.json', env_after)
            except BaseException as exc:
                after_errors.append({'gate': 'numeric_profile', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        if fenv is not None and numeric_before is not None:
            try:
                numeric_after = fenv_module.after(guard, dependency, fenv_contract, counts, fenv, numeric_before)
                if artifacts is not None: artifacts.put_json('NUMERIC_CONTROLS_AFTER.private.json', numeric_after)
            except BaseException as exc:
                after_errors.append({'gate': 'floating_controls', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        source_after = {}
        file_after_errors = []
        if guard is not None:
            source_after, errors = guard.after()
            file_after_errors = errors
            after_errors.extend(errors)
        try:
            no_other_models()
            resource_after = resource_record(False)
            if resource_before is not None:
                need(resource_after['cgroup_path'] == resource_before['cgroup_path']
                     and all(resource_after['cgroup_files'][n] == resource_before['cgroup_files'][n]
                             for n in ('memory.max', 'cpu.max')), 'ACTUAL_RESOURCE_CAPS_UNCHANGED')
        except BaseException as exc:
            resource_after = None
            after_errors.append({'gate': 'resources', 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        complete = failure is None and result['phase'] == 'pending_after' and not after_errors
        if complete:
            complete = (counts['fenv_observations'] == 5546
                        and counts['libm_readonly_fegetmode_attempts'] == counts['libm_readonly_fegetmode_returns'] == 5546
                        and counts['libm_readonly_fegetround_attempts'] == counts['libm_readonly_fegetround_returns'] == 5546)
            if not complete:
                after_errors.append({'gate': 'complete_metadata_counts', 'message': 'FENV_COUNT_MISMATCH'})
        file_after_equal = (guard is not None and not file_after_errors
                            and guard.json_bytes(guard.records) == guard.json_bytes(source_after))
        checkpoint_after_equal = None
        if guard is not None and type(request.get('input_root')) is str:
            cp = str(Path(request['input_root']) / 'CHECKPOINT.json.gz')
            if cp in guard.records:
                checkpoint_after_equal = cp in source_after and guard.records[cp] == source_after[cp]
        result.update(passed=complete, phase='completed' if complete else 'NOT_COMPLETED',
            failure=failure, after_errors=after_errors, counters=dict(counts),
            full_Actor_equivalence_verified=complete, saved_event_PMF_candidate_identity_established=complete,
            interpretation_scope='Only the bound selected model on the 128 saved TRAIN worlds, original learned law and prefix event policy; no fresh quality or production authority.',
            original_checkpoint_unchanged=checkpoint_after_equal,
            source_and_inputs_before={} if guard is None else guard.records,
            source_and_inputs_after=source_after, source_and_inputs_after_equal=file_after_equal,
            resource_before=resource_before, resource_after=resource_after,
            actual_python=sys.version, actual_command_executable=sys.executable,
            CPU_seconds=time.process_time()-cpu_started, wall_seconds=time.monotonic()-started,
            maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            alarm_remaining_when_cancelled=alarm_remaining, alarm_excludes_final_after_and_output=True,
            finalization_wall_before_output_seconds=time.monotonic()-finalization_started,
            original_outer_timeout_and_trusted_terminal_still_required=True,
            historical_unsaved_U4_identity_claim=False, universal_BLAS_equivalence_claim=False,
            source_implied_completed_predict_work={
                'scope': 'Derived from unchanged source and completed predict returns; not instrumented BLAS calls.',
                'W1_48_by_85_GEMV': counts['parent_full_Actor_predict_returns']+counts['candidate_full_Actor_predict_returns'],
                'hidden_48_tanh': counts['parent_full_Actor_predict_returns']+counts['candidate_full_Actor_predict_returns'],
                'W2_complete_4_by_48_GEMV': counts['parent_full_Actor_predict_returns']+counts['candidate_full_Actor_predict_returns'],
                'four_element_bias_add': counts['parent_full_Actor_predict_returns']+counts['candidate_full_Actor_predict_returns'],
                'scalar_sigmoid': counts['parent_full_Actor_predict_returns']+counts['candidate_full_Actor_predict_returns'],
                'renewal_transition_matvecs': 6*(counts['parent_full_Actor_predict_returns']+counts['candidate_full_Actor_predict_returns']),
                'other_numpy_or_BLAS_operations_not_separately_instrumented': True})
        try:
            if artifacts is not None:
                result['artifacts_before_result'] = artifacts.finish()
                artifacts.put_json('RESULT.json', result)
                observed = {str(p.relative_to(out)): pin(p.read_bytes()) for p in out.rglob('*') if p.is_file()}
                need(sum(v['bytes'] for v in observed.values()) <= LIMITS['artifact_total_bytes'], 'FINAL_ARTIFACT_TOTAL')
                manifest = {'schema': 'hepta.e6.full-actor-bias.artifacts.v1', 'files': observed,
                            'original_trusted_terminal_external': True}
                artifacts.put_json('MANIFEST.private.json', manifest)
            else:
                raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
                need(len(raw) <= 1 << 20, 'BOUNDED_PREFLIGHT_FAILURE')
                with (out / 'RESULT.json').open('xb') as stream:
                    stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        except BaseException as exc:
            result['passed'] = False
            sys.stderr.write('PUBLICATION_FAILURE '+type(exc).__name__+': '+str(exc)[:2048]+'\n')
        print(json.dumps({'operation_key': OPERATION, 'passed': result['passed'], 'phase': result['phase'],
                          'full_Actor_predict_returns': counts['parent_full_Actor_predict_returns']+
                                                        counts['candidate_full_Actor_predict_returns']}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
