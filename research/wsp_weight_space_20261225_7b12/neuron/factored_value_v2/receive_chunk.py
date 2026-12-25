"""Receive one version-bound official artifact byte chunk, with independent hash."""
import base64
import hashlib
import json
import sys
from pathlib import Path

item = json.loads(sys.argv[1])
body = base64.b64decode(item['data_base64'],validate=True)
assert hashlib.sha256(body).hexdigest() == item['chunk_sha256']
assert item['next_offset'] == item['offset']+len(body)
name = Path(item['path']).name
assert name and name not in ('.','..')
directory = Path('/tmp/wsp-factored33-collected-7b12-v2/chunks')
directory.mkdir(parents=True,exist_ok=True)
target = directory/(name+'.'+str(item['offset']))
with target.open('xb') as stream:
    stream.write(body)
metadata = {k:v for k,v in item.items() if k!='data_base64'}
with target.with_name(target.name+'.json').open('x') as stream:
    json.dump(metadata,stream,sort_keys=True)
print(json.dumps(dict(file=name,offset=item['offset'],bytes=len(body),sha256=item['chunk_sha256'])))
