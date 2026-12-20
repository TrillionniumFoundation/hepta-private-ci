import base64
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
source = json.loads((BASE / 'ROOT_TRANSPORT.json').read_text())
prefix = source['prefix'] + '/'
checks = 0

def check(ok, label):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(label)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

files = {}
identities = {}
for row in source['full_text_files']:
    check(row['path'].startswith(prefix), 'original prefix')
    name = row['path'][len(prefix):]
    check(name not in files and '..' not in Path(name).parts, 'unique relative original')
    raw = row['text'].encode()
    check(len(raw) == row['size'], name + ' exact size')
    check(digest(raw) == row['sha256'], name + ' full SHA256')
    check(row['eof'], name + ' full read')
    files[name] = raw
    identities[name] = {k: row[k] for k in ('path', 'size', 'sha256', 'version')}
for name in ('COUNTS_AND_DIFFERENCES.json', 'QUALITY_AND_NDU.json'):
    path = prefix + 'run_01/' + name
    chunks = sorted((x for x in source['chunks'] if x['path'] == path), key=lambda x: x['offset'])
    check(len(chunks) == (5 if name.startswith('COUNTS') else 4), name + ' chunk count')
    version, total = chunks[0]['version'], chunks[0]['size']
    offset, pieces = 0, []
    for i, chunk in enumerate(chunks):
        raw = base64.b64decode(chunk['data_base64'], validate=True)
        check(chunk['offset'] == offset, name + ' contiguous offset')
        check(chunk['size'] == total and chunk['version'] == version, name + ' exact version')
        check(digest(raw) == chunk['chunk_sha256'], name + ' chunk SHA256')
        check(0 < len(raw) <= 65536, name + ' bounded nonempty chunk')
        offset += len(raw)
        check(chunk['next_offset'] == offset, name + ' next offset')
        check(chunk['eof'] == (i == len(chunks) - 1), name + ' final EOF only')
        pieces.append(raw)
    raw = b''.join(pieces)
    check(offset == total == len(raw), name + ' full assembled length')
    files['run_01/' + name] = raw
    identities['run_01/' + name] = {'path': path, 'size': total, 'sha256': digest(raw), 'version': version, 'chunks': len(chunks)}
manifest = json.loads(files['run_01/ARTIFACT_MANIFEST.json'])
collection = json.loads(files['carrier/COLLECTION.json'])
check(manifest['complete'] and collection['complete'], 'producer complete manifests')
check(len(manifest['files']) == 6 and len(collection['files']) == 7, 'exact scientific sets')
for name, pin in collection['files'].items():
    raw = files['run_01/' + name]
    check(len(raw) == pin['bytes'] and digest(raw) == pin['sha256'], name + ' collection pin')
    if name != 'ARTIFACT_MANIFEST.json':
        check(pin == manifest['files'][name], name + ' manifest agreement')
check(sum(v['bytes'] for v in manifest['files'].values()) == manifest['total_before_manifest'] == 596909, 'manifest byte total')
check(sum(len(v) for k, v in files.items() if k.startswith('run_01/')) == 597743, 'seven outputs total')
check(len(files) == 9, 'seven scientific plus two carrier files')
out = BASE / 'original'
out.mkdir(exist_ok=False)
for name, raw in files.items():
    path = out / name
    path.parent.mkdir(exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
    check(path.read_bytes() == raw, name + ' exact write/readback')
receipt = {'schema': 'hepta.root.actual-torch-v5.byte-reception.v1', 'normal': True, 'checks': checks,
           'files': identities, 'scientific_files': 7, 'scientific_bytes': 597743,
           'scientific_semantics_independently_recomputed': False, 'execution_relaunched': False}
with (BASE / 'ROOT_BYTE_RECEPTION.json').open('x') as stream:
    stream.write(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({'normal': True, 'checks': checks, 'scientific_files': 7, 'scientific_bytes': 597743}))
