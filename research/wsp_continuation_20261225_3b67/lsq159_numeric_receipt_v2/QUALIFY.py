"""One bounded generation-format qualification. No native or numeric solve."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def need(value, message):
    if not value:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode() + b'\n'


def write(path, value):
    raw = value if type(value) is bytes else encode(value)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def alarm(_sig, _frame):
    raise TimeoutError('frozen wall alarm')


def main():
    start_wall, start_cpu = time.monotonic(), time.process_time()
    need(len(sys.argv) == 2, 'exact protocol SHA argument required')
    protocol_raw = (ROOT / 'PROTOCOL.json').read_bytes()
    need(pin(protocol_raw)['sha256'] == sys.argv[1], 'protocol byte identity')
    p = json.loads(protocol_raw)
    need(p['status'] == 'frozen_prepare_only', 'frozen protocol required')
    limit = p['resources']
    resource.setrlimit(resource.RLIMIT_AS, (limit['address_space_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limit['CPU_seconds']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit['file_bytes'],) * 2)
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(limit['alarm_seconds'])
    output = ROOT / p['output_directory']
    output.mkdir(mode=0o700, exist_ok=False)
    result = {'schema': 'hepta.lsq159-generation-contract-qualification.v2',
              'passed': False, 'phase': 'source_binding', 'operation_key': p['operation_key'],
              'fixture_scope': 'artificial record-format fixtures only',
              'Core_calls': 0, 'native_calls': 0, 'model_calls': 0,
              'SPD_calls': 0, 'residual_calculations': 0, 'TEST_reads': 0,
              'new_training': 0, 'record_normalization': False,
              'limits': {'AS': list(resource.getrlimit(resource.RLIMIT_AS)),
                         'CPU': list(resource.getrlimit(resource.RLIMIT_CPU)),
                         'FSIZE': list(resource.getrlimit(resource.RLIMIT_FSIZE))}}
    modules, before, raw_sources = {}, {}, {}
    approval_raw = None
    try:
        for name, expected in p['inputs'].items():
            raw = (ROOT / name).read_bytes()
            need(pin(raw) == expected, 'input pin: ' + name)
            before[name] = expected
            raw_sources[name] = raw
        approval_raw = (ROOT / 'ROOT_ENTRY_APPROVAL.json').read_bytes()
        approval = json.loads(approval_raw)
        need(approval['approved'] is True and approval['operation_key'] == p['operation_key']
             and approval['protocol'] == pin(protocol_raw)
             and approval['source'] == pin(raw_sources['QUALIFY.py']), 'root entry approval')
        need(sys.version.split()[0] == p['python_version'], 'Python version')
        need(pin(Path(sys.executable).read_bytes()) == p['python_executable'], 'Python executable')
        write(output / 'INPUTS_BEFORE.json', before)
        result['phase'] = 'contract_fixtures'
        for name, filename in (('numeric_receipt', 'numeric_receipt.py'),
                               ('fixture_generation', 'fixture_generation.py'),
                               ('test_generation_contract', 'test_generation_contract.py')):
            need(name not in sys.modules, 'module already loaded: ' + name)
            module = types.ModuleType(name)
            module.__file__ = str(ROOT / filename)
            sys.modules[name] = module
            modules[name] = module
            exec(compile(raw_sources[filename], module.__file__, 'exec'), module.__dict__)
        suite = unittest.defaultTestLoader.loadTestsFromModule(modules['test_generation_contract'])
        need(suite.countTestCases() == 6, 'method count')
        log = io.StringIO()
        outcome = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
        write(output / 'unittest.txt', log.getvalue().encode())
        reviews = modules['fixture_generation'].REVIEWS
        write(output / 'REVIEWS.json', reviews)
        statuses = {}
        for row in reviews:
            need(row['completed'] is True, 'incomplete review')
            statuses[row['status']] = statuses.get(row['status'], 0) + 1
            need('SPD_certificate' not in row['result'], 'unexpected numeric solve')
        result.update(test_methods=outcome.testsRun, review_calls=len(reviews), statuses=statuses,
                      unittest_success=outcome.wasSuccessful())
        need(outcome.wasSuccessful() and outcome.testsRun == 6 and len(reviews) == 22
             and statuses == {'NUMERIC_REFUSED': 2, 'NOT_EVALUATED': 20}, 'full frozen menu')
        result['phase'] = 'after_binding'
        after = {name: pin((ROOT / name).read_bytes()) for name in before}
        need(after == before and (ROOT / 'PROTOCOL.json').read_bytes() == protocol_raw
             and (ROOT / 'ROOT_ENTRY_APPROVAL.json').read_bytes() == approval_raw,
             'after source/control binding')
        write(output / 'INPUTS_AFTER.json', after)
        result.update(passed=True, phase='complete', all_inputs_after_match=True)
    except BaseException as error:
        result.update(passed=False, phase='failed', error_type=type(error).__name__, error=str(error))
        if 'fixture_generation' in modules:
            reviews = modules['fixture_generation'].REVIEWS
            result['recorded_review_prefix'] = len(reviews)
            if not (output / 'REVIEWS.json').exists():
                write(output / 'REVIEWS.json', reviews)
    finally:
        signal.alarm(0)
        result.update(wall_seconds=time.monotonic()-start_wall,
                      CPU_seconds=time.process_time()-start_cpu,
                      maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write(output / 'RESULT.json', result)
    print(encode({'passed': result['passed'], 'phase': result['phase'],
                  'result': pin((output / 'RESULT.json').read_bytes())}).decode(), end='')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
