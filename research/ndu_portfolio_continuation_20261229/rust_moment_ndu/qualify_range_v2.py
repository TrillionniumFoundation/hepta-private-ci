"""Frozen broader-range cases, retaining the original independent scalar oracle."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import traceback


PROFILES = [
    [.5, .4, .15, .3, 2., .55], [.25, .8, .1, .3, 2., 1.4],
    [1., .35, .1, .4, 2., .54], [2., .15, .05, .25, 2., .22],
    [.5, .4, .15, .5, 2., .55], [.5, .4, .15, .3, .5, .17],
    [1., .8, .1, .25, 4., 2.84], [.1, .5, .2, 1000., 1e-4, 4.5e-5],
]
ORACLE_SHA = '2594f718b3989cb91446ee622e22ebfd8d87809055fa4f0893e1cffba84d7f35'
OLD_PROBE_SHA = 'a81bc77c1f72c05ac01591b032dd6b6ea0601515b05d78b74f9626d2285365e6'


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def main(args):
    args.output.mkdir(parents=True, exist_ok=False)
    phase = 'source_identity'
    old_records = []
    try:
        oracle = Path(__file__).with_name('qualify.py')
        assert sha256_file(oracle) == ORACLE_SHA
        assert sha256_file(args.baseline_probe) == OLD_PROBE_SHA
        spec = importlib.util.spec_from_file_location('frozen_scalar_ndu_oracle', oracle)
        scalar = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scalar)
        scalar.PROFILES = PROFILES
        for index, profile in enumerate(PROFILES):
            phase = f'old_admission_{index}'
            request = ' '.join([str(index)]+[repr(value) for value in profile]+['0.0', '1:0.0'])+'\n'
            child = subprocess.run([str(args.baseline_probe.resolve())], input=request,
                                   capture_output=True, text=True, check=False, timeout=2)
            old_records.append(dict(profile_id=index, parameters=profile, input=request,
                                    exit_code=child.returncode, stdout=child.stdout, stderr=child.stderr,
                                    rejected=child.returncode != 0 and 'InvalidProfile' in child.stderr))
            save(args.output/'OLD_PROFILE_ADMISSION.json', old_records)
        phase = 'new_scalar_qualification'
        numerical = scalar.qualify(args.probe.resolve(), args.output)
        result = dict(passed=bool(numerical['passed'] and all(row['rejected'] for row in old_records)),
                      schema='hepta.moment-ndu-range-v2-qualification.v1',
                      old_profiles=len(old_records), old_profiles_rejected=sum(row['rejected'] for row in old_records),
                      retained_old_probe_sha256=OLD_PROBE_SHA, scalar_oracle_sha256=ORACLE_SHA,
                      scalar_result_sha256=sha256_file(args.output/'QUALIFICATION.json'),
                      numerical={key: value for key, value in numerical.items()
                                 if key not in ('base_results', 'derivative_results')},
                      training_steps=0, all_roundoff_error_bound=None)
    except Exception as error:
        if isinstance(error, subprocess.TimeoutExpired):
            for name, value in [('FAILED_PROCESS_STDOUT.txt', error.stdout), ('FAILED_PROCESS_STDERR.txt', error.stderr)]:
                (args.output/name).write_bytes(value if isinstance(value, bytes) else (value or '').encode())
        (args.output/'EXCEPTION.txt').write_text(traceback.format_exc())
        result = dict(passed=False, stage=phase, error_type=type(error).__name__,
                      error_message=str(error), completed_old_records=len(old_records))
    save(args.output/'RANGE_QUALIFICATION.json', result)
    print(json.dumps(result))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--probe', type=Path, required=True)
    parser.add_argument('--baseline-probe', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parsed = parser.parse_args()
    raise SystemExit(0 if main(parsed)['passed'] else 1)
