"""Retain and verify an original version-pinned H binary read response."""
import base64
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path('/tmp/hepta-checkpoint-export-29c21622-v2')
PIN = {
    'path': '/home/qian-qi/work/ndu-modal4-prospective-bridge-source-29c21622-20261226-v2/root_checkpoint_transport_source_v1/EXPORT.original.zip.gz',
    'size': 7555399,
    'version': '66306:33183739:7555399:1798371340578766898:1798371340578766898',
}

def exclusive_or_same(path, data):
    if path.exists():
        assert path.read_bytes() == data, f'existing original differs: {path}'
    else:
        with path.open('xb') as f:
            f.write(data)

def main():
    offset = int(sys.argv[1])
    outer_bytes = sys.argv[2].encode('utf-8')
    prefix = ROOT / 'chunks' / f'{offset:010d}'
    outer_path = prefix.with_suffix('.tool.json')
    attempt = 1
    while outer_path.exists() and outer_path.read_bytes() != outer_bytes:
        attempt += 1
        outer_path = prefix.with_suffix(f'.attempt{attempt:02d}.tool.json')
    exclusive_or_same(outer_path, outer_bytes)
    outer = json.loads(outer_bytes)
    assert not outer.get('isError', False), 'H read returned an error'
    x = json.loads(outer['content'][0]['text'])
    for key, expected in PIN.items():
        assert x[key] == expected, (key, x[key], expected)
    assert x['offset'] == offset
    data = base64.b64decode(x['data_base64'], validate=True)
    assert len(data) == min(65536, PIN['size'] - offset)
    assert hashlib.sha256(data).hexdigest() == x['chunk_sha256']
    assert x['next_offset'] == offset + len(data)
    assert x['eof'] is (offset + len(data) == PIN['size'])
    exclusive_or_same(prefix.with_suffix('.bin'), data)
    print(json.dumps({'offset':offset,'bytes':len(data),'next_offset':x['next_offset'],'sha256':x['chunk_sha256'],'verified':True,'outer_original':str(outer_path)}))

if __name__ == '__main__':
    main()
