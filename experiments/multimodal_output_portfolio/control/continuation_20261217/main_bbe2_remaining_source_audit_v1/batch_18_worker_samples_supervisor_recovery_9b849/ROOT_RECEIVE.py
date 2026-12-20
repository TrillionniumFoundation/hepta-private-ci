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
check(len(remote) == 74094, 'normal Git delivery size')
check(hashlib.sha256(remote).hexdigest() == 'd64c098aa987febc2f01f48ec22f843bdc0c7806eb69bea4ad6d3fea4e8b8e70', 'normal Git delivery hash')
check(remote == (BASE / 'DELIVERY.json').read_bytes(), 'full normal Git content equals local delivery')
delivery = json.loads(remote)
payload = delivery['payload_files']
raw_rows = delivery['raw_source_files']
check(len(payload) == delivery['payload_count'] == 25, 'payload count')
check(len(raw_rows) == delivery['raw_source_count'] == 50, 'raw count')
for row in payload + raw_rows:
    verify(row)
check(sum(x['bytes'] for x in payload) == delivery['payload_total_bytes'] == 1263854, 'payload bytes')
check(sum(x['bytes'] for x in raw_rows) == delivery['raw_source_total_bytes'] == 712143, 'raw bytes')
sources = read('SOURCE_IDENTITIES.json')['files']
source_map = {r['path']: r for r in sources}
check(len(source_map) == 50, 'unique new paths')
check(set(source_map) == {r['path'] for r in raw_rows}, 'exact delivered raw source set')
segments = read('READ_SEGMENTS.json')
check(len(segments) == 106 and len({s['id'] for s in segments}) == 106, 'unique complete segments')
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
check(sum(s['lines'] for s in sources) == 19503, 'raw line total')
rejected = read('REJECTED_READ_SEGMENTS.json')
check(len(rejected) == 1 and all(r['read_credit'] == 0 and not r['display_complete'] for r in rejected), 'rejected credit remains zero')
check(rejected[0]['id'] not in {s['id'] for s in segments}, 'rejected segment excluded')
replacements = sorted([s for s in segments if s['path'] == rejected[0]['path']], key=lambda s: s['start_line'])
check([s['id'] for s in replacements] == ['b18r051', 'b18r052'], 'explicit replacement pair')
check(replacements[0]['start_line'] <= rejected[0]['start_line'] and replacements[-1]['end_line'] >= rejected[0]['end_line'], 'replacement pair covers rejected range')
fetches = read('SOURCE_FETCH_PROOF.json')['files']
check(len(fetches) == 50 and {r['path'] for r in fetches} == set(source_map), 'original fetch set')
for row in fetches:
    check(row['normal_tool_return'] and not row['isError'] and row['full_content_received'] and row['full_content_equal_materialized_source'], 'normal complete original fetch')
    check(row['git_blob'] == source_map[row['path']]['git_blob'] and row['sha256'] == source_map[row['path']]['sha256'], 'same original identity')
coverage = read('CURRENT_COVERAGE.json')
check(coverage['prior_root_review_git_blob'] == 'c76fff8397046dc8ae2e3e638bdd58410a04400b', 'exact accepted predecessor receipt')
prior = json.loads((BASE.parent / 'batch_17_learning_ledger_compact_consumers_9b849' / 'CURRENT_COVERAGE.json').read_text())
prior_review = json.loads((BASE.parent / 'batch_17_learning_ledger_compact_consumers_9b849' / 'ROOT_REVIEW.json').read_text())
check(prior_review['normal'] and prior_review['cumulative_accepted_paths'] == 843, 'prior ROOT acceptance')
old_map = {r['path']: r['git_blob'] for r in prior['current_reviewed_files']}
new_map = {r['path']: r['git_blob'] for r in coverage['current_reviewed_files']}
check(len(old_map) == 843 and len(new_map) == 893, 'coverage totals')
check(set(source_map).isdisjoint(old_map), 'no duplicate new credit')
check(set(new_map) == set(old_map) | set(source_map), 'exact union')
check(all(new_map[p] == b for p, b in old_map.items()), 'unchanged inherited blobs')
check(all(new_map[p] == r['git_blob'] for p, r in source_map.items()), 'new blobs exact')
check(delivery['source_commit'] == '9b849ab60cb26677831b3fcac409317093e9585e', 'commit')
check(delivery['source_tree'] == '87bc796d1993c52fb13ebd1a45edd7b0cc446af2', 'tree')
out = {
    'schema': 'hepta.root.batch18.delivery-review.v1',
    'normal': True, 'checks': checks,
    'fixed_commit': delivery['source_commit'], 'fixed_tree': delivery['source_tree'],
    'payloads_verified': len(payload), 'payload_bytes': 1263854,
    'raw_files_verified': 50, 'raw_bytes': 712143, 'raw_lines': 19503,
    'accepted_full_read_segments': 106, 'rejected_truncated_segments_credit': 0,
    'previous_accepted_paths': 843, 'new_accepted_paths': 50, 'cumulative_accepted_paths': 893,
    'report_root_fullread_git_blob': '1c17f00b61596cc244d220315697ebde89371739',
    'production_patch_in_this_batch': False, 'project_source_or_tests_executed': False,
    'whole_repository_audit_complete': False,
    'remaining_repository_class_counts': coverage['remaining_repository_class_counts'],
    'remaining_hepta_class_counts': coverage['remaining_hepta_class_counts'],
    'source_reader': 'Independent ROOT byte, read-span and set-union checks; semantic full-source reads performed by the audit agent and source report reviewed by ROOT.',
}
with (BASE / 'ROOT_REVIEW.json').open('x') as stream:
    stream.write(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(out, ensure_ascii=False))
