"""Read one already saved archive as bytes only; no scientific evaluation."""
from pathlib import Path
import hashlib
import json
import os
import time
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = 'Hepta_fit53_primary64_unique_draw_20261130.zip'
EXPECTED_BYTES = 4508533
EXPECTED_SHA = 'b010afe0bf9bab2e198f5e906e79f2ccf65a99cd42fccfa7ec3f0b77bc4df264'

def main():
    start_cpu, start_wall = time.process_time(), time.monotonic()
    body = (ROOT / 'materialized' / NAME).read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    if len(body) != EXPECTED_BYTES or digest != EXPECTED_SHA:
        raise ValueError('original whole archive identity differs')
    members = []
    with zipfile.ZipFile(ROOT / 'materialized' / NAME) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or len(names) > 10000:
            raise ValueError('duplicate names or bounded member count')
        for entry in archive.infolist():
            if entry.is_dir():
                raise ValueError('unexpected directory entry')
            if entry.file_size > 128 * 1024 * 1024:
                raise ValueError('bounded member size')
            data = archive.read(entry)
            row = {'path': entry.filename, 'bytes': len(data),
                   'sha256': hashlib.sha256(data).hexdigest(),
                   'crc32': f'{entry.CRC:08x}'}
            if entry.filename.endswith('.json'):
                value = json.loads(data)
                row['json_top_type'] = type(value).__name__
                if isinstance(value, dict):
                    row['json_top_keys'] = sorted(value)
            members.append(row)
    result = {'schema': 'hepta-existing-draw-byte-inventory-v1', 'status': 'PASS',
              'archive': {'bytes': len(body), 'sha256': digest},
              'full_member_CRC_SHA': True, 'members': members,
              'scientific_calls': {'numpy_imports': 0, 'models_loaded': 0,
                                   'hidden': 0, 'heads': 0, 'DP': 0,
                                   'solvers': 0, 'new_entropy': 0},
              'cpu_seconds': time.process_time() - start_cpu,
              'wall_seconds': time.monotonic() - start_wall,
              'cost_scope': 'Local complete byte/hash/schema pass only; imports, transport, final receipt write and exit tail are separate.'}
    out = ROOT / 'DRAW_BYTE_INVENTORY.private.json'
    with out.open('xb') as stream:
        stream.write((json.dumps(result, sort_keys=True, indent=2) + '\n').encode())
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({'status': result['status'], 'members': len(members),
                      'cpu_seconds': result['cpu_seconds'],
                      'wall_seconds': result['wall_seconds'],
                      'member_paths': [x['path'] for x in members]}))

if __name__ == '__main__':
    main()
