"""One SOURCE-FROZEN synthetic qualification, not a scientific model run."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
from types import ModuleType

KEY = 'wsp601614-coordinate56-policy-dp-functional18-20261220-v1'
CPU_BEGIN = time.process_time()
WALL_BEGIN = time.monotonic()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def write(path, obj):
    raw = encode(obj)
    need(len(raw) <= 1048576, 'bounded qualification evidence file')
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return dict(name=path.name, **pin(raw))


def load_verified_source_modules(specs, counts):
    """Verify/compile the full bundle, then execute in its fixed dependency order.

    Each spec has exactly name/origin/source/bytes/sha256. Source is bytes already
    read by the caller. On failure remove only names installed by this call;
    preexisting module identities are never replaced or removed. No automatic retry.
    """
    def need(ok, message):
        if not ok:
            raise ValueError(message)
    def mark(name):
        counts[name] = counts.get(name, 0) + 1
    need(type(counts) is dict, 'loader counts dictionary')
    mark('load_intents')
    created = []
    try:
        need(type(specs) is tuple and 0 < len(specs) <= 8, 'bounded fixed module tuple')
        seen, total, verified = set(), 0, []
        for spec in specs:
            mark('source_spec_intents')
            need(type(spec) is dict and set(spec) == {'name', 'origin', 'source', 'bytes', 'sha256'},
                 'closed source spec fields')
            name, origin, raw = spec['name'], spec['origin'], spec['source']
            need(type(name) is str and 0 < len(name) <= 64 and name.isascii()
                 and name.isidentifier() and name not in seen, 'closed distinct module name')
            need(name not in sys.modules, 'preexisting module collision')
            need(type(origin) is str and len(origin) <= 4096 and origin.startswith('/')
                 and '\x00' not in origin and origin.split('/')[-1] == name + '.py'
                 and all(x not in ('', '.', '..') for x in origin.split('/')[1:]),
                 'absolute canonical source origin')
            need(type(raw) is bytes and type(spec['bytes']) is int
                 and 0 < len(raw) == spec['bytes'] <= 1048576, 'complete source byte extent')
            expected = spec['sha256']
            need(type(expected) is str and len(expected) == 64
                 and all(c in '0123456789abcdef' for c in expected)
                 and hashlib.sha256(raw).hexdigest() == expected, 'complete source byte SHA')
            total += len(raw)
            need(total <= 1048576, 'total source byte cap')
            seen.add(name); verified.append((name, origin, raw, expected))
            mark('source_specs_verified')
        compiled = []
        for name, origin, raw, expected in verified:
            mark('compile_intents')
            code = compile(raw, origin, 'exec', dont_inherit=True, optimize=0)
            compiled.append((name, origin, code, expected))
            mark('compile_returns')
        loaded = {}
        for name, origin, code, expected in compiled:
            need(name not in sys.modules, 'module collision before install')
            module = ModuleType(name)
            module.__file__ = origin
            module.__package__ = ''
            module.__spec__ = None
            module.__loader__ = None
            module.__cached__ = None
            sys.modules[name] = module
            created.append(name)
            mark('modules_installed')
            mark('module_exec_intents')
            exec(code, module.__dict__)
            mark('module_exec_returns')
            need(sys.modules.get(name) is module and module.__name__ == name
                 and module.__file__ == origin and module.__package__ == ''
                 and module.__spec__ is None and module.__loader__ is None
                 and module.__cached__ is None, 'executed module identity unchanged')
            loaded[name] = module
        mark('load_returns')
        return loaded
    except BaseException:
        for name in reversed(created):
            existed = name in sys.modules
            sys.modules.pop(name, None)
            mark('failed_module_cleanup_steps')
            if existed:
                mark('failed_modules_removed')
        mark('load_failures')
        raise


def main():
    need(len(sys.argv) == 3, 'one frozen protocol path and full SHA')
    protocol_path = Path(sys.argv[1]).resolve()
    protocol_raw = protocol_path.read_bytes()
    need(hashlib.sha256(protocol_raw).hexdigest() == sys.argv[2], 'frozen protocol bytes')
    p = json.loads(protocol_raw)
    need(p['key'] == KEY and p['maximum_cases'] == 18 and p['automatic_retry'] is False
         and p['actual_model_inputs_allowed'] is False and p['old_qualifications_rerun'] == [],
         'only the new fixed synthetic policy/DP qualification')
    limits = dict(CPU_soft_seconds=5, CPU_hard_seconds=6, wall_seconds=15,
                  address_space_bytes=268435456, file_size_bytes=1048576,
                  open_files=64, affinity=[0], nice=15)
    need(p['resources'] == limits, 'frozen short functional envelope')
    interpreter = Path(sys.executable).resolve()
    interpreter_pin = pin(interpreter.read_bytes())
    need(p['python_executable'] == dict(path=str(interpreter), **interpreter_pin),
         'actual frozen interpreter')
    output = Path(p['execution_root'])
    need(output.parent.is_dir() and not output.is_symlink(), 'existing isolated parent')
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / 'STARTED.json', dict(key=KEY, pid=os.getpid(), protocol=pin(protocol_raw),
          cases_started=0, automatic_retry=False, scientific_executions=0))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    need(0 in os.sched_getaffinity(0), 'frozen CPU0 available')
    os.sched_setaffinity(0, {0})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    def expired(signum, frame):
        raise TimeoutError('fixed functional CPU/wall envelope reached')
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 15 - (time.monotonic() - WALL_BEGIN)))

    original_stdout, original_stderr = sys.stdout, sys.stderr
    stdout = (output / 'stdout.log').open('x', encoding='utf-8')
    stderr = (output / 'stderr.log').open('x', encoding='utf-8')
    events = (output / 'CASE_AND_DP_EVENTS.jsonl').open('xb')
    sys.stdout, sys.stderr = stdout, stderr
    completed, started, denied, event_count = [], 0, [], 0
    runner = None
    loader_counts = {}
    code = 2
    result = dict(key=KEY, passed=False, Python=sys.version, uname=list(os.uname()),
                  protocol=pin(protocol_raw), resources=limits,
                  python_executable=dict(path=str(interpreter), **interpreter_pin))
    try:
        originals = {}
        allowed_files = {protocol_path, interpreter}
        for item in p['files']:
            path = Path(item['path'])
            need(path.is_file() and not path.is_symlink(), 'one original regular source/fixture')
            raw = path.read_bytes()
            need(pin(raw) == {k: item[k] for k in ('bytes', 'sha256')}, 'full source pin ' + item['role'])
            need(item['role'] not in originals, 'unique source role')
            originals[item['role']] = raw
            allowed_files.add(path.resolve())
        roles = {'runner', 'functional_cases', 'literal_cases', 'exact_affine_policy_cells',
                 'exact_incremental_fixed_law', 'f32_coordinate_interval', 'rational_f32', 'frozen_value_core'}
        need(set(originals) == roles and len(p['files']) == 8, 'closed eight-file functional source set')
        need(Path(__file__).resolve() == next(Path(f['path']).resolve() for f in p['files']
                                             if f['role'] == 'runner'), 'actual running source identity')
        forbidden = {'numpy', 'scipy', 'torch', 'jax', 'tensorflow', 'requests', 'httpx',
                     'google', 'googleapiclient', 'kaggle', 'boto3', 'colab_cli',
                     'joint_deploy', 'joint_task', 'actual_actor', 'one_coordinate_worker',
                     'load_shared_problem', 'exact_shared_final', 'linear_coordinate_families'}
        need(not any(n.split('.', 1)[0] in forbidden or n.startswith('hepta_') for n in sys.modules),
             'no scientific/SDK modules preloaded')
        standard_root = Path(sys.base_prefix).resolve()
        output_resolved = output.resolve()
        def audit(event, args):
            if event.startswith('socket.') or event in ('subprocess.Popen', 'os.system', 'os.fork',
                    'os.forkpty', 'os.posix_spawn', 'os.exec', 'pty.spawn', 'ctypes.dlopen'):
                denied.append(event)
                raise PermissionError('functional execution has no network/process/native-load permission')
            if event == 'import' and args:
                top = str(args[0]).split('.', 1)[0]
                if top in forbidden or top.startswith('hepta_'):
                    denied.append('import:' + top)
                    raise PermissionError('scientific modules/SDK unavailable')
            if event == 'open' and args and isinstance(args[0], (str, bytes, os.PathLike)):
                target = Path(os.fsdecode(args[0])).resolve()
                inside_output = target == output_resolved or output_resolved in target.parents
                inside_standard = target == standard_root or standard_root in target.parents
                if target not in allowed_files and not inside_output and not inside_standard:
                    denied.append('open:' + str(target))
                    raise PermissionError('no scientific data/account files in synthetic qualification')
        sys.addaudithook(audit)
        source_root = Path(p['source_root']).resolve()
        names = ('rational_f32', 'f32_coordinate_interval', 'exact_affine_policy_cells',
                 'exact_incremental_fixed_law', 'frozen_value_core', 'functional_cases')
        pins_by_role = {item['role']: item for item in p['files']}
        verified = tuple(dict(name=name, origin=str(source_root / (name + '.py')),
                              source=originals[name], bytes=pins_by_role[name]['bytes'],
                              sha256=pins_by_role[name]['sha256']) for name in names)
        loaded = load_verified_source_modules(verified, loader_counts)
        functional, affine, incremental, rank, rational, original = (
            loaded[name] for name in ('functional_cases', 'exact_affine_policy_cells',
                'exact_incremental_fixed_law', 'f32_coordinate_interval',
                'rational_f32', 'frozen_value_core'))
        modules = (functional, affine, incremental, rank, rational, original)
        for module in modules:
            need(Path(module.__file__).resolve() == source_root / (module.__name__ + '.py'),
                 'closed module origin ' + module.__name__)
        frozen = json.loads(originals['literal_cases'])
        cases = frozen['cases']
        need(len(cases) == 18 and [x['name'] for x in cases] == p['case_names'],
             'all eighteen literal cases in frozen order')
        need([x['mode'] for x in cases] == ['policy'] * 12
             + ['dp', 'dp', 'dp', 'multi_cache', 'dp', 'denials'], 'fixed modes')
        def event(value):
            nonlocal event_count
            event_count += 1
            need(event_count <= 512, 'bounded complete functional journal')
            events.write(encode(value)); events.flush(); os.fsync(events.fileno())
        runner = functional.FixtureRun(frozen, event, p['incremental_operation_caps'])
        for index, case in enumerate(cases):
            need(time.process_time() < 5 and time.monotonic() - WALL_BEGIN < 15,
                 'fixed envelope before every case')
            event(dict(event='CASE_STARTED', index=index, name=case['name']))
            started += 1
            observed = runner.run_one(index)
            row = dict(index=index, name=case['name'], passed=True, observed=observed)
            completed.append(row)
            event(dict(event='CASE_COMPLETED', **row))
        snapshot = runner.snapshot()
        need(snapshot['functional_counts'] == p['expected_functional_counts'], 'all planned functional counts')
        need(snapshot['incremental_operations'] == p['expected_incremental_counts'], 'complete exact DP operation counts')
        need(snapshot['original_core_operations'] == p['expected_original_counts'], 'independent original-core full DP counts')
        need(snapshot['affine_operations'].get('policy_state_changes', 0) == 9
             and snapshot['affine_operations'].get('exact_affine_action_queries', 0) <= 512
             and snapshot['affine_operations'].get('F32_rank_value_decodes', 0) <= 512
             and snapshot['affine_operations'].get('exact_affine_threshold_bisection_steps', 0) <= 448,
             'finite new partition operations only')
        need(not denied and started == len(completed) == 18, 'no denied capabilities and all cases completed')
        need(pin(interpreter.read_bytes()) == interpreter_pin, 'interpreter unchanged')
        for item in p['files']:
            need(Path(item['path']).read_bytes() == originals[item['role']], 'all source/fixture original bytes unchanged')
        need(resource.getrlimit(resource.RLIMIT_CPU) == (5, 6)
             and resource.getrlimit(resource.RLIMIT_AS) == (268435456, 268435456)
             and resource.getrlimit(resource.RLIMIT_FSIZE) == (1048576, 1048576)
             and resource.getrlimit(resource.RLIMIT_NOFILE) == (64, 64)
             and os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
             'resource envelope unchanged')
        result.update(passed=True, status='POLICY_CELLS_INCREMENTAL_DP_18_SYNTHETIC_CASES_PASSED',
                      original_inputs_unchanged=True)
        code = 0
    except BaseException as error:
        result.update(status='FAILED_WITH_RETAINED_PREFIX', error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
        traceback.print_exc(file=stderr)
    finally:
        events.flush(); stdout.flush(); stderr.flush()
        result.update(exit_code=code, cases_started=started, cases_completed=len(completed),
                      cases=completed, event_count=event_count, denied_capabilities=denied,
                      operation_snapshot=None if runner is None else runner.snapshot(),
                      process_CPU_seconds_snapshot=time.process_time(),
                      module_CPU_seconds_delta=time.process_time() - CPU_BEGIN,
                      wall_since_module_seconds=time.monotonic() - WALL_BEGIN,
                      maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      cost_source='self process snapshots; no wait4 claim',
                      scientific_executions=0, actual_model_inputs_read=0,
                      old25_RN32_and_old18_rank_ball_tests_rerun=0,
                      original_177_Actor_DP_evaluations=0, actual_BLAS_qualification=False,
                      model_quality_claim=False, automatic_retry=False,
                      source_files=p['files'], verified_source_loader_counts=dict(loader_counts))
        result['events_file'] = pin((output / 'CASE_AND_DP_EVENTS.jsonl').read_bytes())
        rp = write(output / 'RESULT.json', result)
        stdout.write(json.dumps(dict(key=KEY, status=result['status'], exit_code=code, RESULT=rp),
                                sort_keys=True) + '\n')
        stdout.flush(); stderr.flush()
        terminal = dict(key=KEY, exit_code=code, passed=result['passed'], RESULT=rp,
                        cases_started=started, cases_completed=len(completed), automatic_retry=False,
                        streams={name: pin((output / name).read_bytes()) for name in ('stdout.log', 'stderr.log')})
        write(output / 'TERMINAL.json', terminal)
        signal.setitimer(signal.ITIMER_REAL, 0)
        sys.stdout, sys.stderr = original_stdout, original_stderr
        original_stdout.write(json.dumps(terminal, sort_keys=True) + '\n'); original_stdout.flush()
        events.close(); stdout.close(); stderr.close()
    return code


if __name__ == '__main__':
    raise SystemExit('SOURCE_ONLY integration: the completed old18 must never be rerun')
