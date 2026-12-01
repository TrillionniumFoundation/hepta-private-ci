"""Authenticate an existing archive and recover its original H bytes only."""
from pathlib import Path
import ast
import hashlib
import io
import json
import os
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = 'Hepta_Fit53_Fixed48_B0_Attainment_and_Exact_Mean_20261201.zip'
SHA = '0301d53bd132cc2ea16fd1aa976094fe41a295c5b34b8c9ce70452955d0f013e'
H_SHA = 'fcc8f34c88e4e3a9dd60b8eb328160ddcfd3d68005921eaf16cd38f35775c5af'

def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def main():
    cpu, wall = time.process_time(), time.monotonic()
    path = ROOT / 'materialized' / NAME
    body = path.read_bytes()
    if pin(body) != {'bytes': 13368828, 'sha256': SHA}:
        raise ValueError('whole original archive identity')
    records = []
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        names = archive.namelist()
        if len(names) != 97 or len(set(names)) != 97:
            raise ValueError('complete original 97-member schema')
        for entry in archive.infolist():
            if entry.is_dir() or entry.file_size > 128 * 1024 * 1024:
                raise ValueError('bounded regular member')
            data = archive.read(entry)
            records.append({'path': entry.filename, **pin(data), 'crc32': f'{entry.CRC:08x}'})
        hidden = archive.read('inputs/hidden.original')
    if pin(hidden) != {'bytes': 9328355, 'sha256': H_SHA}:
        raise ValueError('original fit53 H whole identity')
    with zipfile.ZipFile(io.BytesIO(hidden)) as archive:
        if archive.namelist() != ['H.npy'] or archive.getinfo('H.npy').file_size > 32 * 1024 * 1024:
            raise ValueError('original one-member H NPZ')
        data = archive.read('H.npy')
    if not data.startswith(b'\x93NUMPY') or data[6:8] not in (b'\x01\x00', b'\x02\x00'):
        raise ValueError('supported complete NPY header')
    size = 2 if data[6] == 1 else 4
    header_length = int.from_bytes(data[8:8+size], 'little')
    start = 8 + size + header_length
    header = ast.literal_eval(data[8+size:start].decode('latin1').strip())
    if (set(header) != {'descr', 'fortran_order', 'shape'} or header['descr'] != '<f8'
            or header['fortran_order'] is not False or len(header['shape']) != 2
            or header['shape'][1] != 49 or len(data) - start != header['shape'][0] * 49 * 8):
        raise ValueError('original C-order F64 H49 schema')
    recovered = ROOT / 'recovered_existing'
    recovered.mkdir(exist_ok=True)
    out_h = recovered / 'fit53_hidden.original.npz'
    with out_h.open('xb') as stream:
        stream.write(hidden)
        stream.flush()
        os.fsync(stream.fileno())
    result = {'schema': 'hepta-fit53-existing-H-byte-readback-v1', 'status': 'PASS',
              'archive': pin(body), 'members': records, 'full_outer_member_CRC_SHA': True,
              'original_H_member': {'path': 'inputs/hidden.original', **pin(hidden)},
              'NPY': {**pin(data), 'dtype': header['descr'], 'shape': header['shape'],
                      'fortran_order': False, 'payload': pin(data[start:])},
              'scientific_calls': {'numpy_imports': 0, 'array_numeric_decodes': 0,
                                   'hidden': 0, 'heads': 0, 'DP': 0, 'solvers': 0,
                                   'certificate_screenings': 0, 'new_entropy': 0},
              'cpu_seconds': time.process_time() - cpu, 'wall_seconds': time.monotonic() - wall,
              'cost_scope': 'Existing byte/schema pass and H-copy fsync; imports, transport and final receipt/exit are separate.'}
    with (ROOT / 'ATTAINMENT_H_BYTE_READBACK.private.json').open('xb') as stream:
        stream.write((json.dumps(result, sort_keys=True, indent=2) + '\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({k: result[k] for k in ('status', 'archive', 'original_H_member', 'NPY', 'cpu_seconds', 'wall_seconds')}))

if __name__ == '__main__':
    main()
