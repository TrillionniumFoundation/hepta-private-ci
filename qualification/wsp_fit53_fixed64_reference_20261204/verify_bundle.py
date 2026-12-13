"""Read-only verification of the archived qualification; no scientific execution."""
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, pin):
    raw = path.read_bytes()
    assert len(raw) == pin['bytes'] and digest(raw) == pin['sha256'], path
    return raw


def main():
    manifest = json.loads((ROOT / 'MANIFEST.json').read_bytes())
    assert manifest['manifest_excludes_itself'] is True
    seen = set()
    for pin in manifest['files']:
        rel = Path(pin['path'])
        assert not rel.is_absolute() and '..' not in rel.parts and rel.as_posix() not in seen
        seen.add(rel.as_posix())
        raw = checked(ROOT / rel, pin)
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        assert blob == pin['git_blob_sha1']
    assert sum(p['bytes'] for p in manifest['files']) == manifest['total_bytes']
    for pin in json.loads((ROOT / 'COMPRESSED_CONTENTS.json').read_bytes())['files']:
        raw = gzip.decompress((ROOT / pin['published_path']).read_bytes())
        assert len(raw) == pin['original_bytes'] and digest(raw) == pin['original_sha256']
    source = ROOT / 'original_source'
    seal_raw = (source / 'DESIGN_SEAL.json').read_bytes()
    assert digest(seal_raw) == 'f0ab55695e6d1056af675657b1788591d1ed4c7102a5de4f4eb8f6749250f257'
    for name, pin in json.loads(seal_raw)['files'].items():
        checked(source / name, pin)
    freeze_raw = (source / 'EXECUTION_FREEZE.json').read_bytes()
    assert digest(freeze_raw) == '6ba9e14b7b11137d9638605d38f42ba63522f40847b36933b2d0302dd49334ac'
    assert json.loads(freeze_raw)['design_seal_sha256'] == digest(seal_raw)
    compiled = json.loads((ROOT / 'qualified_support/COMPILED_SOURCE_MANIFEST_V1.json').read_bytes())
    for pin in compiled['files']:
        checked(ROOT / 'reader_source' / pin['path'], pin)
    summary = json.loads((ROOT / 'evidence/SUMMARY.json').read_bytes())
    assert summary['status'] == 'COMPLETE'
    assert (summary['worlds'], summary['model_worlds'], summary['native_calls'], summary['new_fits']) == (64, 512, 256, 0)
    assert summary['primary_mean_benefit_qualified_both_domains'] is False
    audit = json.loads((ROOT / 'full_readback/READBACK_AUDIT.json').read_bytes())
    assert audit['status'] == 'PASS' and audit['checked_evidence_files'] == 1129
    assert audit['checked_evidence_bytes'] == 797155346
    assert audit['new_native_or_model_calls'] == audit['new_fits'] == audit['new_entropy_requests'] == 0
    unused = json.loads((ROOT / 'unused_successor/UNEXECUTED_STATUS.json').read_bytes())
    assert unused['status'] == 'NOT_EXECUTED_FOR_DRAW_OR_MODEL_EVALUATION'
    print(json.dumps({'status': 'PASS', 'published_files_checked': len(seen),
                      'original_sealed_members_checked': 11, 'reader_source_files_checked': len(compiled['files']),
                      'new_model_calls': 0, 'new_entropy': 0, 'new_fits': 0,
                      'raw_remote_evidence_rehashed_by_this_local_check': False}))


if __name__ == '__main__':
    main()
