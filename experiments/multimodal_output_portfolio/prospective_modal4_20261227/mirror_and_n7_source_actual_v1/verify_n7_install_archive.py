"""Read complete retained installation bytes; never import installed candidates."""
from pathlib import Path
import hashlib
import json
import zipfile

BASE = Path('/workspace/scratch/29c21622cfa1')
ROOT = BASE / 'root_saved_c0_publication_v1/cloud_signal/n7_source_recovered_v1'
archive = ROOT / 'SOURCE_PREPARATION.original.zip'
raw = archive.read_bytes()
assert len(raw) == 1466880
assert hashlib.sha256(raw).hexdigest() == '79d30addc9504bff74c463e6b6d6c74915db9259f32e8f0067abed0cd7058da6'
packet_raw = (BASE / 'runtime_hia_n7_cpu_source_preparation_v1/SOURCE_PACKET.json').read_bytes()
packet = json.loads(packet_raw)
members = {}
with zipfile.ZipFile(archive) as zipped:
    names = zipped.namelist()
    assert len(names) == len(set(names)) == 174
    for info in zipped.infolist():
        assert not info.is_dir() and not Path(info.filename).is_absolute()
        assert '..' not in Path(info.filename).parts
        with zipped.open(info) as file:
            body = file.read()
            assert file.read() == b''
        assert len(body) == info.file_size
        members[info.filename] = {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
    manifest_name = 'source_preparation_v1/FILE_MANIFEST.json'
    manifest = json.loads(zipped.read(manifest_name))
    assert manifest['files'] == {k: v for k, v in members.items() if k != manifest_name}
    assert len(packet['files']) == 167
    for name, expected in packet['files'].items():
        body = zipped.read(name)
        assert body == expected['original_utf8'].encode('utf-8')
        assert members[name] == {k: expected[k] for k in ('bytes', 'sha256')}
    assert zipped.read('source_preparation_v1/SOURCE_PACKET.original.json') == packet_raw
    assert zipped.read('source_preparation_v1/STATIC_REPORT.json') == (ROOT / 'STATIC_REPORT.json').read_bytes()
    assert zipped.read('source_preparation_v1/SOURCE_READBACK.json.gz') == (ROOT / 'SOURCE_READBACK.original.json.gz').read_bytes()
    assert zipped.testzip() is None

result = {'schema': 'ndu.n7.source-installation.root-archive-readback.v1',
          'normal_job': '1a2b8549144-49c7-1d', 'normal_host': 'rog',
          'archive': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
          'members': members, 'source_files_equal_original_packet': 167,
          'all_member_sizes_SHA_CRC_EOF_and_manifest_verified': True,
          'candidate_imports_or_scientific_execution': 0,
          'scope': 'Actual source installation only; no selection, encoding, generation or targets'}
destination = ROOT / 'ROOT_ARCHIVE_READBACK.json'
with destination.open('x') as file:
    json.dump(result, file, indent=2, sort_keys=True)
    file.write('\n')
print(json.dumps({'members': len(members), 'source_files': 167, 'archive_sha256': result['archive']['sha256']}))
