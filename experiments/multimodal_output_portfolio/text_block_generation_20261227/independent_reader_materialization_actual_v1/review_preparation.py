"""Check the exact source-only materialization handoff; never import the reader."""
from pathlib import Path
import hashlib
import json
import time
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / 'runtime_hia_t_v3r2_reader_preparation_v1'
READER = ROOT / 'runtime_hia_t_v3r2_readonly_v1'
OUT = Path(__file__).resolve().parent

def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def main():
    start = time.perf_counter()
    checks = []
    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
    ready = json.loads((PREP / 'READY_HANDOFF.json').read_text())
    for key in ('complete_preparation_packet', 'compressed_payload', 'local_static',
                'materialized_files', 'normal_request', 'payload', 'preparer', 'uploads'):
        row = ready[key]
        check('handoff:' + key, identity(Path(row['path']).read_bytes()) ==
              {k: row[k] for k in ('bytes', 'sha256')})
    payload_bytes = (PREP / 'MATERIALIZATION_PAYLOAD.json').read_bytes()
    check('exact compressed roundtrip', zlib.decompress(
        (PREP / 'MATERIALIZATION_PAYLOAD.zlib').read_bytes()) == payload_bytes)
    payload = json.loads(payload_bytes)
    check('frozen reader packet unchanged', payload['source_packet_original'].encode() ==
          (READER / 'SOURCE_PACKET.json').read_bytes())
    source = json.loads(payload['source_packet_original'])
    expected = json.loads((PREP / 'MATERIALIZED_FILES.json').read_text())['files']
    check('source count', len(source['files']) == 26)
    check('input count', len(payload['prepared_inputs']) == 15)
    actual = {}
    for name, text in source['files'].items():
        data = text.encode()
        check('source unchanged:' + name, data == (READER / 'source' / name).read_bytes())
        actual['source/' + name] = identity(data)
    for name, text in payload['prepared_inputs'].items():
        data = text.encode()
        check('input unchanged:' + name, data == (READER / 'prepared_inputs' / name).read_bytes())
        actual['inputs/' + name] = identity(data)
    check('all 41 file identities', actual == expected)
    for name, text in payload['templates'].items():
        check('template unchanged:' + name, text.encode() ==
              (READER / 'metadata' / name).read_bytes())
    binding = json.loads(payload['templates']['INPUT_BINDING.template.json'])
    check('execution remains unauthorized in source template', binding['execution_authorized'] is False)
    archive = PREP / 'SOURCE_ONLY_PREPARATION.zip'
    check('archive identity', identity(archive.read_bytes()) == {
        'bytes': 225261,
        'sha256': '6f51c7270767145c47c01959bdaf445918ab414b053ac54368508980eca4f3c6'})
    with zipfile.ZipFile(archive) as z:
        check('archive count', len(z.namelist()) == 12)
        check('archive CRC', z.testzip() is None)
        for name in z.namelist():
            check('archive original:' + name, z.read(name) == (PREP / name).read_bytes())
    uploads = json.loads((PREP / 'UPLOADS.json').read_text())
    check('three create-only files', uploads['create_only'] is True and
          uploads['expected_version'] == 'absent' and len(uploads['files']) == 3)
    for row in uploads['files']:
        check('upload identity:' + row['remote_path'], identity(Path(row['local_path']).read_bytes()) ==
              {k: row[k] for k in ('bytes', 'sha256')})
    result = {'schema': 'ndu.T.reader-source-materialization-root-review.v1',
              'passed': True, 'checks': checks, 'check_count': len(checks),
              'materialized_source_files': 26, 'prepared_actual_inputs': 15,
              'archive_members': 12, 'source_imports': 0, 'remote_starts': 0,
              'scientific_calls': 0, 'wall_seconds': time.perf_counter() - start}
    (OUT / 'SOURCE_REVIEW.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'checks'}))

if __name__ == '__main__':
    main()
