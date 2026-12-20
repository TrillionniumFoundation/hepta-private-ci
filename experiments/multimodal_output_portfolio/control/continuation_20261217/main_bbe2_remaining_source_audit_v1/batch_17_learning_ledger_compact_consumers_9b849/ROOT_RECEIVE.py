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
    path = Path(row['local_path'])
    check(path.resolve().is_relative_to(BASE.resolve()), 'payload path remains in batch')
    raw = path.read_bytes()
    check(len(raw) == row['bytes'], row['path'] + ' size')
    check(hashlib.sha256(raw).hexdigest() == row['sha256'], row['path'] + ' sha256')
    oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    check(oid == row['git_blob'], row['path'] + ' git identity')
    if 'normal_full_fetch' in row:
        check(row['normal_full_fetch'] and row['full_content_equal'], row['path'] + ' normal original full fetch')
    return raw


remote = (BASE / 'ROOT_GIT_DELIVERY.json').read_bytes()
check(len(remote) == 61280, 'normal Git delivery size')
check(hashlib.sha256(remote).hexdigest() == '2b8c4ee3dad1290f55cb9904de2ac2c78abfd2b03addd8443e4e19cbb21458d1', 'normal Git delivery hash')
check(remote == (BASE / 'DELIVERY.json').read_bytes(), 'full normal Git content equals local delivery')
delivery = json.loads(remote)
payload = delivery['payload_files']
raw_rows = delivery['raw_source_files']
check(len(payload) == delivery['payload_count'] == 24, 'payload count')
check(len(raw_rows) == delivery['raw_source_count'] == 50, 'raw count')
for row in payload + raw_rows:
    verify(row)
check(sum(x['bytes'] for x in payload) == delivery['payload_total_bytes'] == 1148311, 'payload bytes')
check(sum(x['bytes'] for x in raw_rows) == delivery['raw_source_total_bytes'] == 937346, 'raw bytes')
sources = read('SOURCE_IDENTITIES.json')['files']
source_map = {r['path']: r for r in sources}
check(len(source_map) == 50, 'unique new paths')
check(set(source_map) == {r['path'] for r in raw_rows}, 'exact delivered raw source set')
segments = read('READ_SEGMENTS.json')
check(len(segments) == 140, 'complete segments')
for source in sources:
    raw = (BASE / 'sources' / source['path']).read_bytes()
    check(hashlib.sha256(raw).hexdigest() == source['sha256'], source['path'] + ' source identity bytes')
    check(next(r['git_blob'] for r in raw_rows if r['path'] == source['path']) == source['git_blob'], 'source identity agrees with delivered blob')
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
check(sum(s['lines'] for s in sources) == 25565, 'raw line total')
rejected = read('REJECTED_READ_SEGMENTS.json')
check(len(rejected) == 1 and all(r['read_credit'] == 0 and not r['display_complete'] for r in rejected), 'rejected credit remains zero')
check(rejected[0]['id'] not in {s['id'] for s in segments}, 'rejected segment excluded')
replacement = next(s for s in segments if s['id'] == rejected[0]['replacement_segment'])
check(replacement['path'] == rejected[0]['path'] and replacement['start_line'] <= rejected[0]['start_line'] and replacement['end_line'] >= rejected[0]['end_line'], 'replacement covers full rejected range')
coverage = read('CURRENT_COVERAGE.json')
prior = json.loads((BASE.parent / 'batch_16_memory_schema_recovery_training_tests_9b849' / 'CURRENT_COVERAGE.json').read_text())
prior_review = json.loads((BASE.parent / 'batch_16_memory_schema_recovery_training_tests_9b849' / 'ROOT_REVIEW.json').read_text())
check(prior_review['normal'] and prior_review['cumulative_accepted_paths'] == 793, 'prior ROOT acceptance')
old_map = {r['path']: r['git_blob'] for r in prior['current_reviewed_files']}
new_map = {r['path']: r['git_blob'] for r in coverage['current_reviewed_files']}
check(len(old_map) == 793 and len(new_map) == 843, 'coverage totals')
check(set(source_map).isdisjoint(old_map), 'no duplicate new credit')
check(set(new_map) == set(old_map) | set(source_map), 'exact union')
check(all(new_map[p] == b for p, b in old_map.items()), 'unchanged inherited blobs')
check(all(new_map[p] == r['git_blob'] for p, r in source_map.items()), 'new blobs exact')
check(delivery['source_commit'] == '9b849ab60cb26677831b3fcac409317093e9585e', 'commit')
check(delivery['source_tree'] == '87bc796d1993c52fb13ebd1a45edd7b0cc446af2', 'tree')
out = {
    'schema': 'hepta.root.batch17.delivery-review.v1',
    'normal': True, 'checks': checks,
    'fixed_commit': delivery['source_commit'], 'fixed_tree': delivery['source_tree'],
    'payloads_verified': len(payload), 'payload_bytes': 1148311,
    'raw_files_verified': 50, 'raw_bytes': 937346, 'raw_lines': 25565,
    'accepted_full_read_segments': 140, 'rejected_truncated_segments_credit': 0,
    'previous_accepted_paths': 793, 'new_accepted_paths': 50, 'cumulative_accepted_paths': 843,
    'report_root_fullread_git_blob': '4c0ea1b41b8df44af37dc919b52d08d60838b2cd',
    'production_patch_in_this_batch': False, 'project_source_or_tests_executed': False,
    'whole_repository_audit_complete': False,
    'remaining_repository_class_counts': coverage['remaining_repository_class_counts'],
    'remaining_hepta_class_counts': coverage['remaining_hepta_class_counts'],
    'source_reader': 'Independent ROOT byte, read-span and set-union checks; semantic full-source reads performed by the audit agent and source report reviewed by ROOT.',
}
(BASE / 'ROOT_REVIEW.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(out, ensure_ascii=False))
