"""Run one pre-bound HeptaRuntime request; reconcile its original identity only.

Executed on the configured Linux operator host. Study payload and account are
provided in one immutable JSON file. This controller does no scientific work.
"""
import base64
import gzip
import hashlib
import json
import pathlib
import subprocess
import sys
import time


def run(spec):
    request = spec['request_id']
    root = pathlib.Path(spec['operator_directory'])
    root.mkdir(parents=True, exist_ok=True)
    raw = gzip.decompress(base64.b64decode(spec['payload_gzip_base64']))
    assert hashlib.sha256(raw).hexdigest() == spec['source_sha256']
    source = root / 'selection.py'
    if source.exists():
        assert source.read_bytes() == raw
    else:
        source.write_bytes(raw)
    immutable = root / 'request.json'
    record = {k: v for k, v in spec.items() if k != 'payload_gzip_base64'}
    if immutable.exists():
        assert json.loads(immutable.read_text()) == record
    else:
        immutable.write_text(json.dumps(record, sort_keys=True, indent=2) + '\n')
    index = 0

    def step(phase, *extra):
        nonlocal index
        index += 1
        prefix = root / f'{index:03d}-{phase}'
        command = ['hepta-compute', phase, '--request-id', request, *extra]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired:
            print(json.dumps({'request_id': request, 'phase': phase,
                              'controller_timeout': True, 'reconcile_original_request': True}), flush=True)
            return None
        prefix.with_suffix('.stdout').write_text(result.stdout)
        prefix.with_suffix('.stderr').write_text(result.stderr)
        try:
            obj = json.loads(result.stdout)
        except json.JSONDecodeError:
            print(json.dumps({'phase': phase, 'request_id': request,
                              'returncode': result.returncode, 'parse_error': True}), flush=True)
            return None
        prefix.with_suffix('.json').write_text(json.dumps(obj, sort_keys=True) + '\n')
        q = obj.get('result', obj.get('error', {}).get('details', {}).get('job', {}))
        report = {'phase': phase, 'ok': obj.get('ok'), 'code': obj.get('error', {}).get('code'),
                  'request_id': request, 'returncode': result.returncode}
        report.update({k: q.get(k) for k in ['state', 'provider', 'provider_request_id',
                                           'outcome', 'last_error', 'outputs'] if k in q})
        print(json.dumps(report), flush=True)
        return q

    q = step('plan', '--provider', 'colab', '--account', spec['account'],
             '--accelerator', 'cpu', '--timeout', str(spec['timeout_seconds']),
             '--source', str(source), '--artifact', spec['artifact'])
    if q and q.get('state') == 'PLANNED':
        q = step('execute')
    for _ in range(90):
        if not q:
            break
        state = q.get('state')
        if state in ('REMOTE_TERMINAL', 'RELEASE_PENDING'):
            q = step('collect')
            continue
        if state in ('COLLECTED', 'REJECTED', 'CLEANED_NOT_EXECUTED',
                     'RECONCILIATION_REQUIRED', 'FAILED'):
            break
        time.sleep(10)
        q = step('inspect')
    # Failed computations can still contain a valid partial checkpoint.
    if q and q.get('outputs', {}).get('directory'):
        file = pathlib.Path(q['outputs']['directory']) / 'artifacts' / spec['artifact']
        if file.is_file():
            raw = file.read_bytes()
            result = json.loads(raw)
            (root / spec['artifact']).write_bytes(raw)
            (root / (spec['artifact'] + '.gz')).write_bytes(gzip.compress(raw, mtime=0))
            print(json.dumps({'request_id': request, 'artifact_sha256': hashlib.sha256(raw).hexdigest(),
                              'artifact_bytes': len(raw), 'saved': str(root / spec['artifact']),
                              'complete': result.get('complete'),
                              'elapsed_seconds': result.get('elapsed_seconds'),
                              'numpy': result.get('numpy')}), flush=True)


if __name__ == '__main__':
    run(json.loads(pathlib.Path(sys.argv[1]).read_text()))
