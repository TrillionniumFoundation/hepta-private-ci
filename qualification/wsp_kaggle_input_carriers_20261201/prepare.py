"""Generate private carrier sources. Generated files must never be committed publicly."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

WHOLE_SHA = '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967'
WHOLE_BYTES = 2677399


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def publish(path, data):
    if path.exists():
        assert not path.is_symlink() and path.read_bytes() == data
        return
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def run(input_zip, output):
    os.umask(0o077)
    raw = input_zip.read_bytes()
    assert len(raw) == WHOLE_BYTES and digest(raw) == WHOLE_SHA
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    assert not output.is_symlink()
    pieces = [raw[:1338700], raw[1338700:]]
    manifest = {'schema': 'hepta-private-kaggle-input-carriers-v1',
                'input_bytes': WHOLE_BYTES, 'input_sha256': WHOLE_SHA, 'carriers': []}
    for i, piece in enumerate(pieces):
        request = f'neuron3fa20261201i{i:02}'
        name = f'hepta_frozen_neuron3fa_input_part_{i:02}.bin'
        part_sha = digest(piece)
        # This private interpolation happens only on the authorized H host.
        encoded = base64.b64encode(piece).decode('ascii')
        source = f'''import base64, hashlib, json, os
from pathlib import Path
ROOT=Path('/kaggle/working')
RAW=base64.b64decode({encoded!r},validate=True)
assert len(RAW)=={len(piece)} and hashlib.sha256(RAW).hexdigest()=={part_sha!r}
PATH=ROOT/{name!r}
with PATH.open('wb') as stream:
    stream.write(RAW);stream.flush();os.fsync(stream.fileno())
receipt={{'schema':'hepta-private-kaggle-input-carrier-v1','request_id':{request!r},'part':{i},'part_bytes':len(RAW),'part_sha256':hashlib.sha256(RAW).hexdigest(),'whole_input_bytes':{WHOLE_BYTES},'whole_input_sha256':{WHOLE_SHA!r},'scientific_worlds_executed':0,'model_forwards':0,'training_steps':0}}
(ROOT/'INPUT_CARRIER_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True)+'\\n')
files=[]
for path in [PATH,ROOT/'INPUT_CARRIER_RECEIPT.json']:
    data=path.read_bytes();files.append({{'path':path.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}})
(ROOT/'MANIFEST.json').write_text(json.dumps({{'schema':'hepta-artifact-manifest-v1','request_id':{request!r},'files':files}},sort_keys=True)+'\\n')
print(json.dumps(receipt),flush=True)
'''
        source_bytes = source.encode()
        assert len(source_bytes) <= 2*1024*1024
        path = output/f'{request}.private.py'
        publish(path, source_bytes)
        manifest['carriers'].append({'request_id': request, 'source_path': str(path),
            'source_bytes': len(source_bytes), 'source_sha256': digest(source_bytes),
            'output_name': name, 'part_bytes': len(piece), 'part_sha256': part_sha,
            'offset': 0 if i == 0 else 1338700})
    publish(output/'CARRIERS_SEAL.private.json', (json.dumps(manifest, indent=2)+'\n').encode())
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(manifest), flush=True)


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:]))
