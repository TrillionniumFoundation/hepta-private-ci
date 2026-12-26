"""Read-only byte verification of the retained first failed execution."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

BASE = Path('/tmp/hepta_bounded_tree400_29c21622cfa1')
OUT = BASE / 'exact_reuse_first_result_handoff_v1'
CONTROL = BASE / 'fixed_law_exact_reuse_execution_control_v1'
RETAINED = BASE / 'fixed_law_exact_reuse_first_execution_v1'
TRANSPORT = BASE / 'fixed_law_exact_reuse_first_execution_v1.transport.zip'


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    raw = TRANSPORT.read_bytes()
    assert identity(raw) == {'bytes': 360746, 'sha256': '370cc290d805aad7089ecc9dc761817b743a7f9af116c088365fe467ad56a1c6'}
    manifest = json.loads((CONTROL / 'TRANSPORT_MANIFEST.json').read_text())
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert set(archive.namelist()) == set(manifest['files']) | {'control/TRANSPORT_MANIFEST.json'}
        assert archive.read('control/TRANSPORT_MANIFEST.json') == (CONTROL / 'TRANSPORT_MANIFEST.json').read_bytes()
        for name, expected in manifest['files'].items():
            data = archive.read(name)
            assert identity(data) == expected, name
            prefix, relative = name.split('/', 1)
            root = CONTROL if prefix == 'control' else RETAINED
            assert data == (root / relative).read_bytes(), name
        transport_count = len(archive.namelist())
    outer = json.loads((RETAINED / 'OUTER_FILE_MANIFEST.json').read_text())
    inner_raw = (RETAINED / 'fixed_law_exact_reuse_first.original.zip').read_bytes()
    with zipfile.ZipFile(io.BytesIO(inner_raw)) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert set(archive.namelist()) == set(outer['files']) | {'OUTER_FILE_MANIFEST.json'}
        assert archive.read('OUTER_FILE_MANIFEST.json') == (RETAINED / 'OUTER_FILE_MANIFEST.json').read_bytes()
        for name, expected in outer['files'].items():
            data = archive.read(name)
            assert identity(data) == expected, name
            assert data == (RETAINED / name).read_bytes(), name
        inner_count = len(archive.namelist())
    result = {
        'schema': 'hepta.exact-reuse.first-original-integrity.v1',
        'operation': 'stdlib byte readback only; no scientific modules imported',
        'original_process_exit_code': 1,
        'original_failure': 'final RESULT JSON serialization of Fraction',
        'transport': identity(raw), 'transport_members': transport_count,
        'inner_archive': identity(inner_raw), 'inner_members': inner_count,
        'outer_manifest_bound_files': len(outer['files']),
        'transport_manifest_bound_files': len(manifest['files']),
        'all_crc_and_sha_and_local_bytes_match': True,
        'missing_original_files': ['science/RESULT.json', 'science/FILE_MANIFEST.json'],
        'new_model_or_kernel_executions': 0, 'retries': 0,
    }
    for name in result['missing_original_files']:
        assert not (RETAINED / name).exists()
    with (OUT / 'ORIGINAL_INTEGRITY.json').open('x') as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
