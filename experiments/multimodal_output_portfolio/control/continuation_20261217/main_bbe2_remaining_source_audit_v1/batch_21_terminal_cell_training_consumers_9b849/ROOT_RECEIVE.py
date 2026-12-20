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
    check(len(raw) == row['bytes'], row.get('path', row.get('file')) + ' size')
    check(hashlib.sha256(raw).hexdigest() == row['sha256'], row.get('path', row.get('file')) + ' sha256')
    oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    check(oid == row['git_blob'], row.get('path', row.get('file')) + ' git identity')
    if 'normal_fullfetch' in row:
        check(row['normal_create'] and row['normal_fullfetch'] and row['full_text_equal'], row.get('path', row.get('file')) + ' normal payload full fetch')
    return raw


remote = (BASE / 'ROOT_GIT_DELIVERY.json').read_bytes()
check(len(remote) == 91118, 'normal Git delivery size')
check(hashlib.sha256(remote).hexdigest() == 'b4c0a57e6d0b2ba154854c7a65ea57a245cea7b7dfc0147152c57c2c9a7864ec', 'normal Git delivery hash')
check(remote == (BASE / 'DELIVERY.json').read_bytes(), 'full normal Git content equals local delivery')
delivery = json.loads(remote)
payload = delivery['payload_files']
raw_rows = delivery['raw_source_files']
check(len(payload) == delivery['payload_count'] == 29, 'payload count')
check(len(raw_rows) == delivery['raw_source_count'] == 50, 'raw count')
for row in payload + raw_rows:
    verify(row)
check(sum(x['bytes'] for x in payload) == delivery['payload_total_bytes'] == 1608095, 'payload bytes')
check(sum(x['bytes'] for x in raw_rows) == delivery['raw_source_total_bytes'] == 677629, 'raw bytes')
sources = read('SOURCE_IDENTITIES.json')['files']
source_map = {r['path']: r for r in sources}
check(len(source_map) == 50, 'unique new paths')
check(set(source_map) == {r['path'] for r in raw_rows}, 'exact delivered raw source set')
segments = read('READ_SEGMENTS.json')
check(len(segments) == 122 and len({s['id'] for s in segments}) == 122, 'unique complete segments')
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
check(sum(s['lines'] for s in sources) == 19069, 'raw line total')
rejected = read('REJECTED_READ_SEGMENTS.json')
check(len(rejected) == 2 and all(r['read_credit'] == 0 and not r['display_complete'] for r in rejected), 'rejected credit remains zero')
for rejected_span in rejected:
    check(rejected_span['id'] not in {x['id'] for x in segments}, 'rejected identity excluded')
    selected = sorted([x for x in segments if x['id'] in rejected_span['replacements']], key=lambda x:x['start_line'])
    check(len(selected) == 3, 'all three complete replacements')
    check(all(x['path'] == rejected_span['path'] and x['git_blob'] == rejected_span['git_blob'] for x in selected), 'same replacement source')
    check(selected[0]['start_line'] <= rejected_span['start_line'] and selected[-1]['end_line'] >= rejected_span['end_line'], 'replacement range covers rejected range')
    check(all(left['end_line']+1 == right['start_line'] for left,right in zip(selected,selected[1:])), 'replacement union has no gap')
fetches = read('SOURCE_FETCH_PROOF.json')['files']
check(len(fetches) == 50 and {r['path'] for r in fetches} == set(source_map), 'original fetch set')
for row in fetches:
    check(row['normal_tool_return'] and not row['isError'] and row['full_content_received'] and row['full_content_equal_materialized_source'], 'normal complete original fetch')
    check(row['git_blob'] == source_map[row['path']]['git_blob'] and row['sha256'] == source_map[row['path']]['sha256'], 'same original identity')
coverage = read('CURRENT_COVERAGE.json')
check(coverage['prior_root_review_git_blob'] == 'd92166904060ad11e89e7393031071db6889e47b', 'exact accepted predecessor receipt')
prior = json.loads((BASE.parent / 'batch_20_native_agentd_learning_consumers_9b849' / 'CURRENT_COVERAGE.json').read_text())
prior_review = json.loads((BASE.parent / 'batch_20_native_agentd_learning_consumers_9b849' / 'ROOT_REVIEW.json').read_text())
check(prior_review['normal'] and prior_review['cumulative_accepted_paths'] == 993, 'prior ROOT acceptance')
old_map = {r['path']: r['git_blob'] for r in prior['current_reviewed_files']}
new_map = {r['path']: r['git_blob'] for r in coverage['current_reviewed_files']}
check(len(old_map) == 993 and len(new_map) == 1043, 'coverage totals')
check(set(source_map).isdisjoint(old_map), 'no duplicate new credit')
check(set(new_map) == set(old_map) | set(source_map), 'exact union')
check(all(new_map[p] == b for p, b in old_map.items()), 'unchanged inherited blobs')
check(all(new_map[p] == r['git_blob'] for p, r in source_map.items()), 'new blobs exact')
check(delivery['source_commit'] == '9b849ab60cb26677831b3fcac409317093e9585e', 'commit')
check(delivery['source_tree'] == '87bc796d1993c52fb13ebd1a45edd7b0cc446af2', 'tree')
out = {
    'schema': 'hepta.root.batch21.delivery-review.v1',
    'normal': True, 'checks': checks,
    'fixed_commit': delivery['source_commit'], 'fixed_tree': delivery['source_tree'],
    'payloads_verified': len(payload), 'payload_bytes': 1608095,
    'raw_files_verified': 50, 'raw_bytes': 677629, 'raw_lines': 19069,
    'accepted_full_read_segments': 122, 'rejected_truncated_segments_credit': 0,
    'previous_accepted_paths': 993, 'new_accepted_paths': 50, 'cumulative_accepted_paths': 1043,
    'report_root_fullread_git_blob': '9e273ca35342ffe74e7d77f7dc1d22888fe42c42',
    'production_patch_in_this_batch': False, 'project_source_or_tests_executed': False,
    'whole_repository_audit_complete': False,
    'remaining_repository_class_counts': coverage['remaining_repository_class_counts'],
    'remaining_hepta_class_counts': coverage['remaining_hepta_class_counts'],
    'source_reader': 'Independent ROOT byte, read-span and set-union checks; semantic full-source reads performed by the audit agent and source report reviewed by ROOT.',
}
with (BASE / 'ROOT_REVIEW.json').open('x') as stream:
    stream.write(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(out, ensure_ascii=False))
