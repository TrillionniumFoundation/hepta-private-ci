"""One bounded engineering qualification of a frozen isolated Core budget patch.

No full LDL, RN64, native image, model, fit, or world generation is performed.
The fixed tests include five direct tiny Core calls and three child Core cases.
"""

from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import unittest

sys.dont_write_bytecode = True


class ResourceStop(KeyboardInterrupt):
    pass


def need(ok, why):
    if not ok:
        raise ValueError(why)


def raw_pin(raw):
    return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def checked(path, expected):
    path = Path(path); before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and path.resolve(strict=True) == path and not before.st_mode & 0o022,
         'ordinary pinned input required: ' + str(path))
    raw = path.read_bytes(); after = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(all(getattr(before, k) == getattr(after, k) for k in fields), 'input changed while read')
    need(raw_pin(raw) == expected, 'input pin differs: ' + str(path))
    return raw


def inventory(root, *, package=False):
    found = {}; base = root / 'hepta' if package else root
    for path in sorted(base.rglob('*')):
        need(not path.is_symlink() and '__pycache__' not in path.parts and path.suffix != '.pyc',
             'source closure changed or bytecode cache appeared')
        if path.is_file():
            found[str(path.relative_to(root))] = raw_pin(path.read_bytes())
    return found


def main():
    need(sys.flags.isolated and sys.flags.no_site and len(sys.argv) == 1, 'exact isolated entry')
    os.umask(0o077)
    here = Path(__file__).resolve().parent
    p_raw = (here / 'ENTRY_PROTOCOL.json').read_bytes(); p = json.loads(p_raw)
    need(p['schema'] == 'hepta.core-budget.engineering-protocol.v1'
         and str(here) == p['remote_directory'], 'frozen entry and owning directory')
    approval_raw = (here / 'ROOT_ENTRY_APPROVAL.json').read_bytes()
    approval = json.loads(approval_raw)
    need(approval.get('approved') is True
         and approval.get('operation_key') == p['operation_key']
         and approval.get('protocol') == raw_pin(p_raw)
         and approval.get('runner') == raw_pin(Path(__file__).read_bytes()), 'exact root entry approval')
    output = here / 'run_q1'; output.mkdir(mode=0o700)
    start, cpu = time.monotonic(), time.process_time()
    result = {'schema': 'hepta.core-budget.engineering-result.v1', 'passed': False,
        'phase': 'preflight', 'operation_key': p['operation_key'], 'protocol': raw_pin(p_raw),
        'root_approval': raw_pin(approval_raw), 'full_ldl_calls': 0, 'RN64_calls': 0,
        'native_hia_calls': 0, 'model_calls': 0, 'fit_steps': 0, 'worlds': 0,
        'Core_calls_executed': None, 'classification': 'engineering_component_qualification'}
    source = Path(p['research_source']); old_source = Path(p['original_source'])
    dep = p['dependencies']; dep_root = Path(dep['root'])
    trace = test_log = None
    tracked, artifacts = {}, {}
    direct_records, batch_records = [], []
    original_controls = {name: value for name, value in os.environ.items()
                         if name.startswith('HEPTA_HIA_')}
    identities_before = None

    def remember(path, expected):
        path = Path(path); raw = checked(path, expected); tracked[str(path)] = expected; return raw

    def write(name, value):
        raw = value if type(value) is bytes else canonical(value) + b'\n'
        need(len(raw) <= 8 << 20, 'bounded engineering output')
        with (output / name).open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        artifacts[name] = raw_pin(raw)
        return artifacts[name]

    def event(value):
        raw = canonical(value) + b'\n'
        need(len(raw) <= 1 << 20, 'bounded event')
        trace.write(raw); trace.flush(); os.fsync(trace.fileno())

    def expire(*_):
        raise ResourceStop('predeclared engineering CPU/wall limit')

    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, expire)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    signal.alarm(60)
    try:
        need(not original_controls, 'no ambient Hepta selector')
        need(sys.executable == p['environment']['executable']
             and sys.version == p['environment']['python'], 'exact original interpreter')
        need(str(Path(sys.executable).resolve(strict=True)) == p['environment']['resolved_executable'],
             'resolved interpreter identity')
        remember(p['environment']['resolved_executable'], p['environment']['python_binary'])
        need(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'Linux x86_64 owner')
        need(sha256(os.environ.get('PATH', '').encode()).hexdigest() == p['environment']['path_sha256'],
             'exact entry PATH identity')
        need(str(Path(shutil.which('ld')).resolve(strict=True)) == p['expected_linker']['path'],
             'original linker route identity')
        need(sha256(Path(p['expected_linker']['path']).read_bytes()).hexdigest()
             == p['expected_linker']['sha256'], 'original linker bytes')
        for name, expected in p['entry_sources'].items(): remember(here/name, expected)
        inputs_raw = remember(here/'INPUTS.json', p['inputs']); inputs = json.loads(inputs_raw)
        for name, expected in inputs['frozen_files'].items(): remember(here/'frozen'/name, expected)
        for name, expected in inputs['original_files'].items(): remember(old_source/name, expected)
        stage_raw = (here/'stage_q1/STAGE_RESULT.json').read_bytes(); stage = json.loads(stage_raw)
        need(approval.get('stage_result') == raw_pin(stage_raw)
             and approval.get('stage_terminal_trusted') is True
             and type(approval.get('stage_job_id')) is str and bool(approval['stage_job_id']),
             'trusted same-stage result bound by external launch approval')
        need(stage.get('passed') is True and stage.get('phase') == 'completed'
             and stage.get('protocol') == raw_pin(p_raw) and stage.get('inputs') == raw_pin(inputs_raw)
             and stage.get('all_inputs_after_match') is True
             and stage.get('research_source') == str(source), 'successful same-source stage')
        expected_source = dict(inputs['original_files']); expected_source.update(inputs['overlay_files'])
        expected_package = {k:v for k,v in expected_source.items() if k.startswith('hepta/')}
        expected_support = {k:v for k,v in expected_source.items() if not k.startswith('hepta/')}
        need(stage.get('research_package') == expected_package
             and stage.get('research_support') == expected_support, 'stage exact overlay inventory')
        for name, expected in expected_source.items(): remember(source/name, expected)
        need(inventory(old_source, package=True) == inputs['original_package'], 'original package inventory')
        need(inventory(source, package=True) == expected_package and len(expected_package) == 311,
             'research package inventory')
        need(inventory(source) == expected_source, 'exact isolated full source inventory')
        dep_raw = remember(dep['inventory'], dep['inventory_identity'])
        dep_inventory = json.loads(dep_raw)
        need(dep_raw == remember(here/'reference/COORDINATOR_SYSTEM_DEPENDENCIES.json', dep['inventory_identity']),
             'same dependency inventory bytes')
        active = {name: {k: dep_inventory['files'][name][k] for k in ('bytes', 'sha256')}
                  for name in dep['active_files']}
        need(len(active) == 121 and inventory(dep_root) == active, 'exact original 121 dependencies')
        for name, expected in active.items(): remember(dep_root/name, expected)
        write('SOURCE_AND_DEPENDENCY_MAP.json', {'original_package': inputs['original_package'],
            'original_support': {k:v for k,v in inputs['original_files'].items() if not k.startswith('hepta/')},
            'research_package': expected_package, 'research_support': expected_support,
            'dependency_files': active, 'stage_result': raw_pin(stage_raw)})
        temporary = output/'tmp'; temporary.mkdir(mode=0o700)
        os.environ['TMPDIR'] = str(temporary)
        import tempfile
        tempfile.tempdir = None
        need(Path(tempfile.gettempdir()) == temporary, 'owned test scratch')
        sys.path[:0] = [str(source), str(dep_root)]
        from hepta.hia_agent_contract import installation_manifest
        identities_before = installation_manifest()
        write('INSTALLATION_BEFORE.json', identities_before)
        spec = importlib.util.spec_from_file_location('frozen_core_budget_tests', here/'frozen/test_core_step_budget.py')
        tests = importlib.util.module_from_spec(spec); spec.loader.exec_module(tests)
        need(Path(tests.HIAAgentService.__module__.replace('.', '/')).parts[0] == 'hepta', 'service namespace')
        from hepta import hia_agent_service
        need(Path(hia_agent_service.__file__).resolve() == source/'hepta/hia_agent_service.py', 'actual overlay service')
        trace = (output/'TRACE.jsonl').open('xb')
        original_direct, original_batch = tests._vm_observation, tests.run_reference_batch

        def observed_direct(*args, **kwargs):
            row = {'kind': 'direct_tiny_core', 'index': len(direct_records),
                   'function': args[1]['function'], 'policy': kwargs.get('core_step_policy')}
            direct_records.append(row); event({**row, 'event': 'intent'})
            try:
                value = original_direct(*args, **kwargs)
                row['result'] = json.loads(canonical(value)); event({**row, 'event': 'complete'})
                return value
            except BaseException as exc:
                row['exception'] = type(exc).__name__; event({**row, 'event': 'exception'}); raise

        def observed_batch(*args, **kwargs):
            row = {'kind': 'reference_child_batch', 'index': len(batch_records),
                   'planned_cases': len(args[1]), 'policy': kwargs.get('core_step_policy')}
            batch_records.append(row); event({**row, 'event': 'intent'})
            try:
                value = original_batch(*args, **kwargs)
                row['result'] = json.loads(canonical(value)); event({**row, 'event': 'complete'})
                return value
            except BaseException as exc:
                row['exception'] = type(exc).__name__; event({**row, 'event': 'exception'}); raise

        tests._vm_observation = observed_direct
        tests.run_reference_batch = observed_batch
        suite = unittest.defaultTestLoader.loadTestsFromModule(tests)
        def case_names(suite):
            for item in suite:
                if isinstance(item, unittest.TestSuite): yield from case_names(item)
                else: yield item.id().rsplit('.', 1)[-1]
        need(sorted(case_names(suite)) == sorted(p['test_methods']), 'exact twelve engineering methods')
        result['phase'] = 'tests'
        test_log = io.StringIO()
        outcome = unittest.TextTestRunner(stream=test_log, verbosity=2, failfast=True).run(suite)
        result['unittest'] = {'tests_run': outcome.testsRun, 'failures': len(outcome.failures),
            'errors': len(outcome.errors), 'skipped': len(outcome.skipped),
            'unexpected_successes': len(outcome.unexpectedSuccesses), 'expected_failures': len(outcome.expectedFailures)}
        need(outcome.wasSuccessful() and outcome.testsRun == 12 and not outcome.skipped
             and not outcome.expectedFailures and not outcome.unexpectedSuccesses, 'complete twelve-method pass')
        need(len(direct_records) == 5 and all('result' in row for row in direct_records), 'five direct tiny calls')
        need(len(batch_records) == 2 and all(row.get('result', {}).get('status') == 'returned'
             and row['result'].get('termination_confirmed') is True for row in batch_records), 'two terminal child batches')
        child_rows = sum(len(row['result']['report']['observations']) for row in batch_records)
        need(child_rows == 3, 'three observed child Core cases')
        result['Core_calls_executed'] = 8
        result['phase'] = 'after'
        for name, expected in tracked.items(): checked(name, expected)
        need(inventory(old_source, package=True) == inputs['original_package'], 'original source after inventory')
        need(inventory(source, package=True) == expected_package, 'research source after inventory')
        need(inventory(source) == expected_source, 'research full source after inventory')
        need(inventory(dep_root) == active, 'dependency closure after inventory')
        need((here/'ENTRY_PROTOCOL.json').read_bytes() == p_raw, 'protocol after')
        need((here/'ROOT_ENTRY_APPROVAL.json').read_bytes() == approval_raw, 'approval after')
        need((here/'stage_q1/STAGE_RESULT.json').read_bytes() == stage_raw, 'stage receipt after')
        need({k:v for k,v in os.environ.items() if k.startswith('HEPTA_HIA_')} == original_controls,
             'ambient controls after')
        after = installation_manifest(); need(after == identities_before, 'installation after identity')
        write('INSTALLATION_AFTER.json', after)
        module_paths = {}
        for name, module in sorted(sys.modules.items()):
            if name == 'hepta' or name.startswith('hepta.'):
                path = getattr(module, '__file__', None)
                if path is not None:
                    resolved = Path(path).resolve(strict=True)
                    need(resolved.is_relative_to(source/'hepta'), 'loaded Hepta source outside research package')
                    module_paths[name] = str(resolved)
        write('LOADED_HEPTA_MODULES.json', module_paths)
        result.update(passed=True, phase='completed', all_inputs_after_match=True,
                      installation_identities=after, rechecked_file_count=len(tracked))
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        if trace is not None: trace.close()
        if test_log is not None: write('unittest.txt', test_log.getvalue().encode())
        write('CALL_RECORDS.json', {'direct': direct_records, 'child_batches': batch_records,
            'counts_on_failure_are_only_observed_prefix': not result['passed']})
        result['observed_direct_attempts'] = len(direct_records)
        result['observed_child_batch_attempts'] = len(batch_records)
        result['runtime'] = {'executable': sys.executable, 'python': sys.version,
                            'isolated': sys.flags.isolated, 'no_site': sys.flags.no_site}
        result['limits'] = {'AS': list(resource.getrlimit(resource.RLIMIT_AS)),
                            'CPU': list(resource.getrlimit(resource.RLIMIT_CPU))}
        result['process_cpu_seconds'] = time.process_time() - cpu
        result['wall_seconds'] = time.monotonic() - start
        result['max_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['artifacts_written_before_result'] = artifacts.copy()
        result_identity = write('RESULT.json', result)
    print(json.dumps({'passed': result['passed'], 'result': str(output/'RESULT.json'),
                      'identity': result_identity, 'Core_calls_executed': result['Core_calls_executed']}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
