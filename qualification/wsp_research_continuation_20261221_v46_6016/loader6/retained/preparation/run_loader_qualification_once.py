"""Six new loader-only cases; old numerical target modules are forbidden."""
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

KEY = 'wsp601614-verified-source-loader-functional6-20261220-v1'
CPU_BEGIN = time.process_time()
WALL_BEGIN = time.monotonic()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def write(path, value):
    raw = encode(value)
    need(len(raw) <= 1048576, 'bounded loader evidence')
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return dict(name=path.name, **pin(raw))


def main():
    need(len(sys.argv) == 3, 'frozen loader protocol and SHA')
    protocol_path = Path(sys.argv[1]).resolve()
    protocol_raw = protocol_path.read_bytes()
    need(hashlib.sha256(protocol_raw).hexdigest() == sys.argv[2], 'protocol identity')
    p = json.loads(protocol_raw)
    need(p['key'] == KEY and p['maximum_cases'] == 6 and p['automatic_retry'] is False
         and p['old_target_module_imports_allowed'] is False, 'six loader-only cases')
    limits = dict(CPU_soft_seconds=5, CPU_hard_seconds=6, wall_seconds=15,
                  address_space_bytes=268435456, file_size_bytes=1048576,
                  open_files=64, affinity=[0], nice=15)
    need(p['resources'] == limits, 'same short independent functional envelope')
    runtime = Path(sys.executable).resolve()
    runtime_pin = pin(runtime.read_bytes())
    need(p['python_executable'] == dict(path=str(runtime), **runtime_pin), 'actual fixed interpreter')
    output = Path(p['execution_root'])
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / 'STARTED.json', dict(key=KEY, pid=os.getpid(), protocol=pin(protocol_raw),
          cases_started=0, target_algorithm_calls=0, automatic_retry=False))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    need(0 in os.sched_getaffinity(0), 'fixed CPU0 available')
    os.sched_setaffinity(0, {0}); os.setpriority(os.PRIO_PROCESS, 0, 15)
    def expired(signum, frame):
        raise TimeoutError('fixed loader qualification CPU/wall envelope')
    signal.signal(signal.SIGALRM, expired); signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 15 - (time.monotonic() - WALL_BEGIN)))
    old_stdout, old_stderr = sys.stdout, sys.stderr
    stdout = (output / 'stdout.log').open('x', encoding='utf-8')
    stderr = (output / 'stderr.log').open('x', encoding='utf-8')
    events = (output / 'CASE_EVENTS.jsonl').open('xb')
    sys.stdout, sys.stderr = stdout, stderr
    started, complete, denials, loader_counts = 0, [], [], {}
    bootstrap_counts = {}
    code = 2
    result = dict(key=KEY, passed=False, protocol=pin(protocol_raw), Python=sys.version,
                  uname=list(os.uname()), resources=limits)
    try:
        originals, allowed = {}, {protocol_path, runtime}
        for item in p['files']:
            path = Path(item['path'])
            need(path.is_file() and not path.is_symlink(), 'regular pinned loader input')
            raw = path.read_bytes()
            need(pin(raw) == {k: item[k] for k in ('bytes', 'sha256')}, 'source whole bytes')
            need(item['role'] not in originals, 'unique source role')
            originals[item['role']] = raw; allowed.add(path.resolve())
        need(set(originals) == {'runner', 'loader', 'fixtures'} and len(p['files']) == 3,
             'three closed source/fixture inputs')
        need(Path(__file__).resolve() == next(Path(x['path']).resolve() for x in p['files']
                                             if x['role'] == 'runner'), 'actual runner identity')
        forbidden = {'numpy', 'scipy', 'torch', 'jax', 'tensorflow', 'requests', 'httpx',
                     'google', 'kaggle', 'colab_cli', 'boto3', 'actual_actor', 'joint_deploy',
                     'functional_cases', 'exact_affine_policy_cells', 'exact_incremental_fixed_law',
                     'f32_coordinate_interval', 'rational_f32', 'frozen_value_core', 'load_shared_problem'}
        need(not any(n.split('.', 1)[0] in forbidden or n.startswith('hepta_') for n in sys.modules),
             'no old mathematical or scientific target imported')
        std_root, out_root = Path(sys.base_prefix).resolve(), output.resolve()
        def audit(event, args):
            if event.startswith('socket.') or event in ('subprocess.Popen', 'os.system', 'os.fork',
                    'os.forkpty', 'os.posix_spawn', 'os.exec', 'pty.spawn', 'ctypes.dlopen'):
                denials.append(event); raise PermissionError('loader qualification denies external effects')
            if event == 'import' and args:
                top = str(args[0]).split('.', 1)[0]
                if top in forbidden or top.startswith('hepta_'):
                    denials.append('import:' + top); raise PermissionError('old target imports forbidden')
            if event == 'open' and args and isinstance(args[0], (str, bytes, os.PathLike)):
                target = Path(os.fsdecode(args[0])).resolve()
                if target not in allowed and out_root not in target.parents and std_root not in target.parents:
                    denials.append('open:' + str(target)); raise PermissionError('no unbound cache/source/data read')
        sys.addaudithook(audit)
        loader_origin = next(x['path'] for x in p['files'] if x['role'] == 'loader')
        # Bootstrap only from the already verified loader source bytes. No
        # importlib path machinery and no .pyc lookup even for the loader itself.
        namespace = dict(__name__='wsp_verified_loader_bootstrap', __file__=loader_origin,
                         __package__='', __spec__=None, __loader__=None, __cached__=None)
        bootstrap_counts['compile_intents'] = 1
        bootstrap_code = compile(originals['loader'], loader_origin, 'exec', dont_inherit=True, optimize=0)
        bootstrap_counts['compile_returns'] = 1
        bootstrap_counts['module_exec_intents'] = 1
        exec(bootstrap_code, namespace)
        bootstrap_counts['module_exec_returns'] = 1
        load = namespace['load_verified_source_modules']
        frozen = json.loads(originals['fixtures']); cases = frozen['cases']
        need(len(cases) == 6 and [x['name'] for x in cases] == p['case_names'], 'six exact literal loader cases')
        def event(row):
            events.write(encode(row)); events.flush(); os.fsync(events.fileno())
        def spec(module):
            raw = module['source'].encode('utf-8')
            return dict(name=module['name'], origin=frozen['virtual_origin_root'] + '/' + module['name'] + '.py',
                        source=raw, **pin(raw))
        fixture_names = set()
        for module in frozen['success_modules']:
            fixture_names.add(module['name'])
        for case in cases:
            for module in case.get('modules', []) + ([case['module']] if 'module' in case else []):
                fixture_names.add(module['name'])
        need(all(name not in sys.modules for name in fixture_names), 'cold synthetic namespace')
        for index, case in enumerate(cases):
            need(time.process_time() < 5 and time.monotonic() - WALL_BEGIN < 15, 'finite loader case budget')
            event(dict(event='CASE_STARTED', index=index, name=case['name'])); started += 1
            mode, observed = case['mode'], {}
            if mode == 'success':
                specs = tuple(spec(x) for x in frozen['success_modules'])
                loaded = load(specs, loader_counts)
                need(set(loaded) == {x['name'] for x in specs}, 'all fixed sources loaded')
                a, b, c = (loaded[n] for n in ('wsp_loader_a', 'wsp_loader_b', 'wsp_loader_c'))
                need(a.VALUE == case['expected_literal_value'] and a.TARGET_CALLS == 0,
                     'literal source data and uncalled algorithm trap')
                need(c.MARKER_CLASS is b.Marker and b.Marker.__module__ == case['expected_class_module']
                     and b.Marker.field == 7, 'dataclass module registration and exact dependency identity')
                for item in specs:
                    m = loaded[item['name']]
                    need(sys.modules[item['name']] is m and m.__file__ == item['origin']
                         and m.__cached__ is None and m.__spec__ is None, 'pinned source metadata no cache')
                observed = dict(names=list(loaded), target_algorithm_calls=a.TARGET_CALLS,
                                cache_reads=0, exact_dependency_identity=True)
                for name in loaded:
                    del sys.modules[name]
            else:
                if mode in ('bad_pin', 'duplicate', 'collision'):
                    one = spec(case['module'])
                    specs = (one, dict(one)) if mode == 'duplicate' else (one,)
                    if mode == 'bad_pin':
                        specs = (dict(one, sha256='0' * 64),)
                else:
                    specs = tuple(spec(x) for x in case['modules'])
                collision = None
                if mode == 'collision':
                    collision = ModuleType(one['name']); collision.RETAINED = 'original sentinel'
                    sys.modules[one['name']] = collision
                sentinel = ModuleType('wsp_loader_unrelated_sentinel')
                need(sentinel.__name__ not in sys.modules, 'fresh unrelated sentinel')
                sys.modules[sentinel.__name__] = sentinel
                before = dict(loader_counts)
                try:
                    load(specs, loader_counts)
                except Exception as error:
                    expected_type = case.get('expected_error_type', 'ValueError')
                    need(type(error).__name__ == expected_type, 'literal failure type')
                    if 'expected_error' in case:
                        need(str(error) == case['expected_error'], 'literal failure text')
                    observed = dict(error_type=type(error).__name__, error=str(error))
                else:
                    raise AssertionError('loader negative case unexpectedly succeeded')
                need(sys.modules.get(sentinel.__name__) is sentinel, 'unrelated module retained')
                del sys.modules[sentinel.__name__]
                if collision is not None:
                    need(sys.modules.get(one['name']) is collision and collision.RETAINED == 'original sentinel',
                         'preexisting identity and contents unchanged')
                    del sys.modules[one['name']]
                need(all(item['name'] not in sys.modules for item in specs), 'no partial bundle remains')
                if mode != 'execution_failure':
                    need(loader_counts.get('module_exec_intents', 0) == before.get('module_exec_intents', 0),
                         'preflight/compile rejection executes no module')
                else:
                    need(loader_counts.get('failed_modules_removed', 0) - before.get('failed_modules_removed', 0) == 2,
                         'only two newly installed modules cleaned after execution failure')
                observed['all_owned_names_cleaned'] = True
            row = dict(index=index, name=case['name'], passed=True, observed=observed)
            complete.append(row); event(dict(event='CASE_COMPLETED', **row))
        need(started == len(complete) == 6 and not denials, 'six completed with no forbidden cache attempts')
        need(loader_counts == p['expected_loader_counts'], 'all bounded loader operations exactly counted')
        need(bootstrap_counts == p['expected_bootstrap_counts'], 'one directly loaded pinned helper')
        need(all(name not in sys.modules for name in fixture_names), 'all synthetic module identities released')
        need(not any(n.split('.', 1)[0] in forbidden or n.startswith('hepta_') for n in sys.modules),
             'old algorithms and scientific modules still absent')
        for item in p['files']:
            need(Path(item['path']).read_bytes() == originals[item['role']], 'all original loader/fixture bytes read back')
        need(pin(runtime.read_bytes()) == runtime_pin, 'interpreter bytes read back')
        need(resource.getrlimit(resource.RLIMIT_CPU) == (5, 6)
             and resource.getrlimit(resource.RLIMIT_AS) == (268435456, 268435456)
             and resource.getrlimit(resource.RLIMIT_FSIZE) == (1048576, 1048576)
             and resource.getrlimit(resource.RLIMIT_NOFILE) == (64, 64)
             and resource.getrlimit(resource.RLIMIT_CORE) == (0, 0)
             and os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
             'actual ending resource profile unchanged')
        result.update(passed=True, status='VERIFIED_SOURCE_LOADER_SIX_CASES_PASSED',
                      ending_source_interpreter_resource_readback_passed=True)
        code = 0
    except BaseException as error:
        result.update(status='FAILED_WITH_RETAINED_PREFIX', error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
        traceback.print_exc(file=stderr)
    finally:
        events.flush(); stdout.flush(); stderr.flush()
        result.update(exit_code=code, cases_started=started, cases_completed=len(complete), cases=complete,
                      loader_counts=loader_counts, bootstrap_counts=bootstrap_counts, denied_capabilities=denials, old_target_algorithm_calls=0,
                      old_target_module_imports=0, old18_and25_reruns=0, actual_model_or_DP_calls=0,
                      automatic_retry=False, old_failed_execution_status_unchanged=True,
                      process_CPU_seconds_snapshot=time.process_time(), module_CPU_seconds_delta=time.process_time()-CPU_BEGIN,
                      wall_since_module_seconds=time.monotonic()-WALL_BEGIN,
                      maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      cost_source='self process snapshots; not wait4', source_files=p['files'],
                      event_file=pin((output/'CASE_EVENTS.jsonl').read_bytes()))
        rp = write(output/'RESULT.json', result)
        stdout.write(json.dumps(dict(key=KEY, status=result['status'], RESULT=rp, exit_code=code),sort_keys=True)+'\n')
        stdout.flush(); stderr.flush()
        terminal=dict(key=KEY, exit_code=code, passed=result['passed'], RESULT=rp,
                      cases_started=started,cases_completed=len(complete),automatic_retry=False,
                      streams={n:pin((output/n).read_bytes()) for n in ('stdout.log','stderr.log')})
        write(output/'TERMINAL.json',terminal);signal.setitimer(signal.ITIMER_REAL,0)
        sys.stdout,sys.stderr=old_stdout,old_stderr
        old_stdout.write(json.dumps(terminal,sort_keys=True)+'\n');old_stdout.flush()
        events.close();stdout.close();stderr.close()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
