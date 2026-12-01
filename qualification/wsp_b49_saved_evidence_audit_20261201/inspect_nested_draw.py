"""Inventory nested original ZIP members without numerical array decoding."""
from pathlib import Path
import hashlib
import io
import json
import os
import time
import zipfile

ROOT = Path(__file__).resolve().parent
EXPECTED_SHA = 'b010afe0bf9bab2e198f5e906e79f2ccf65a99cd42fccfa7ec3f0b77bc4df264'
H_SHA = 'fcc8f34c88e4e3a9dd60b8eb328160ddcfd3d68005921eaf16cd38f35775c5af'

def main():
    cpu, wall = time.process_time(), time.monotonic()
    body = (ROOT / 'materialized' / 'Hepta_fit53_primary64_unique_draw_20261130.zip').read_bytes()
    if len(body) != 4508533 or hashlib.sha256(body).hexdigest() != EXPECTED_SHA:
        raise ValueError('whole original identity')
    records, total = [], 0
    def walk(data, parent, depth):
        nonlocal total
        if depth > 4:
            raise ValueError('bounded archive depth')
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or len(names) > 10000:
                raise ValueError('member name/count gate')
            for entry in archive.infolist():
                if entry.is_dir() or entry.file_size > 128 * 1024 * 1024:
                    raise ValueError('file member size gate')
                total += entry.file_size
                if total > 512 * 1024 * 1024 or len(records) >= 20000:
                    raise ValueError('total readback cap')
                value = archive.read(entry)
                path = parent + [entry.filename]
                digest = hashlib.sha256(value).hexdigest()
                nested = value.startswith((b'PK\x03\x04', b'PK\x05\x06')) and zipfile.is_zipfile(io.BytesIO(value))
                records.append({'member_chain': path, 'bytes': len(value), 'sha256': digest,
                                'nested_zip': nested, 'original_fit53_H_whole_match': digest == H_SHA,
                                'npy_magic': value.startswith(b'\x93NUMPY')})
                if nested:
                    walk(value, path, depth + 1)
    walk(body, [], 0)
    result = {'schema': 'hepta-existing-draw-nested-byte-inventory-v1', 'status': 'PASS',
              'archive': {'bytes': len(body), 'sha256': EXPECTED_SHA},
              'records': records, 'total_member_bytes_read': total,
              'original_fit53_H_whole_matches': sum(x['original_fit53_H_whole_match'] for x in records),
              'npy_members': sum(x['npy_magic'] for x in records),
              'all_CRC_SHA_verified': True,
              'scientific_calls': {'numpy_imports': 0, 'array_numeric_decodes': 0, 'heads': 0,
                                   'hidden': 0, 'DP': 0, 'solvers': 0, 'new_entropy': 0},
              'cpu_seconds': time.process_time() - cpu, 'wall_seconds': time.monotonic() - wall,
              'cost_scope': 'This existing-byte recursive pass only; imports and final receipt write/exit are not included.'}
    out = ROOT / 'DRAW_NESTED_BYTE_INVENTORY.private.json'
    with out.open('xb') as stream:
        stream.write((json.dumps(result, sort_keys=True, indent=2) + '\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({'status': 'PASS', 'members_including_nested': len(records),
                      'nested_archives': [x['member_chain'] for x in records if x['nested_zip']],
                      'npy_members': result['npy_members'],
                      'original_fit53_H_whole_matches': result['original_fit53_H_whole_matches'],
                      'total_member_bytes_read': total, 'cpu_seconds': result['cpu_seconds'],
                      'wall_seconds': result['wall_seconds']}))

if __name__ == '__main__':
    main()
