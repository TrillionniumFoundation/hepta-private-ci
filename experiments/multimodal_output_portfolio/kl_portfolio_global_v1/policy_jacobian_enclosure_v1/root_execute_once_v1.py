#!/usr/bin/env python3
"""Root's sole bounded execution of the reviewed saved-data Jacobian reader."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

BASE = Path('/workspace/scratch/29c21622cfa1')
ROOT = BASE / 'root_kl_jacobian_actual_v1'
TEMPLATE = BASE / 'runtime_hia_kl_jacobian_saved_enclosure_v1/REQUEST.template.json'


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
        raise IOError('Full outer original readback')
    return pin(raw)


def main():
    request_raw = TEMPLATE.read_bytes()
    request = json.loads(request_raw)
    source_path = Path(request['source']['path'])
    expected = {k: request['source'][k] for k in ('bytes', 'sha256')}
    if pin(source_path.read_bytes()) != expected:
        raise ValueError('Reviewed reader source changed')
    if request['timeout_seconds'] != 45 or request['auto_retry'] is not False:
        raise ValueError('Frozen execution bounds')
    ROOT.mkdir(exist_ok=False)
    save('REQUEST.template.original.json', request_raw)
    save('ROOT_REQUEST.json', (json.dumps({'reviewed_entire_source': True,
         'source': expected, 'argv': request['argv'], 'timeout_seconds': 45,
         'single_execution': True, 'new_scientific_calls': 0}, sort_keys=True) + '\n').encode())
    started = time.monotonic()
    timed_out = False
    try:
        process = subprocess.run(request['argv'], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 timeout=45, check=False)
        stdout, stderr, code = process.stdout, process.stderr, process.returncode
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, code = exc.stdout or b'', exc.stderr or b'', None
        timed_out = True
    normal = {'exit_code': code, 'timed_out': timed_out,
              'wall_seconds': time.monotonic() - started,
              'stdout': save('stdout.original', stdout),
              'stderr': save('stderr.original', stderr),
              'source_before_after_equal': pin(source_path.read_bytes()) == expected,
              'source': expected}
    save('PROCESS.original.json', (json.dumps(normal, sort_keys=True) + '\n').encode())
    out = Path(request['argv'][request['argv'].index('--output') + 1])
    result_raw = (out / 'RESULT.json').read_bytes()
    manifest_raw = (out / 'FILE_MANIFEST.json').read_bytes()
    result, manifest = json.loads(result_raw), json.loads(manifest_raw)
    checked = []
    for item in manifest['members']:
        actual = pin((out / item['path']).read_bytes())
        if actual != {k: item[k] for k in ('bytes', 'sha256')}:
            raise ValueError('Output member identity: ' + item['path'])
        checked.append({'path': item['path'], **actual})
    passed = (code == 0 and not timed_out and stderr == b''
              and normal['source_before_after_equal'] and result['passed'] is True
              and result['error'] is None and result['finalization_errors'] == []
              and result['case_analysis_requests'] == result['case_analysis_returns']
              == result['durably_retained_case_returns'] == 5
              and result['ordinary_containment_checks'] == 152
              and result['candidate_imports'] == result['new_exp_log_calls']
              == result['optimizer_calls'] == result['FD_model_native_calls']
              == result['new_scientific_cases'] == 0)
    admission = {'passed': passed, 'process': normal, 'result': pin(result_raw),
                 'manifest': pin(manifest_raw), 'fully_read_members': checked,
                 'new_scientific_calls': 0}
    save('ROOT_ADMISSION.json', (json.dumps(admission, sort_keys=True, indent=2) + '\n').encode())
    print(json.dumps({'passed': passed, 'normal': normal, 'result': result,
                      'fully_read_members': len(checked)}, sort_keys=True))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
