"""Independently inspect every pinned blob for bounded architecture symbol hits."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path('/tmp/hepta-cell-continuation-1d6dbe589671')
AUDIT = ROOT / 'main_full_audit'
OUT = ROOT / 'main_architecture_followup'
TARGETS = ('NeuronOwner', 'CellUpdatePort', 'SharedEncoderDriver',
           'propose_cell_update', 'CellRoleV1', 'Hnmf')


def main():
    start = time.perf_counter()
    rows = json.loads((AUDIT / 'census-v1/FILES.json').read_text())
    env = os.environ.copy()
    env['GIT_NO_LAZY_FETCH'] = '1'
    argv = ['git', '--git-dir=' + str(AUDIT / 'git'), 'cat-file', '--batch']
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, env=env)
    cached, matches, byte_count = {}, [], 0
    for row in rows:
        blob = row['git_blob']
        if blob not in cached:
            proc.stdin.write((blob + '\n').encode())
            proc.stdin.flush()
            header = proc.stdout.readline().decode().strip().split()
            if len(header) != 3 or header[:2] != [blob, 'blob']:
                raise RuntimeError('missing pinned blob: ' + blob)
            data = proc.stdout.read(int(header[2]))
            assert proc.stdout.read(1) == b'\n'
            assert hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == blob
            hits = []
            if any(target.encode() in data for target in TARGETS):
                for number, line in enumerate(data.splitlines(), 1):
                    names = [target for target in TARGETS if target.encode() in line]
                    if names:
                        hits.append({'line': number, 'targets': names,
                                     'text': line.decode('utf8', errors='replace')[:500]})
            cached[blob] = (len(data), hashlib.sha256(data).hexdigest(), hits)
        size, sha256, hits = cached[blob]
        assert (size, sha256) == (row['bytes'], row['sha256']), row['path']
        byte_count += size
        if hits:
            matches.append({'path': row['path'], 'git_blob': blob, 'sha256': sha256,
                            'utf8': row['utf8'], 'hits': hits})
    proc.stdin.close()
    assert proc.wait() == 0, proc.stderr.read().decode()
    result = {'head': '9b849ab60cb26677831b3fcac409317093e9585e',
              'tracked_blobs_verified': len(rows), 'unique_blobs_verified': len(cached),
              'total_tracked_bytes': byte_count, 'targets': TARGETS,
              'matched_files': len(matches), 'wall_seconds': time.perf_counter() - start,
              'scope': 'whole-blob literal search; no macro expansion, compilation or runtime execution',
              'scanner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'files': matches}
    (OUT / 'RAW_SYMBOL_MATCHES.json').write_text(json.dumps(result, indent=2) + '\n')
    counts = {name: sum(any(name in hit['targets'] for hit in row['hits']) for row in matches)
              for name in TARGETS}
    print(json.dumps({key: value for key, value in result.items() if key != 'files'}, indent=2))
    print(json.dumps({'file_counts': counts}, indent=2))


if __name__ == '__main__':
    main()
