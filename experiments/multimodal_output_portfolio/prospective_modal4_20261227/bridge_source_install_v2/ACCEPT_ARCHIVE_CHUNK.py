"""Lossless version-pinned file transport only."""
from pathlib import Path
import base64
import hashlib
import json
import os
import sys

root = Path(__file__).resolve().parent
tool = json.loads(Path(sys.argv[1]).read_bytes())
assert tool['isError'] is False and len(tool['content']) == 1
value = json.loads(tool['content'][0]['text'])
raw = base64.b64decode(value['data_base64'], validate=True)
assert hashlib.sha256(raw).hexdigest() == value['chunk_sha256']
assert value['next_offset'] == value['offset'] + len(raw)
assert value['size'] == 128796
path = root / 'STATIC_ARCHIVE.transfer.partial'
if not path.exists():
    assert value['offset'] == 0
    mode = 'xb'
else:
    assert path.stat().st_size == value['offset']
    mode = 'ab'
with path.open(mode) as f:
    f.write(raw)
    f.flush()
    os.fsync(f.fileno())
assert path.stat().st_size == value['next_offset']
if value['eof']:
    assert value['next_offset'] == value['size']
    original = path.read_bytes()
    assert hashlib.sha256(original).hexdigest() == 'fc5ea5ca298ae1e0903f1d2dbb20fa81ee14696e9752248a76c054a297d6237b'
    final = root / 'STATIC.original.zip'
    os.link(path, final)
    path.unlink()
    assert final.stat().st_nlink == 1
print(json.dumps({'offset': value['offset'], 'next_offset': value['next_offset'],
    'eof': value['eof'], 'version': value['version'], 'chunk_sha256': value['chunk_sha256']}, sort_keys=True))
