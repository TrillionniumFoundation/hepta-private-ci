"""Independent complete tar-byte retention review; no model import or new request."""

import argparse
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile
import time
import traceback

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-output-portfolio-456586c72ec9/sampled-media-cv-training-v1')
SOURCE = 'd78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09'
PROTOCOL = '5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4'
QUALIFICATION = '32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f'
REGISTRY = '1e7e4a0dfaf341d1af66158d55c75f27d997b98ef2985e5b2a64dd4d45edffc8'
SELECTION_ASSIGNMENT = 'fbf5ae066486f84da14c8cf0c3ee0e6b83dc8f776c030b30e7443329a941d059'


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for data in iter(lambda: stream.read(1048576), b''):
            h.update(data)
    return h.hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def write(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def verify_archive(role, index, row, assignment, assignment_pin, selection_pin, output):
    retpath = ROOT / role / f'shard-{index:02}.RETENTION.json'
    ret = json.loads(retpath.read_bytes())
    archive = ROOT / role / f'shard-{index:02}.tar.gz'
    require(ret['archive'] == str(archive) and archive.stat().st_size == ret['archive_bytes']
            and sha(archive) == ret['archive_sha256'], 'Archive digest, size or path differs')
    require(ret['scientific_success'] is True and ret['retention_success'] is True
            and ret['role'] == role and ret['index'] == index and ret['source_sha256'] == SOURCE
            and ret['qualification_sha256'] == QUALIFICATION, 'Retention identity or success differs')
    actual, docs, names = {}, {}, set()
    required = {'shard/ALL_FILES.json', 'shard/ENVELOPE.json', 'shard/scientific_result/RESULTS.json',
                'shard/scientific_result/PLAN.json', 'claim/CLAIM.json', 'claim/ADMISSION.json'}
    with tarfile.open(archive, 'r:gz') as stream:
        for member in stream:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and '..' not in path.parts and path.parts[0] in ('shard', 'claim')
                    and member.name not in names, 'Unsafe or duplicate archive member')
            names.add(member.name)
            if member.isdir():
                continue
            require(member.isfile() and not member.issym() and not member.islnk(), 'Nonregular archive member')
            capture = member.name in required or member.name.endswith(('/TRAJECTORY.json', '/AUDIT_CLOSE.json'))
            h, size, chunks = hashlib.sha256(), 0, []
            with stream.extractfile(member) as source:
                for data in iter(lambda: source.read(1048576), b''):
                    h.update(data)
                    size += len(data)
                    if capture:
                        require(size <= 16777216, 'Individual captured metadata exceeds 16 MiB')
                        chunks.append(data)
            require(size == member.size, 'Short archive member')
            actual[member.name] = {'bytes': size, 'sha256': h.hexdigest()}
            if capture:
                docs[member.name] = json.loads(b''.join(chunks))
    require(required <= set(docs), 'Required archived records missing')
    inventory = docs['shard/ALL_FILES.json']['files']
    expected = {'shard/' + r['path']: {'bytes': r['bytes'], 'sha256': r['sha256']} for r in inventory}
    observed = {k: v for k, v in actual.items() if k.startswith('shard/') and k != 'shard/ALL_FILES.json'}
    require(len(expected) == len(inventory) == ret['inventoried_files'] and expected == observed,
            'Inventory bytes differ, including additional or missing members')
    require(set(actual) == set(expected) | {'shard/ALL_FILES.json', 'claim/CLAIM.json', 'claim/ADMISSION.json'},
            'Unexpected claim or top-level archive files')
    canonical = {'role': role, 'index': index, 'start': row['start'], 'stop': row['stop'],
                 'requests': row['requests'], 'source_sha256': SOURCE, 'protocol_sha256': PROTOCOL,
                 'registry_sha256': REGISTRY, 'qualification_sha256': QUALIFICATION,
                 'assignment_sha256': assignment_pin, 'selection_sha256': selection_pin,
                 'case_population_sha256': row['case_population_sha256'], 'runtime': assignment['runtime']}
    pin = identity(canonical)
    claim, admission, envelope = docs['claim/CLAIM.json'], docs['claim/ADMISSION.json'], docs['shard/ENVELOPE.json']
    require(claim['canonical'] == canonical and claim['canonical_sha256'] == admission['canonical_sha256']
            == envelope['canonical_sha256'] == ret['canonical_sha256'] == pin, 'Canonical immutable claim differs')
    require(admission['canonical'] == envelope['canonical'] == canonical and envelope['scientific_success'] is True
            and envelope['returncode'] == 0, 'Original launch/result envelope differs')
    result = docs['shard/scientific_result/RESULTS.json']
    require(actual['shard/scientific_result/RESULTS.json']['sha256'] == ret['scientific_result_sha256']
            and result['status'] == 'complete_assigned_shard' and result['failure'] is None
            and result['start'] == row['start'] and result['stop'] == row['stop']
            and result['success_filter_used'] is False, 'Scientific result completeness differs')
    require(all(result[key] == row['requests'] for key in ('planned_requests', 'attempted_requests', 'returned_requests', 'sealed_rows')),
            'Returned population differs')
    requests = media = traces = failed = 0
    for name, value in docs.items():
        if not name.endswith('/TRAJECTORY.json'):
            continue
        parent = name.rsplit('/', 1)[0]
        artifacts = value['artifact_sha256']
        require(set(artifacts) <= {'text', 'image', 'audio', 'video'}, 'Unknown media modality')
        outputs = {k: v for k, v in actual.items() if k.startswith(parent + '/outputs/') and '/' not in k[len(parent + '/outputs/'): ]}
        observed_pins = collections.Counter(v['sha256'] for v in outputs.values())
        declared_pins = collections.Counter(artifacts.values())
        require(all(observed_pins[k] >= count for k, count in declared_pins.items()), 'Declared media bytes missing')
        if value['failure'] is None:
            require(set(artifacts) == {'text', 'image', 'audio', 'video'} and observed_pins == declared_pins,
                    'Successful request lacks exactly four declared media files')
        else:
            failed += 1
        require(docs[parent + '/AUDIT_CLOSE.json']['trajectory_sha256'] == actual[name]['sha256'], 'Audit-close pin differs')
        for trace in value['core_trace_files']:
            require(trace['path'] == f"CORE-{trace['action_index']:03d}.pt"
                    and actual[parent + '/' + trace['path']]['sha256'] == trace['sha256'], 'Core trace bytes differ')
            traces += 1
        requests += 1
        media += len(artifacts)
    require(requests == row['requests'] and failed == result['returned_episode_failures'], 'Trajectory or retained-failure population differs')
    folder = ROOT / role / f'shard-{index:02}'
    for name in ('ENVELOPE.json', 'ALL_FILES.json', 'scientific_result/RESULTS.json', 'scientific_result/PLAN.json'):
        require(sha(folder / name) == actual['shard/' + name]['sha256'], 'Live original metadata differs from archived bytes')
    write(output / f'shard-{index:02}-ARCHIVE_FILES.json', actual)
    return {'index': index, 'role': role, 'start': row['start'], 'stop': row['stop'], 'requests': requests,
            'media_hashes_verified': media, 'core_trace_hashes_verified': traces, 'returned_episode_failures': failed,
            'archive': str(archive), 'archive_sha256': ret['archive_sha256'], 'archive_bytes': ret['archive_bytes'],
            'regular_files': len(actual), 'uncompressed_bytes': sum(r['bytes'] for r in actual.values()),
            'retention_receipt_sha256': sha(retpath), 'canonical_sha256': pin,
            'scientific_result_sha256': ret['scientific_result_sha256'], 'actual_limits': envelope['actual_limits'],
            'host': envelope['host'], 'platform': envelope['platform'], 'start_utc': envelope['start_utc'],
            'stop_utc': envelope['stop_utc'], 'wall_seconds': envelope['wall_seconds']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--role', choices=('SELECTION', 'TEST'), required=True)
    parser.add_argument('--assignment-sha256', required=True)
    parser.add_argument('--selection-sha256')
    args = parser.parse_args()
    role = args.role
    output = ROOT / (role + '-independent-retention-v1')
    output.mkdir(exist_ok=False)
    reports, started = [], time.monotonic()
    try:
        path = ROOT / ('FROZEN_EVALUATION_ASSIGNMENT.json' if role == 'SELECTION' else 'FROZEN_TEST_EVALUATION_ASSIGNMENT.json')
        require(sha(path) == args.assignment_sha256, 'Assignment pin differs')
        assignment = json.loads(path.read_bytes())
        if role == 'SELECTION':
            require(args.assignment_sha256 == SELECTION_ASSIGNMENT and args.selection_sha256 is None, 'Original selection assignment differs')
        else:
            require(assignment['prior_selection_assignment_sha256'] == SELECTION_ASSIGNMENT
                    and assignment['selection_sha256'] == args.selection_sha256
                    and sha(ROOT / 'SELECTION-analysis/SELECTION.json') == args.selection_sha256,
                    'Actual complete frozen selection differs')
        n, width = (16, 2156) if role == 'SELECTION' else (32, 1760)
        require(len(assignment[role]) == n, 'Whole assigned shard population differs')
        for i, row in enumerate(assignment[role]):
            require((row['index'], row['start'], row['stop'], row['requests']) == (i, i * width, (i + 1) * width, width),
                    'Assigned contiguous population differs')
            report = verify_archive(role, i, row, assignment, args.assignment_sha256, args.selection_sha256, output)
            reports.append(report)
            print(json.dumps({'role': role, 'archive_verified': i, 'requests': report['requests']}), flush=True)
        result = {'schema': 'hepta.media-cv-evaluation-complete-archive-retention-review.v1', 'success': True,
                  'role': role, 'source_sha256': SOURCE, 'protocol_sha256': PROTOCOL, 'registry_sha256': REGISTRY,
                  'qualification_sha256': QUALIFICATION, 'assignment_sha256': args.assignment_sha256,
                  'selection_sha256': args.selection_sha256, 'archives': reports, 'complete_shards': n,
                  'actual_requests': sum(r['requests'] for r in reports),
                  'actual_media_hashes_verified': sum(r['media_hashes_verified'] for r in reports),
                  'all_archive_file_bytes_read': True, 'all_archives_downloaded_locally': False,
                  'new_scientific_requests': 0, 'new_optimizer_updates': 0,
                  'verification_wall_seconds': time.monotonic() - started}
        write(output / 'VERIFIED.json', result)
        print(json.dumps({'success': True, 'role': role, 'actual_requests': result['actual_requests'],
                          'verified_sha256': sha(output / 'VERIFIED.json')}), flush=True)
    except BaseException as exc:
        write(output / 'FAILED.json', {'success': False, 'exception': type(exc).__name__, 'message': str(exc),
                                      'traceback': traceback.format_exc(), 'completed_archive_reviews': reports,
                                      'new_scientific_requests': 0, 'new_optimizer_updates': 0})
        raise


if __name__ == '__main__':
    main()
