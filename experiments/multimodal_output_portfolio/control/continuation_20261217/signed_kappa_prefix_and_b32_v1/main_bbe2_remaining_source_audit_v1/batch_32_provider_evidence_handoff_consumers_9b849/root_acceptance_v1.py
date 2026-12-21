"""ROOT metadata acceptance of already-read B32 sources; no project imports."""
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac')
HERE = Path(__file__).resolve().parent
PEER = BASE / 'batch32_independent_reception_peer_v1'
CHECKS = 0

def need(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(label)

def read(path):
    return json.loads(Path(path).read_bytes())

def identity(path, expected):
    data = Path(path).read_bytes()
    actual = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
              'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()}
    for key in actual:
        need(actual[key] == expected[key], str(path) + ':' + key)
    return data

def index(rows):
    result = {row['path']: row for row in rows}
    need(len(result) == len(rows), 'unique paths')
    return result

def pairs(rows):
    return {(row['path'], row['git_blob']) for row in rows}

def publish_local(name, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()
    path = HERE / name
    if path.exists():
        need(path.read_bytes() == data, 'existing receipt immutable')
    else:
        with path.open('xb') as handle:
            handle.write(data)
    return {'name': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()}

delivery = read(HERE / 'DELIVERY.json')
peer_delivery = read(PEER / 'DELIVERY.json')
need(len(delivery['payload_files']) == 36, 'B32 payload count')
need(len(peer_delivery['payloads']) == 14, 'peer payload count')
for row in delivery['payload_files']:
    identity(HERE / row['file'], row)
    need(row['normal_create'] and row['normal_full_fetch'], 'normal author Git provenance')
for row in peer_delivery['payloads']:
    identity(PEER / row['name'], row)
    need(row['normal_create'] and row['normal_complete_fetch_equal'], 'normal peer Git provenance')
need(sum(row['bytes'] for row in delivery['payload_files']) == 2961016, 'author payload bytes')
need(sum(row['bytes'] for row in peer_delivery['payloads']) == 627345, 'peer payload bytes')
postimages = read(PEER / 'actual_one/INPUT_POSTIMAGES.json')
need(len(postimages) == 96, 'peer complete input postimages')
for path, pin in postimages.items():
    identity(path, pin)

coverage = read(HERE / 'CURRENT_COVERAGE.json')
ledger = read(HERE / 'READ_LEDGER.json')
source_rows = coverage['new_full_read_files']
need(len(source_rows) == 50, 'new full source count')
need(ledger['complete'] == 201 and len(ledger['rejected']) == 4 and ledger['rejected_credit'] == 0,
     'complete reads and rejected credit')
ledger_index = {row['id']: row for row in ledger['rows']}
need(len(ledger_index) == 205, 'distinct original display records')
total_bytes = total_lines = 0
for row in source_rows:
    raw = identity(row['local_path'], row)
    lines = raw.splitlines(keepends=True)
    need(len(lines) == row['lines'], 'full line count')
    need(row['normal_full_git_fetch'] and row['semantic_read_complete'] and row['read_credit'] == 1,
         'author full semantic reading admitted')
    seen = set()
    for read_id in row['read_ids']:
        segment = ledger_index[read_id]
        need(segment['display_complete'] and segment['read_credit'] == 1, 'accepted complete segment')
        need(segment['path'] == row['path'] and segment['git_blob'] == row['git_blob'], 'segment identity')
        first, last = segment['start_line'], segment['end_line']
        need(1 <= first <= last <= len(lines), 'segment bounds')
        part = b''.join(lines[first - 1:last])
        need(len(part) == segment['range_bytes'], 'segment bytes')
        need(hashlib.sha256(part).hexdigest() == segment['range_sha256'], 'segment SHA')
        seen.update(range(first, last + 1))
    need(seen == set(range(1, len(lines) + 1)), 'complete line union')
    total_bytes += len(raw)
    total_lines += len(lines)
need(total_bytes == 953728 and total_lines == 25951, 'raw totals')
for row in ledger['rejected']:
    need(not row['display_complete'] and row['read_credit'] == 0, 'rejected segment contributes zero')
    replacements = [ledger_index[key] for key in row['replaced_by']]
    covered = set()
    for replacement in replacements:
        need(replacement['display_complete'] and replacement['read_credit'] == 1, 'replacement accepted')
        need(replacement['path'] == row['path'], 'replacement path')
        covered.update(range(replacement['start_line'], replacement['end_line'] + 1))
    need(set(range(row['start_line'], row['end_line'] + 1)) <= covered, 'rejected interval replaced fully')

prior_root = read(HERE / 'predecessor/ROOT_REVIEW.json')
prior_transfer = read(HERE / 'predecessor/ROOT_DD25_TRANSFER_REVIEW.json')
need(prior_root['normal'] and prior_root['cumulative_accepted_paths'] == 1543, 'formal fixed predecessor')
need(prior_transfer['normal'] and prior_transfer['current_accepted_live_paths'] == 1545, 'formal live predecessor')
transfer = read(HERE / 'DD25_SAME_BLOB_TRANSFER.json')
prior_pin = transfer['root_prior_dd25_coverage']
prior = json.loads(identity(prior_pin['file'], prior_pin))
fixed = index(coverage['current_reviewed_files'])
old_live = index(prior['current_reviewed_files'])
new = index(source_rows)
need(len(fixed) == 1593 and len(old_live) == 1545 and len(new) == 50, 'candidate counts')
need(not (new.keys() & old_live.keys()), 'new paths absent in accepted live predecessor')
need(pairs(transfer['new_paths']) == pairs(source_rows), 'unchanged DD25 transfer identities')
live_rows = list(old_live.values()) + source_rows
live = index(live_rows)
need(len(live) == 1595, 'live candidate union')
unions = read(PEER / 'actual_one/VERIFIED_UNIONS.json')
need(pairs(list(fixed.values())) == pairs(unions['fixed']['rows']), 'independent fixed union agreement')
need(pairs(live_rows) == pairs(unions['dd25']['rows']), 'independent live union agreement')
result = read(PEER / 'actual_one/RESULT.json')
need(result['normal'] and result['checks'] == 172742 and result['all_input_postimages_equal'],
     'normal independent receiver original result')
need(result['project_tests_models_solvers_H_ref_calls'] == 0, 'metadata only')
need(result['verified_candidate_fixed'] == 1593 and result['verified_candidate_dd25'] == 1595,
     'independent candidate counts')

fixed_receipt = {
    'schema': 'hepta.root.batch32.delivery-review.v1', 'normal': True, 'checks': CHECKS,
    'fixed_commit': coverage['source_commit'], 'fixed_tree': coverage['source_tree'],
    'delivery_git_blob': '118b3c24f5d85ce10f09f2049b48e46d20c6ca9d',
    'independent_peer_delivery_git_blob': '078705afd9b21767846a4b9f096b42badcf4635d',
    'independent_receiver_result_git_blob': '3e789e844f73ee73a47ebbdd53c5163082909e48',
    'independent_receiver_checks': 172742, 'payloads_verified': 36, 'payload_bytes': 2961016,
    'independent_peer_payloads_verified': 14, 'independent_peer_payload_bytes': 627345,
    'input_postimages_verified': 96, 'raw_files_verified': 50, 'raw_bytes': total_bytes,
    'raw_lines': total_lines, 'accepted_full_read_segments': 201,
    'rejected_truncated_segments': 4, 'rejected_truncated_segments_credit': 0,
    'previous_accepted_paths': 1543, 'new_accepted_paths': 50, 'cumulative_accepted_paths': 1593,
    'report_root_fullread_git_blob': '2c084eb76dec8af7d2f36064161fdb403d99b57b',
    'peer_report_root_fullread_git_blob': '322fd2f567cd9e6521abf749ea2cad036b87caaa',
    'source_reader': 'P full semantic source reads; ROOT full report and peer report reads plus independent byte, complete-range, immutable postimage and union checks. T independently checked metadata and selected source findings.',
    'production_patch_in_this_batch': False, 'project_source_or_tests_executed': False,
    'whole_repository_audit_complete': False,
    'remaining_repository_class_counts': coverage['remaining_repository_class_counts'],
    'remaining_hepta_class_counts': coverage['remaining_hepta_class_counts']}
live_receipt = {
    'schema': 'hepta.root.batch32-dd25-transfer.v1', 'normal': True, 'checks': CHECKS,
    'source_commit': transfer['dd25_commit'], 'source_tree': transfer['dd25_tree'],
    'prior_accepted_live_paths': 1545, 'accepted_same_blob_transfers': 50,
    'current_accepted_live_paths': 1595, 'old_fixed_accepted_paths': 1593,
    'prior_coverage_git_blob': prior_pin['git_blob'],
    'complete_tree_transition_previously_independently_reconstructed': True,
    'changed_or_unread_blobs_inherited': False,
    'whole_repository_audit_complete': False, 'project_or_science_execution': False}
live_coverage = dict(prior)
live_coverage.update(schema='hepta.root.current-coverage-dd25.batch32.v1',
    source_commit=transfer['dd25_commit'], source_tree=transfer['dd25_tree'],
    current_reviewed_path_count=1595, current_reviewed_files=sorted(live_rows, key=lambda row: row['path']),
    root_review_pending=False, whole_repository_audit_complete=False,
    old_fixed_accepted_paths=1593, new_full_read_count=50,
    prior_coverage_git_blob=prior_pin['git_blob'],
    independent_union_git_blob='0db05e182060441c14b41c752f30127487d4b995',
    root_acceptance_batch=32)
outputs = [publish_local('ROOT_REVIEW.json', fixed_receipt),
           publish_local('ROOT_DD25_TRANSFER_REVIEW.json', live_receipt),
           publish_local('ROOT_CURRENT_COVERAGE_DD25.json', live_coverage)]
print(json.dumps({'normal': True, 'checks': CHECKS, 'accepted_fixed_paths': 1593,
                  'accepted_dd25_paths': 1595, 'outputs': outputs}, ensure_ascii=False))
