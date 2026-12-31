"""Fetch twelve pinned public source files; never import or execute them."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--identities', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    report = json.loads(Path(args.identities).read_text())
    sources = report['sources']
    if len(sources) != 12 or len({row['path'] for row in sources}) != 12:
        raise ValueError('Twelve distinct frozen source identities are required')
    files = []
    for row in sources:
        path = PurePosixPath(row['path'])
        ref = row['read_ref']
        if path.is_absolute() or '..' in path.parts or '\\' in row['path']:
            raise ValueError('Invalid frozen source path')
        if not re.fullmatch(r'[0-9a-f]{40}', ref):
            raise ValueError('An immutable commit is required')
        if not 0 < row['bytes'] <= 65536:
            raise ValueError('Frozen source exceeds the file admission bound')
        url = 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/' + ref + '/' + str(path)
        request = urllib.request.Request(url, headers={'User-Agent': 'hepta-r8-readonly-source-check'})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read(row['bytes'] + 1)
        blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
        if (len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']
                or blob != row['git_blob']):
            raise ValueError('Source identity differs: ' + row['path'])
        files.append({
            'path': row['path'], 'source_commit': ref, 'content': data.decode('utf-8'),
            'expected_bytes': row['bytes'], 'expected_sha256': row['sha256'], 'git_sha': blob,
        })
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as handle:
        json.dump({'schema': 'hepta.r8.reconstructed-source-readback.v1', 'files': files},
                  handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    print(json.dumps({'files': len(files), 'bytes': sum(row['expected_bytes'] for row in files),
                      'source_code_executed': False, 'output': str(output)}))


if __name__ == '__main__':
    main()
