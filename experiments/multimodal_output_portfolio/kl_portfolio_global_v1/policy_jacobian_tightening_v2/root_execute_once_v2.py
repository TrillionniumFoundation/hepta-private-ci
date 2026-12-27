#!/usr/bin/env python3
"""Root's single bounded execution of the reviewed interval tightening source."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

BASE = Path('/workspace/scratch/29c21622cfa1')
PACKAGE = BASE / 'runtime_hia_kl_jacobian_tightening_saved_v2'
ROOT = BASE / 'root_kl_jacobian_actual_v2'
TEMPLATE = PACKAGE / 'REQUEST.template.json'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, raw):
    with (ROOT / name).open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if (ROOT / name).read_bytes() != raw:
        raise IOError('Full outer readback')
    return pin(raw)


def main():
    request_raw = TEMPLATE.read_bytes()
    request = json.loads(request_raw)
    source_path = PACKAGE / request['source']['path']
    expected = {k: request['source'][k] for k in ('bytes', 'sha256')}
    manifest_expected = {k: request['source_manifest'][k] for k in ('bytes', 'sha256')}
    if pin(source_path.read_bytes()) != expected or pin((PACKAGE / 'SOURCE_MANIFEST.json').read_bytes()) != manifest_expected:
        raise ValueError('Reviewed source closure changed')
    if request['timeout_seconds'] != 45 or request['auto_retry'] is not False:
        raise ValueError('Frozen execution bounds')
    ROOT.mkdir(exist_ok=False)
    save('REQUEST.template.original.json', request_raw)
    save('ROOT_REQUEST.json', (json.dumps({'reviewed_entire_source': True,
         'source': expected, 'source_manifest': manifest_expected, 'argv': request['argv'],
         'timeout_seconds': 45, 'single_execution': True, 'new_scientific_calls': 0}, sort_keys=True) + '\n').encode())
    started = time.monotonic()
    timed_out = False
    try:
        process = subprocess.run(request['argv'], cwd=request['cwd'], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45, check=False)
        stdout, stderr, code = process.stdout, process.stderr, process.returncode
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, code = exc.stdout or b'', exc.stderr or b'', None
        timed_out = True
    normal = {'exit_code': code, 'timed_out': timed_out, 'wall_seconds': time.monotonic() - started,
              'stdout': save('stdout.original', stdout), 'stderr': save('stderr.original', stderr),
              'source_before_after_equal': pin(source_path.read_bytes()) == expected,
              'source_manifest_before_after_equal': pin((PACKAGE / 'SOURCE_MANIFEST.json').read_bytes()) == manifest_expected,
              'source': expected}
    save('PROCESS.original.json', (json.dumps(normal, sort_keys=True) + '\n').encode())
    out = Path(request['argv'][request['argv'].index('--output') + 1])
    if not (out / 'RESULT.json').exists() or not (out / 'FILE_MANIFEST.json').exists():
        save('ROOT_ADMISSION.json', (json.dumps({'passed': False, 'process': normal,
             'reason': 'Incomplete actual outputs retained; no retry'}, sort_keys=True) + '\n').encode())
        print(json.dumps({'passed': False, 'normal': normal}, sort_keys=True))
        return 1
    result_raw, manifest_raw = (out / 'RESULT.json').read_bytes(), (out / 'FILE_MANIFEST.json').read_bytes()
    result, manifest = json.loads(result_raw), json.loads(manifest_raw)
    checked, seen = [], set()
    for item in manifest['members']:
        rel = Path(item['path'])
        if rel.is_absolute() or '..' in rel.parts or item['path'] in seen:
            raise ValueError('Output manifest namespace')
        seen.add(item['path'])
        actual = pin((out / rel).read_bytes())
        if actual != {k: item[k] for k in ('bytes', 'sha256')}:
            raise ValueError('Output member identity: ' + item['path'])
        checked.append({'path': item['path'], **actual})
    count = result['counts']
    all_checks = json.loads((out / 'CHECKS.json').read_bytes())
    after = json.loads((out / 'SOURCE_AFTER.json').read_bytes())
    expected_counts = request['success_expected']
    passed = (code == 0 and not timed_out and stderr == b'' and normal['source_before_after_equal']
              and normal['source_manifest_before_after_equal'] and result['passed'] is True
              and result['error'] is None and result['finalization_errors'] == [] and after['equal'] is True
              and all(count[k] == v for k, v in expected_counts.items() if k in count)
              and result['ordinary_saved_arithmetic_checks'] == len(all_checks) == 1173
              and all(item['passed'] is True for item in all_checks)
              and len(checked) + 1 == len(list(out.iterdir())) == 90
              and result['candidate_imports'] == result['new_exp_log_calls'] == result['optimizer_calls']
              == result['FD_model_native_calls'] == result['new_scientific_cases'] == result['remote_or_Git_calls'] == 0)
    admission = {'passed': passed, 'process': normal, 'result': pin(result_raw),
                 'manifest': pin(manifest_raw), 'fully_read_members': checked, 'counts': count,
                 'ordinary_saved_arithmetic_checks': len(all_checks), 'new_scientific_calls': 0}
    save('ROOT_ADMISSION.json', (json.dumps(admission, sort_keys=True, indent=2) + '\n').encode())
    print(json.dumps({'passed': passed, 'normal': normal, 'result': result,
                      'fully_read_members': len(checked)}, sort_keys=True))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
