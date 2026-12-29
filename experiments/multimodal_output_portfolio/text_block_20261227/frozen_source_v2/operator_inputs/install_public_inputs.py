"""Create-only transfer of already observed source bytes; no scientific calls."""
from pathlib import Path
import base64
import hashlib
import json
import os
import stat
import sys

BASE = Path('/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v2/input')
PACKET_BYTES = 195234
PACKET_SHA = 'cacbf8c61cc79a0675d2cbe2260838c0373b91c2e88147795f34543fce419a82'
ALLOWED = {f'embeddings/{i:02d}_{m}.f32' for i in range(2) for m in range(4)} | {
    f'observed/{i:02d}/{m}.raw' for i in range(2) for m in range(4)}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()

def create_or_verify(path, data):
    if path.exists() or path.is_symlink():
        mode = path.lstat().st_mode
        if not stat.S_ISREG(mode) or path.is_symlink():
            raise RuntimeError('Existing target is not a regular file: ' + str(path))
        if path.read_bytes() != data:
            raise RuntimeError('Existing target identity differs: ' + str(path))
        return 'existing_identical'
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != data:
        raise RuntimeError('Written bytes failed full readback: ' + str(path))
    return 'created'

def main():
    receipt = {'schema': 'ndu.public-input-preparation.v1', 'packet_sha256': PACKET_SHA,
               'model_calls': 0, 'target_body_reads': 0, 'source_encoder_calls': 0,
               'files': [], 'complete': False}
    try:
        packet_raw = (BASE / 'PUBLIC_INPUT_PACKET.json').read_bytes()
        if len(packet_raw) != PACKET_BYTES or digest(packet_raw) != PACKET_SHA:
            raise RuntimeError('Packet identity mismatch')
        packet = json.loads(packet_raw)
        if set(packet['files']) != ALLOWED or packet['target_body_reads'] != 0:
            raise RuntimeError('Packet paths or target counter mismatch')
        decoded = {}
        for name, item in sorted(packet['files'].items()):
            data = base64.b64decode(item['base64'], validate=True)
            if len(data) != item['bytes'] or digest(data) != item['sha256']:
                raise RuntimeError('Member identity mismatch: ' + name)
            path = BASE / name
            if path.parent.is_symlink() or path.parent.resolve() != path.parent:
                raise RuntimeError('Parent is not the expected real directory')
            decoded[name] = data
        if sum(map(len, decoded.values())) != 144835:
            raise RuntimeError('Aggregate original byte count mismatch')
        for name, data in sorted(decoded.items()):
            outcome = create_or_verify(BASE / name, data)
            receipt['files'].append({'path': name, 'bytes': len(data),
                                     'sha256': digest(data), 'outcome': outcome,
                                     'full_readback_equal': True})
        receipt['normal_job_id'] = os.environ.get('HEPTA_RUNTIME_JOB_ID')
        if not receipt['normal_job_id']:
            raise RuntimeError('Original normal job identity is absent')
        receipt['complete'] = True
        receipt['original_bytes'] = 144835
        create_or_verify(BASE / 'PUBLIC_INPUT_INSTALL_RECEIPT.json', canonical(receipt))
        print(json.dumps(receipt, sort_keys=True), flush=True)
    except BaseException as error:
        receipt['failure'] = {'type': type(error).__name__, 'message': str(error)}
        if not (BASE / 'PUBLIC_INPUT_INSTALL_FAILURE.json').exists():
            create_or_verify(BASE / 'PUBLIC_INPUT_INSTALL_FAILURE.json', canonical(receipt))
        print(json.dumps(receipt, sort_keys=True), flush=True)
        raise

if __name__ == '__main__':
    main()
