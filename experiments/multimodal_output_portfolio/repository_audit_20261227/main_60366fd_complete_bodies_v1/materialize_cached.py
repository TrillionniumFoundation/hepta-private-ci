"""Read fixed, already fetched Git blobs and retain complete hash-checked bodies."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import subprocess
import time

BASE = Path('/workspace/scratch/29c21622cfa1')
ROOT = BASE / 'root_main_60366_complete_bodies_v1'
REPO = BASE / 'hepta-private-ci'
DELTA = BASE / 'runtime_hia_latest_main_delta_v1/FINAL_TREE_DELTA_VERIFICATION.json'
rows = json.loads(DELTA.read_text())['complete_changed_paths']
assert len(rows) == 412
unique = dict.fromkeys(row['new']['sha'] for row in rows)
request = {
    'schema': 'hepta.fixed-git-complete-body-readback.v1',
    'fixed_commit': '60366fd8c451991e185c54c8b2bdc4eb9c125439',
    'path_count': len(rows),
    'unique_blob_count': len(unique),
    'argv': ['git', '--no-replace-objects', 'cat-file', '--batch'],
    'network_requested': False,
    'candidate_execution': 0,
    'source': str(DELTA),
    'source_sha256': hashlib.sha256(DELTA.read_bytes()).hexdigest(),
}
with (ROOT / 'COMPLETE_READ_REQUEST.json').open('x') as out:
    json.dump(request, out, indent=2, sort_keys=True)
    out.write('\n')
start = time.monotonic()
env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_NO_LAZY_FETCH='1')
status = {}
try:
    with (ROOT / 'CAT_FILE_STREAM.complete.original').open('xb') as out, \
            (ROOT / 'STDERR.complete.original').open('xb') as err:
        result = subprocess.run(request['argv'], cwd=REPO, env=env,
            input=''.join(sha+'\n' for sha in unique).encode('ascii'),
            stdout=out, stderr=err, timeout=60, check=False)
    status['returncode'] = result.returncode
    if result.returncode:
        raise RuntimeError('cat-file failed; complete streams retained')
    contents = {}
    with (ROOT / 'CAT_FILE_STREAM.complete.original').open('rb') as inp:
        for expected_sha in unique:
            header = inp.readline().decode('ascii').rstrip('\n').split(' ')
            if len(header) != 3 or header[0] != expected_sha or header[1] != 'blob':
                raise ValueError(f'Unexpected blob header: {header!r}')
            size = int(header[2])
            body = inp.read(size)
            if len(body) != size or inp.read(1) != b'\n':
                raise ValueError('Incomplete Git blob frame')
            actual_sha = hashlib.sha1(b'blob '+str(size).encode()+b'\0'+body).hexdigest()
            if actual_sha != expected_sha:
                raise ValueError('Git blob identity mismatch')
            contents[expected_sha] = body
        if inp.read(1):
            raise ValueError('Unexpected trailing bytes')
    records = []
    for row in rows:
        rel = PurePosixPath(row['path'])
        if rel.is_absolute() or '..' in rel.parts or row['new']['type'] != 'blob':
            raise ValueError('Unsafe or non-blob path')
        body = contents[row['new']['sha']]
        if len(body) != row['new']['size']:
            raise ValueError('Tree size disagrees with blob body')
        dest = ROOT / 'files' / str(rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as out:
            out.write(body)
        reread = dest.read_bytes()
        if reread != body:
            raise ValueError('Local readback mismatch')
        records.append({'path': str(rel), 'bytes': len(body),
            'sha256': hashlib.sha256(body).hexdigest(), 'git_blob_sha1': row['new']['sha'],
            'mode': row['new']['mode'], 'change': row['status'],
            'complete_body_retained': True, 'semantic_audit_claim': False})
    index = {**request, 'all_bodies_verified': True, 'members': records,
        'total_path_bytes': sum(x['bytes'] for x in records),
        'total_unique_bytes': sum(map(len, contents.values())),
        'stream_bytes': (ROOT / 'CAT_FILE_STREAM.complete.original').stat().st_size,
        'stream_sha256': hashlib.sha256((ROOT / 'CAT_FILE_STREAM.complete.original').read_bytes()).hexdigest(),
        'prior_timeout_retained': True}
    with (ROOT / 'COMPLETE_BODY_INDEX.json').open('x') as out:
        json.dump(index, out, indent=2, sort_keys=True)
        out.write('\n')
    status.update({'passed': True, 'path_count': len(records),
        'unique_blob_count': len(contents), 'total_path_bytes': index['total_path_bytes']})
except BaseException as exc:
    status.update({'passed': False, 'error': type(exc).__name__, 'message': str(exc)})
    raise
finally:
    status['wall_seconds'] = time.monotonic()-start
    with (ROOT / 'COMPLETE_READ_STATUS.json').open('x') as out:
        json.dump(status, out, indent=2, sort_keys=True)
        out.write('\n')
    print(json.dumps(status, sort_keys=True))
