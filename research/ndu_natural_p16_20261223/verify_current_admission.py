"""Recheck retained read-only P16 receipts without importing a native decoder."""

import argparse
import base64
import csv
import gzip
import hashlib
import io
import json
from email.parser import Parser
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == '.gz' else raw)


def checked_text(item):
    raw = item['text'].encode('utf-8')
    require(item['eof'] and len(raw) == item['size'], 'Incomplete text readback')
    require(sha(raw) == item['sha256'], 'Text identity mismatch')
    return raw


def main(raw_root, admission_path, output):
    admission = read_json(admission_path)
    expected = read_json(raw_root/'metadata_graph_expected.private.json')
    graph = read_json(raw_root/'graph_current_full_readback.json.gz')
    expected_map = {item['path']: item for item in expected}
    require(len(expected_map) == len(expected) == 445, 'Metadata graph count')
    seen = set()
    for item in graph['small_files']:
        raw = checked_text(item)
        target = expected_map[item['path']]
        require(item['path'] not in seen, 'Duplicate graph file')
        require(len(raw) == target['bytes'] and sha(raw) == target['sha256'], 'Metadata body mismatch')
        seen.add(item['path'])
    for item in graph['large_file_info']:
        expected_item, observed = item['expected'], item['observed']
        require(expected_item == expected_map[observed['path']], 'Unexpected large metadata file')
        require(observed['path'] not in seen, 'Duplicate large metadata file')
        require(observed['size'] == expected_item['bytes'] and observed['sha256'] == expected_item['sha256'],
                'Large metadata identity mismatch')
        seen.add(observed['path'])
    require(seen == set(expected_map), 'Metadata graph incomplete')
    require(sum(item['bytes'] for item in expected) == 5728332, 'Metadata byte count')

    records = read_json(raw_root/'all39_RECORD.original.json.gz')
    require(len(records) == 39, 'Package RECORD count')
    record_maps = {}
    record_rows = 0
    for name, body in records.items():
        rows = list(csv.reader(io.StringIO(body)))
        record_rows += len(rows)
        require(all(len(row) == 3 for row in rows), 'Malformed RECORD row')
        require(len({row[0] for row in rows}) == len(rows), 'Duplicate RECORD path')
        record_maps[name] = {row[0]: row[1:] for row in rows}
    require(record_rows == 21139, 'RECORD row count')

    def check_record_item(record, relative, digest, size):
        stored_hash, stored_size = record_maps[record][relative]
        require(stored_hash.startswith('sha256='), 'Unsupported RECORD hash')
        encoded = stored_hash.removeprefix('sha256=')
        record_digest = base64.urlsafe_b64decode(encoded+'='*((-len(encoded)) % 4)).hex()
        require(record_digest == digest and int(stored_size) == size, 'Installed RECORD mismatch')

    native = read_json(raw_root/'decoder_native_full_info.original.json')
    require(len(native) == 84, 'Native file count')
    public_native = {item['relative_path']: item for item in admission['decoder_native_files']}
    require(len(public_native) == 84, 'Public native scope')
    native_paths = set()
    for item in native:
        target, observed = item['expected'], item['observed']
        relative = target['relative_path']
        require(relative not in native_paths and target == public_native[relative], 'Native duplicate/scope mismatch')
        require(observed['path'].endswith('/site-packages/'+relative), 'Native observed path mismatch')
        require(observed['size'] == target['bytes'] and observed['sha256'] == target['sha256'], 'Native identity mismatch')
        check_record_item(target['record'], relative, observed['sha256'], observed['size'])
        native_paths.add(relative)
    require(sum(item['expected']['bytes'] for item in native) == 175180473, 'Native byte count')

    metadata = read_json(raw_root/'package_METADATA.original.json')['files']
    wheels = read_json(raw_root/'package_WHEEL.original.json')
    require(len(metadata) == len(wheels) == 39, 'Package metadata read count')
    versions = {}
    for item in metadata+wheels:
        raw = checked_text(item)
        relative = item['path'].split('/site-packages/', 1)[1]
        record = relative.rsplit('/', 1)[0]+'/RECORD'
        check_record_item(record, relative, sha(raw), len(raw))
        if relative.endswith('/METADATA'):
            message = Parser().parsestr(raw.decode('utf-8'))
            name = message['Name'].lower().replace('_', '-')
            require(name not in versions, 'Duplicate package name')
            versions[name] = message['Version']
    require(versions == admission['environment']['packages'], 'Package name/version mismatch')
    python_info = read_json(raw_root/'python_file_info.original.json')
    require(python_info['sha256'] == admission['environment']['python_executable_sha256'], 'Python identity mismatch')
    require(python_info['size'] == admission['environment']['python_executable_bytes'], 'Python size mismatch')
    for name, expected_sha in [
        ('all39_RECORD.original.json.gz', admission['environment']['all39_RECORD_compressed_private_original_sha256']),
        ('graph_current_full_readback.json.gz', admission['metadata_graph']['compressed_private_original_readback_sha256'])]:
        require(sha((raw_root/name).read_bytes()) == expected_sha, 'Retained compressed original mismatch')
    require(admission['readonly_identity_preflight_passed'] and not admission['job_started']
            and not admission['native_decoder_executed'], 'Unexpected admission state')
    result = dict(schema='hepta.ndu.p16-root-readonly-admission-review.v1', passed=True,
        admission_sha256=sha(admission_path.read_bytes()), checker_sha256=sha(Path(__file__).read_bytes()),
        metadata_files=445, locally_rehashed_text_bodies=len(graph['small_files']),
        full_file_info_only=len(graph['large_file_info']), metadata_bytes=5728332,
        installed_RECORD_files=39, installed_RECORD_rows=record_rows,
        RECORD_bound_METADATA_and_WHEEL_files=78, observed_package_versions_match=True,
        installed_RECORD_bound_native_files=84, native_bytes=175180473,
        local_native_body_bytes_read=False, native_import_or_decode_performed=False,
        video_receipt_rechecked_here=False, atomic_remote_snapshot_claimed=False,
        independent_publisher_wheel_identity_claimed=False,
        scope='Independent arithmetic and identity checks of retained read-only tool receipts; actual P16 repeats source, metadata and original-media guards.')
    with output.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--admission', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.raw, args.admission, args.output)
