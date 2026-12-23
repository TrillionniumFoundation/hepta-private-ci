"""Formal private-T4 science entry. Draft protocol deliberately cannot run."""
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import sys
import types
import zipfile
from kaggle_contract import native_binding, pin as file_pin

EXPECTED_PROTOCOL_SHA256 = 'DRAFT_NOT_RUNNABLE'
EXPECTED_EVENT = 'wsp0b80-pocket72-kaggle-private-t4-sixff-v1'


def need(value, code):
    if not value:
        raise ValueError(code)


def sha(raw): return hashlib.sha256(raw).hexdigest()


def read(path, cap):
    need(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1
         and path.stat().st_size <= cap, 'ENTRY_REGULAR_SMALL_FILE')
    with path.open('rb') as f: raw = f.read(cap + 1)
    need(len(raw) <= cap, 'ENTRY_READ_CAP')
    return raw


def main():
    sys.dont_write_bytecode = True
    inputs = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    attestation = Path(os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION'])
    work = Path.cwd()
    need(inputs.is_absolute() and inputs.resolve(strict=True) == inputs
         and attestation.is_absolute() and attestation.parent == work
         and work.resolve(strict=True) == work and work == Path('/tmp') / EXPECTED_EVENT / 'work'
         and inputs == work.parent / 'inputs', 'FORMAL_OWNED_WORK_AND_INPUT_RELATION')
    raw = read(inputs / 'SCIENCE_PROTOCOL.json', 65536)
    need(sha(raw) == EXPECTED_PROTOCOL_SHA256, 'FROZEN_SCIENCE_PROTOCOL_SHA')
    protocol = json.loads(raw)
    need(protocol['schema'] == 'hepta-pocket72-kaggle-private-t4-scientific-protocol-v1'
         and protocol['status'] == 'FROZEN_APPROVED_ONCE'
         and protocol['event'] == EXPECTED_EVENT
         and protocol['private_gpu_profile'] == 'private-kaggle-t4-process-160-v1', 'SCIENCE_APPROVAL_REQUIRED')
    ownership = json.loads(read(attestation, 65536))
    native_binding(ownership, protocol, file_pin(raw))
    need({p.name for p in inputs.iterdir()} == {'SCIENCE_PROTOCOL.json', *protocol['private_files']},
         'SEVEN_PRIVATE_INPUT_FILES_ONLY')
    for name, pin in protocol['private_files'].items():
        need(Path(name).name == name, 'FIXED_INPUT_BASENAME')
        body = read(inputs / name, 4 << 20)
        need(len(body) == pin['bytes'] and sha(body) == pin['sha256'], 'PRIVATE_INPUT_PIN')
    source_raw = read(inputs / 'SOURCE_PACK.zip', 1 << 20)
    source_pin = protocol['private_files']['SOURCE_PACK.zip']
    need(len(source_raw) == source_pin['bytes'] and sha(source_raw) == source_pin['sha256'], 'SOURCE_PACK_PIN')
    helper_pin = next(row for row in protocol['source_pack_inventory'] if row['name'] == 'cloud_support.py')
    with zipfile.ZipFile(io.BytesIO(source_raw)) as archive:
        need(archive.namelist().count('cloud_support.py') == 1, 'UNIQUE_BOUND_HELPER')
        info = archive.getinfo('cloud_support.py')
        need(info.compress_type == zipfile.ZIP_STORED and info.file_size == helper_pin['bytes'] <= 32768,
             'BOUND_HELPER_SIZE_AND_COMPRESSION')
        helper_raw = archive.read(info)
    need(sha(helper_raw) == helper_pin['sha256'], 'HELPER_SOURCE_PIN')
    helper = types.ModuleType('cloud_support'); helper.__file__ = str(work / 'verified-source/cloud_support.py')
    exec(compile(helper_raw, helper.__file__, 'exec'), helper.__dict__)
    source_root = work / 'verified-source'
    helper.unpack_exact(inputs / 'SOURCE_PACK.zip', source_root,
                        protocol['source_pack_inventory'], total_cap=512 << 10)
    sys.modules['cloud_support'] = helper
    sys.path.insert(0, str(source_root))
    entry = importlib.import_module('science_entry')
    need(Path(entry.__file__) == source_root / 'science_entry.py', 'SCIENCE_MODULE_ORIGIN')
    entry.main(protocol, inputs, source_root)


if __name__ == '__main__':
    main()
