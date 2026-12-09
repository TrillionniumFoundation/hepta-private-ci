"""Run the frozen exact attribution qualification into a new output directory."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_new(path, value):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write('\n')


def exact_expected(value):
    if isinstance(value, str):
        return Fraction(value)
    if isinstance(value, list):
        return [exact_expected(v) for v in value]
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    manifest_path = HERE / 'FROZEN_MANIFEST.json'
    manifest = json.loads(manifest_path.read_bytes())
    if manifest['schema'] != 'hepta.function-space-qualification-freeze.v1':
        raise ValueError('MANIFEST_SCHEMA')
    for filename, expected in manifest['file_sha256'].items():
        if Path(filename).name != filename or digest(HERE/filename) != expected:
            raise ValueError('FROZEN_INPUT_MISMATCH: ' + filename)
    # Import the implementation only after its declared bytes are checked.
    import function_guard
    fixtures = json.loads((HERE/'fixtures.json').read_bytes())
    protocol = json.loads((HERE/'PROTOCOL.json').read_bytes())
    output = args.output.resolve()
    output.mkdir(parents=False, exist_ok=False)
    metadata = {
        'started_at_utc': datetime.now(timezone.utc).isoformat(),
        'manifest_sha256': digest(manifest_path),
        'protocol_sha256': digest(HERE/'PROTOCOL.json'),
        'system': platform.system(), 'python': platform.python_version(),
        'execution_scope': 'exact rational finite synthetic qualification on the current Linux workspace CPU',
        'gpu_used': False, 'mac_used': False, 'real_user_or_model_training_experiment': False,
        'production_gate': False, 'settlement_authorized': False,
    }
    save_new(output/'RUN_START.json', metadata)
    try:
        if platform.system() != 'Linux':
            raise ValueError('THIS_PROFILE_REQUIRES_LINUX')
        check = subprocess.run([sys.executable, '-m', 'unittest', '-v', 'test_function_guard'],
                               cwd=HERE, capture_output=True, text=True, check=False)
        with (output/'TEST_LOG.txt').open('x', encoding='utf-8') as handle:
            handle.write(check.stdout + check.stderr)
        if check.returncode:
            raise ValueError('UNIT_TEST_FAILURE')
        results = []
        for case in fixtures['cases']:
            result = function_guard.attribution_guard(case)
            for field, expected in case['expected'].items():
                expected = expected if field == 'decision' else exact_expected(expected)
                if result.get(field) != expected:
                    raise ValueError('ANALYTIC_EXPECTATION_MISMATCH: ' + case['name'] + '/' + field)
            results.append(result)
        if len(results) != protocol['case_count']:
            raise ValueError('CASE_COUNT_MISMATCH')
        metadata.update(
            completed_at_utc=datetime.now(timezone.utc).isoformat(),
            status='EXACT_FINITE_QUALIFICATION_PASSED', case_count=len(results),
            test_process_exit_code=check.returncode,
            cases=function_guard.encode(results),
            intentional_limits=protocol['intentional_limits'],
        )
        save_new(output/'RESULT.json', metadata)
        for result in results:
            print(result['case'], result['decision'],
                  'raw_gain=' + str(result.get('raw_parameter_ridge_gain', 'NA')),
                  'function_gain=' + str(result.get('function_ridge_gain', 'NA')))
        print('RESULT:', output/'RESULT.json')
    except Exception as error:
        save_new(output/'FAILED.json', {'error_type': type(error).__name__, 'error': str(error),
                                       'completed_at_utc': datetime.now(timezone.utc).isoformat()})
        raise


if __name__ == '__main__':
    main()
