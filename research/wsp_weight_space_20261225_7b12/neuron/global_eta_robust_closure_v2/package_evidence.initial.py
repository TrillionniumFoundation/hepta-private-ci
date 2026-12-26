"""Package saved evidence only. No model, pricing, probability or optimizer calls."""
import hashlib
import json
from pathlib import Path
import zipfile

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent.parent
RECOVERY = BASE.parent / 'global_eta_recovery_v1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    files = {}

    def add(path):
        raw = path.read_bytes()
        name = path.relative_to(ROOT).as_posix()
        if name in files:
            assert files[name] == raw
        files[name] = raw

    for path in sorted(BASE.iterdir()):
        if path.is_file() and path.suffix != '.zip' and path.name not in (
                'ARCHIVE_RECEIPT.json', 'LIBRARY_RECEIPT.json', 'PUBLICATION_MANIFEST.json'):
            add(path)
    specification = json.loads((BASE / 'INPUTS.json').read_bytes())
    for value in specification['files'].values():
        path = Path(value['path'])
        assert pin(path.read_bytes()) == value['pin']
        add(path)
    for directory in (RECOVERY / 'original_files', RECOVERY / 'public_source'):
        for path in sorted(directory.iterdir()):
            if path.is_file():
                add(path)
    for name in ('RECOVERY_RECEIPT.json', 'LOCAL_IDENTICAL_BYTE_REUSE.json',
                 'ORIGINAL_REQUEST_INSPECT.private.json', 'LIBRARY_RECEIPT.json',
                 'GIT_MANIFEST_SERIALIZATION_NOTE.json',
                 'PUBLICATION_MANIFEST.github-original.json'):
        add(RECOVERY / name)
    meta = {'schema': 'hepta-global-eta-upper-reuse-complete-archive-v1',
            'extraction_root': str(ROOT),
            'all_32_frozen_input_files_included': True,
            'original_global_eta_outputs_all_22_included': True,
            'complete_old_DAG_source_in_original_input_zip': True,
            'no_new_scientific_execution_by_packaging': True,
            'files': {name: pin(raw) for name, raw in sorted(files.items())}}
    files['ARCHIVE_MANIFEST.json'] = (json.dumps(meta, sort_keys=True, indent=2) + '\n').encode()
    archive = BASE / 'Hepta_Global_Eta_Robust_Closure_v2_Complete_20261225_7b12.private.zip'
    assert not archive.exists()
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as stream:
        for name, raw in sorted(files.items()):
            stream.writestr(name, raw)
    with zipfile.ZipFile(archive) as stream:
        assert stream.namelist() == sorted(files)
        for name, raw in files.items():
            assert stream.read(name) == raw
    result = {'archive': archive.name, 'pin': pin(archive.read_bytes()),
              'members': len(files), 'uncompressed_bytes': sum(map(len, files.values())),
              'every_member_read_back_byte_equal': True}
    (BASE / 'ARCHIVE_RECEIPT.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
