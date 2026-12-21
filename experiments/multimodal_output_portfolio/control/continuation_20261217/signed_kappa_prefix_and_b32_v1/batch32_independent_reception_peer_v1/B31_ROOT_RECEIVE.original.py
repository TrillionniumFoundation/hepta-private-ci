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
    path = Path(row['local_path']) if 'local_path' in row else BASE / row['file']
    check(path.resolve().is_relative_to(BASE.resolve()), 'payload path remains in batch')
    raw = path.read_bytes()
    label = row.get('path', row.get('file'))
    check(len(raw) == row['bytes'], label + ' size')
    check(hashlib.sha256(raw).hexdigest() == row['sha256'], label + ' sha256')
    oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    check(oid == row['git_blob'], label + ' Git identity')
    if 'normal_fullfetch' in row:
        check(row['normal_create'] and row['normal_fullfetch'] and row['full_text_equal'], label + ' full-fetch receipt')
    return raw

remote = (BASE / 'ROOT_GIT_DELIVERY_CONTENT.json').read_bytes()
check(len(remote) == 73885, 'normal Git delivery size')
check(hashlib.sha256(remote).hexdigest() == '29b1a2fa558c17f56b0688131d09d65dd7591bb9b0679e7f45510f8d6027b596', 'normal Git delivery hash')
check(remote == (BASE / 'DELIVERY.json').read_bytes(), 'Git content equals locally restored canonical delivery')
delivery = json.loads(remote)
payload = delivery['payload_files']
raw_rows = delivery['raw_source_files']
check(len(payload) == delivery['payload_count'] == 40, 'payload count')
check(len(raw_rows) == delivery['raw_source_count'] == 50, 'raw count')
for row in payload + raw_rows:
    verify(row)
check(sum(x['bytes'] for x in payload) == delivery['payload_total_bytes'] == 2949461, 'payload bytes')
check(sum(x['bytes'] for x in raw_rows) == delivery['raw_source_total_bytes'] == 626236, 'raw bytes')
sources = read('SOURCE_IDENTITIES.json')['files']
source_map = {r['path']: r for r in sources}
check(len(source_map) == 50, 'unique new paths')
check(set(source_map) == {r['path'] for r in raw_rows}, 'exact raw source set')
segments = read('READ_SEGMENTS.json')
check(len(segments) == 135 and len({s['id'] for s in segments}) == 135, 'unique complete segments')
check({s['path'] for s in segments} == set(source_map), 'all credited segment sources are in batch')
for source in sources:
    raw = (BASE / 'sources' / source['path']).read_bytes()
    check(hashlib.sha256(raw).hexdigest() == source['sha256'], source['path'] + ' source bytes')
    check(next(r['git_blob'] for r in raw_rows if r['path'] == source['path']) == source['git_blob'], 'raw blob agrees')
    check(len(raw.splitlines()) == source['lines'], source['path'] + ' line count')
    check(source['semantic_read_complete'] and source['normal_full_git_fetch'] and source['local_exact'], source['path'] + ' completed source evidence')
    spans = sorted([s for s in segments if s['path'] == source['path']], key=lambda s: s['start_line'])
    check(set(source['read_ids']) == {s['id'] for s in spans}, 'source read IDs equal complete ledger')
    check(sorted(source['read_ranges']) == [[s['start_line'], s['end_line']] for s in spans], 'source read ranges equal complete ledger')
    next_line = 1
    for span in spans:
        check(span['start_line'] == next_line, source['path'] + ' contiguous credit')
        check(span['end_line'] >= span['start_line'], 'nonempty read')
        check(span['display_complete'] and not span['complete_display_pending'] and span['read_credit'] == 1, 'complete display credited exactly once')
        check(span['git_blob'] == source['git_blob'], 'same read blob')
        piece = b''.join(raw.splitlines(keepends=True)[span['start_line'] - 1:span['end_line']])
        check(len(piece) == span['range_bytes'], 'actual source slice length')
        check(hashlib.sha256(piece).hexdigest() == span['range_sha256'], 'actual source slice hash')
        next_line = span['end_line'] + 1
    check(next_line == source['lines'] + 1, source['path'] + ' complete full-source coverage')
check(sum(s['lines'] for s in sources) == delivery['raw_source_total_lines'] == 17785, 'raw line total')
rejected = read('REJECTED_READ_SEGMENTS.json')
check(len(rejected['rejected']) == 4 and rejected['total_credit'] == 0, 'four rejected displays retain zero credit')
by_id = {x['id']: x for x in segments}
check(sum(len(v) for v in rejected['exact_replacements'].values()) == 9, 'nine complete replacement segments')
check(set(rejected['exact_replacements']) == {r['id'] for r in rejected['rejected']}, 'all rejected IDs have replacement mapping')
for row in rejected['rejected']:
    check(row['read_credit'] == 0 and row['display_complete'] is False and row['complete_display_pending'] is False and 'display_rejected' not in row and bool(row['rejection_reason']), 'rejected display has no credit')
    check(row['id'] not in by_id, 'rejected ID not in accepted ledger')
    replacement_ids = rejected['exact_replacements'][row['id']]
    check(row['replaced_by'] == replacement_ids, 'explicit per-row replacements agree with exact map')
    check(bool(replacement_ids) and len(set(replacement_ids)) == len(replacement_ids), 'nonempty unique complete replacements')
    replacements = sorted([by_id[x] for x in replacement_ids], key=lambda x: x['start_line'])
    next_line = row['start_line']
    raw = (BASE / 'sources' / row['path']).read_bytes()
    pieces = []
    for replacement in replacements:
        check(replacement['path'] == row['path'] and replacement['git_blob'] == row['git_blob'], 'same replacement source and blob')
        check(replacement['start_line'] == next_line and replacement['end_line'] <= row['end_line'], 'replacement spans are contiguous within rejected range')
        pieces.append(b''.join(raw.splitlines(keepends=True)[replacement['start_line'] - 1:replacement['end_line']]))
        next_line = replacement['end_line'] + 1
    combined = b''.join(pieces)
    check(next_line == row['end_line'] + 1, 'complete exact rejected range replaced')
    check(len(combined) == row['range_bytes'] and hashlib.sha256(combined).hexdigest() == row['range_sha256'], 'combined replacement bytes equal original exact range')

fetches = read('SOURCE_FETCH_PROOF.json')
check(len(fetches) == 50 and {r['path'] for r in fetches} == set(source_map), 'original fetch set')
for row in fetches:
    check(row['normal_full_git_fetch'], 'normal complete original fetch')
    check(all(row[k] == source_map[row['path']][k] for k in ('bytes','lines','git_blob','sha256')), 'original fetch identity matches independently checked source')
coverage = read('CURRENT_COVERAGE.json')
check(coverage['prior_root_review_git_blob'] == 'c2a1eaa837ffe23b9fe512c9848173700f25e3c4', 'exact accepted predecessor receipt')
prior_dir = BASE.parent / 'batch_30_matrixd_agentd_adapter_consumers_9b849'
prior = json.loads((prior_dir / 'CURRENT_COVERAGE.json').read_text())
prior_review = json.loads((prior_dir / 'ROOT_REVIEW.json').read_text())
check(prior_review['normal'] and prior_review['cumulative_accepted_paths'] == 1493, 'prior ROOT acceptance')
old_map = {r['path']: r['git_blob'] for r in prior['current_reviewed_files']}
new_map = {r['path']: r['git_blob'] for r in coverage['current_reviewed_files']}
check(len(old_map) == 1493 and len(new_map) == coverage['current_reviewed_path_count'] == 1543, 'coverage totals')
check(set(source_map).isdisjoint(old_map), 'no duplicate new credit')
check(set(new_map) == set(old_map) | set(source_map), 'exact union')
check(all(new_map[p] == b for p, b in old_map.items()), 'unchanged inherited blobs')
check(all(new_map[p] == r['git_blob'] for p, r in source_map.items()), 'new blobs exact')
check(delivery['source_commit'] == coverage['source_commit'] == '9b849ab60cb26677831b3fcac409317093e9585e', 'fixed commit')
check(delivery['source_tree'] == coverage['source_tree'] == '87bc796d1993c52fb13ebd1a45edd7b0cc446af2', 'fixed tree')
out = {
    'schema': 'hepta.root.batch31.delivery-review.v1',
    'normal': True, 'checks': checks,
    'predecessor_batch_failure_preserved': True,
    'author_metadata_predecessor_failure': delivery['metadata_failed_predecessor'],
    'fixed_commit': delivery['source_commit'], 'fixed_tree': delivery['source_tree'],
    'payloads_verified': len(payload), 'payload_bytes': 2949461,
    'raw_files_verified': 50, 'raw_bytes': 626236, 'raw_lines': 17785,
    'accepted_full_read_segments': 135, 'rejected_truncated_segments': 4, 'rejected_truncated_segments_credit': 0,
    'previous_accepted_paths': 1493, 'new_accepted_paths': 50, 'cumulative_accepted_paths': 1543,
    'report_root_fullread_git_blob': '6b40811218100eb79cfe2875a8b7924905bc48ef',
    'production_patch_in_this_batch': False, 'project_source_or_tests_executed': False,
    'whole_repository_audit_complete': False,
    'remaining_repository_class_counts': coverage['remaining_repository_class_counts'],
    'remaining_hepta_class_counts': coverage['remaining_hepta_class_counts'],
    'source_reader': 'Independent ROOT byte, read-span and set-union checks; semantic full-source reads performed by the audit agent and complete report read by ROOT.',
}
with (BASE / 'ROOT_REVIEW.json').open('x') as stream:
    stream.write(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(out, ensure_ascii=False))
