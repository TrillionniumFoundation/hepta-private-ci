"""Generate a create-only install plan from retained prepared bytes; no installation."""
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
HOME = Path('/home/qian-qi')
EVENT = 'wsp0b80-pocket72-kaggle-private-t4-sixff-v1'
RELEASE = HOME / '.hepta-kaggle-adoption-releases/pocket72-kaggle-private-gpu-v1'
STAGE = HOME / EVENT
OLD_RELEASE = HOME / '.hepta-kaggle-adoption-releases/private-t4-process-v1'
OBJECTS = HERE.parent / 'pocket72_private_gpu_contract_v1/install_bundle/objects'
OLD_MAP_SHA = '73ca5ecb3f5b640e0cc29762f4bfb901a3c0dd514e8c3be138f4550c670fd558'


def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
def jb(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def put(path, raw):
    with path.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    if path.read_bytes() != raw: raise ValueError('PREPARATION_READBACK')


def main():
    os.umask(0o077)
    if len(sys.argv) != 2 or Path(sys.argv[1]).name != sys.argv[1]: raise ValueError('FIXED_PREPARED_NAME')
    prepared = HERE / sys.argv[1]
    index_raw = (prepared / 'PREPARATION_INDEX.json').read_bytes(); index = json.loads(index_raw)
    for name, wanted in index['file_pins'].items():
        if pin((prepared / name).read_bytes()) != wanted: raise ValueError('PREPARED_BYTES_CHANGED')
    bundle = prepared / 'install_bundle'; bundle.mkdir(mode=0o700, exist_ok=False)
    objects = bundle / 'objects'; objects.mkdir(mode=0o700)
    entries = []; actual = {}
    for child, remote in (('release', RELEASE), ('stage', STAGE), ('inputs', STAGE / 'inputs')):
        for path in sorted((prepared / child).iterdir()):
            if not path.is_file(): raise ValueError('PREPARED_FLAT_ONLY')
            raw = path.read_bytes(); identity = pin(raw)
            entries.append({'path': str(remote / path.name), **identity})
            actual[identity['sha256']] = raw
    if len(entries) != 18 or sum(row['bytes'] for row in entries) > 2 << 20: raise ValueError('INSTALL_COUNT')
    for digest, raw in sorted(actual.items()): put(objects / digest, raw)
    old_map = (OBJECTS / OLD_MAP_SHA).read_bytes()
    if pin(old_map)['sha256'] != OLD_MAP_SHA: raise ValueError('OLD_MAP_PIN')
    old_pins = [{'path': str(OLD_RELEASE / 'runtime-files.json'), **pin(old_map)}]
    for name, digest in sorted(json.loads(old_map)['files'].items()):
        raw = (OBJECTS / digest).read_bytes()
        if pin(raw)['sha256'] != digest: raise ValueError('OLD_RELEASE_PIN')
        old_pins.append({'path': str(OLD_RELEASE / name), **pin(raw)})
    plan = {'schema': 'hepta-kaggle-sixff-create-only-install-v1',
        'status': 'DRAFT_NOT_AUTHORIZED_FOR_INSTALL', 'new_directories': list(map(str, (RELEASE, STAGE, STAGE / 'inputs'))),
        'receipt_directory': str(HOME / 'wsp0b80-pocket72-kaggle-release-install-v1'),
        'entries': entries, 'old_read_only_files': old_pins,
        'prepared_index': pin(index_raw), 'provider_auth_GPU_model_calls': 0,
        'old_maps_wrappers_written': False, 'partial_install_resume': False,
        'resource_scope': {'CPU_soft_hard_seconds': [5, 6], 'AS_bytes': 128 << 20,
            'alarm_seconds': 8, 'outer_H_seconds_max': 12, 'H_CPU_count': 1, 'H_memory_bytes': 384 << 20,
            'per_file_FSIZE_bytes': 2 << 20, 'input_install_bytes_at_acceptance_max': 2 << 20}}
    put(bundle / 'INSTALL_PLAN_DRAFT.json', jb(plan))
    fd = os.open(bundle, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print(json.dumps({'plan': pin(jb(plan)), 'entries': len(entries), 'installed': False,
                      'new_bytes': sum(row['bytes'] for row in entries)}))


if __name__ == '__main__': main()
