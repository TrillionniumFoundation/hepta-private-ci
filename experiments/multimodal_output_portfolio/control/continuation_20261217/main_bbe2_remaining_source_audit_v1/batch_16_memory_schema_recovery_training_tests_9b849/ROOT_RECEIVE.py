import hashlib
import json
from pathlib import Path


BASE = Path(__file__).resolve().parent
checks = 0


def check(value, label):
    global checks
    checks += 1
    if not value:
        raise AssertionError(label)


def read(name):
    return json.loads((BASE / name).read_text())


def verify(row):
    raw = (BASE / row['file']).read_bytes()
    check(len(raw) == row['bytes'], row['file'] + ' size')
    check(hashlib.sha256(raw).hexdigest() == row['sha256'], row['file'] + ' sha256')
    oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    check(oid == row['git_blob'], row['file'] + ' git identity')
    check(row['normal_full_fetch'] and row['full_content_equal'], row['file'] + ' normal original full fetch')
    return raw


delivery = read('DELIVERY.json')
payload = delivery['payload_files']
raw_rows = delivery['raw_source_files']
check(len(payload) == delivery['payload_count'] == 21, 'payload count')
check(len(raw_rows) == delivery['raw_source_count'] == 50, 'raw count')
for row in payload + raw_rows:
    verify(row)
check(sum(x['bytes'] for x in payload) == delivery['payload_total_bytes'] == 1038359, 'payload bytes')
check(sum(x['bytes'] for x in raw_rows) == delivery['raw_source_total_bytes'] == 696936, 'raw bytes')
sources = read('SOURCE_IDENTITIES.json')['files']
source_map = {r['path']: r for r in sources}
check(len(source_map) == 50, 'unique new paths')
segments = read('READ_SEGMENTS.json')
check(len(segments) == 123, 'complete segments')
for source in sources:
    raw = (BASE / 'sources' / source['path']).read_bytes()
    check(len(raw.splitlines()) == source['lines'], source['path'] + ' line count')
    check(source['semantic_read_complete'] and source['normal_full_git_fetch'] and source['local_exact'], source['path'] + ' completion')
    spans = sorted([s for s in segments if s['path'] == source['path']], key=lambda s: s['start_line'])
    next_line = 1
    for span in spans:
        check(span['start_line'] == next_line, source['path'] + ' contiguous credit')
        check(span['end_line'] >= span['start_line'], 'nonempty read')
        check(span['display_complete'] and span['model_read_complete'], 'no truncated credit')
        check(span['git_blob'] == source['git_blob'], 'same read blob')
        next_line = span['end_line'] + 1
    check(next_line == source['lines'] + 1, source['path'] + ' complete coverage')
check(sum(s['lines'] for s in sources) == 19424, 'raw line total')
rejected = read('REJECTED_READ_SEGMENTS.json')
check(len(rejected) == 1 and all(r['read_credit'] == 0 and not r['display_complete'] for r in rejected), 'rejected credit remains zero')
coverage = read('CURRENT_COVERAGE.json')
prior = json.loads((BASE.parent / 'batch_15_memory_owner_h7_runtime_9b849' / 'CURRENT_COVERAGE.json').read_text())
old_map = {r['path']: r['git_blob'] for r in prior['current_reviewed_files']}
new_map = {r['path']: r['git_blob'] for r in coverage['current_reviewed_files']}
check(len(old_map) == 743 and len(new_map) == 793, 'coverage totals')
check(set(source_map).isdisjoint(old_map), 'no duplicate new credit')
check(set(new_map) == set(old_map) | set(source_map), 'exact union')
check(all(new_map[p] == b for p, b in old_map.items()), 'unchanged inherited blobs')
check(all(new_map[p] == r['git_blob'] for p, r in source_map.items()), 'new blobs exact')
check(delivery['source_commit'] == '9b849ab60cb26677831b3fcac409317093e9585e', 'commit')
check(delivery['source_tree'] == '87bc796d1993c52fb13ebd1a45edd7b0cc446af2', 'tree')
out = {
    'schema': 'hepta.root.batch16.delivery-review.v1',
    'normal': True, 'checks': checks,
    'fixed_commit': delivery['source_commit'], 'fixed_tree': delivery['source_tree'],
    'payloads_verified': len(payload), 'payload_bytes': 1038359,
    'raw_files_verified': 50, 'raw_bytes': 696936, 'raw_lines': 19424,
    'accepted_full_read_segments': 123, 'rejected_truncated_segments_credit': 0,
    'previous_accepted_paths': 743, 'new_accepted_paths': 50, 'cumulative_accepted_paths': 793,
    'report_root_fullread_chunk': 'f9d4bd',
    'production_patch_in_this_batch': False, 'project_source_or_tests_executed': False,
    'whole_repository_audit_complete': False,
    'remaining_repository_class_counts': coverage['remaining_repository_class_counts'],
    'remaining_hepta_class_counts': coverage['remaining_hepta_class_counts'],
    'source_reader': 'Independent ROOT byte, read-span and set-union checks; semantic full-source reads performed by the audit agent and source report reviewed by ROOT.',
}
(BASE / 'ROOT_REVIEW.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(out, ensure_ascii=False))
