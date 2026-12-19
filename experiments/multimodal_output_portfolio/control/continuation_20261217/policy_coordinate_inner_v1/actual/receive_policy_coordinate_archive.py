#!/usr/bin/env python3
"""Receive immutable experiment data; never import or execute archive members."""
from pathlib import Path
import hashlib
import json
import stat
import zipfile

ARCHIVE = Path('/tmp/hepta_ndu_20261217/policy_coordinate_inner_originals_60.zip')
OUT = Path('/tmp/hepta_ndu_20261217/policy_coordinate_inner_originals_60')
REPORT = Path('/tmp/hepta_ndu_20261217/POLICY_COORDINATE_ARCHIVE_RECEPTION.json')
EXPECTED_SHA = '658aec5d4b577c7f0785ebb5b6342e426428b278986efb90c2329dbf16e3ec3d'
MANIFEST_SHA = 'b4e1b3cd0f485cf50fa85259691f9535ee62ecb48bb889f0775e0cba58c35117'

def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result

def main():
    archive_raw = ARCHIVE.read_bytes()
    archive_identity = identity(archive_raw)
    assert archive_identity == {'bytes': 3866850, 'sha256': EXPECTED_SHA,
                                'git_blob': 'f192c9b51b2be8e277a39d7f3153e78d78c94f16'}
    with zipfile.ZipFile(ARCHIVE) as archive:
        members = archive.infolist()
        assert len(members) == 60 and len({x.filename for x in members}) == 60
        assert sum(x.file_size for x in members) == 10037249
        assert archive.testzip() is None
        for member in members:
            assert not member.is_dir() and 0 < member.file_size <= 4 * 1024**2
            assert member.filename == Path(member.filename).name and member.filename not in ('.', '..')
            assert '/' not in member.filename and '\\' not in member.filename
            assert not member.flag_bits & 1
            assert stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG)
        manifest_raw = archive.read('ARTIFACT_MANIFEST.json')
        assert len(manifest_raw) == 8831 and hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA
        manifest = json.loads(manifest_raw, object_pairs_hook=unique_object)
        assert manifest['schema'] == 'hepta.policy-coordinate.artifacts.v1'
        assert manifest['complete'] is True and manifest['manifest_excludes_itself'] is True
        assert len(manifest['files']) == 59
        assert set(manifest['files']) | {'ARTIFACT_MANIFEST.json'} == {x.filename for x in members}
        originals, rows = {}, {}
        for member in members:
            raw = archive.read(member)
            observed = identity(raw)
            assert observed['bytes'] == member.file_size
            if member.filename != 'ARTIFACT_MANIFEST.json':
                pin = manifest['files'][member.filename]
                assert pin['name'] == member.filename
                assert (pin['bytes'], pin['sha256']) == (observed['bytes'], observed['sha256'])
            originals[member.filename] = raw
            rows[member.filename] = observed
    OUT.mkdir(exist_ok=False)
    for name, raw in originals.items():
        with (OUT / name).open('xb') as stream:
            stream.write(raw)
        assert identity((OUT / name).read_bytes()) == rows[name]
    result = {'schema': 'hepta.policy-coordinate.archive-reception.v1',
              'archive': archive_identity, 'files': rows, 'files_verified': 60,
              'expanded_bytes': 10037249, 'all_crc_ok': True,
              'all_manifest_members_bytes_and_sha256_verified': True,
              'restored_originals_readback_verified': True,
              'candidate_code_imported_or_executed': False,
              'scientific_run_replayed': False, 'restored_path': str(OUT)}
    with REPORT.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({k: result[k] for k in ('files_verified', 'expanded_bytes', 'all_crc_ok',
                                           'restored_path', 'scientific_run_replayed')}))

if __name__ == '__main__':
    main()
