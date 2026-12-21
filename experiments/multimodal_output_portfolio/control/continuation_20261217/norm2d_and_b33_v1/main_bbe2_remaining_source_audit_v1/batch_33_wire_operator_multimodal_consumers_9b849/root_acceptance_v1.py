"""ROOT metadata acceptance of already-read B33 sources; no project imports."""
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac')
HERE = Path(__file__).resolve().parent
PEER = BASE / 'batch33_independent_reception_peer_v1'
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
need(len(delivery['payload_files']) == 40, 'B33 payload count')
for row in delivery['payload_files']:
    identity(HERE / row['file'], row)
    need(row['normal_create'] and row['normal_full_fetch'], 'normal author Git provenance')
need(sum(row['bytes'] for row in delivery['payload_files']) == 3185501, 'author payload bytes')
peer_pins = {
 'receive_metadata.py': {'bytes':35223,'sha256':'a77923b007d8f4817e51fdb20ebc31bfe1cc5af92af55362447b3716b97f1db1','git_blob':'9ed28d7274195143e1bde1e956ca84568cde5d80'},
 'INPUT.json': {'bytes':5641,'sha256':'b25dbf7471cef86754153097c8bea40afd448d6d4ecab2e4ebe733d96b4bc69c','git_blob':'a98e6032c700e6a9539aab79387127d4f8298c74'},
 'launch_metadata.py': {'bytes':2561,'sha256':'4543958aaff83ff9fefed8f9a884aa2418b0b41d2d45e17371c1c031a1e8382e','git_blob':'381b33351b236b8586087bf6f6b6519b18899c39'},
 'PROCESS.json': {'bytes':4456,'sha256':'682b9239a54a35668d62f385d977fe778cd7449ad01988ed99e001468f0e1621','git_blob':'528906221d00fe65b6493a7ba1550c99ed747e7a'},
 'actual_one/MANIFEST.json': {'bytes':1020,'sha256':'ed9569c3674089b6bc97df1d939af5ec3a126dd2cc31b092c055693e07a852da','git_blob':'9868b205efa97273a2391a54cd78d7bcda948320'}}
for name,pin in peer_pins.items():
    identity(PEER/name,pin)
manifest=read(PEER/'actual_one/MANIFEST.json')
need(manifest['normal'] and len(manifest['payloads'])==4, 'normal peer complete manifest')
need(sum(row['bytes'] for row in manifest['payloads'])==manifest['payload_bytes']==564665, 'peer payload bytes')
for row in manifest['payloads']:
    identity(PEER/'actual_one'/row['name'],row)
postimages = read(PEER / 'actual_one/INPUT_POSTIMAGES.json')
need(len(postimages) == 100, 'peer complete input postimages')
for path, pin in postimages.items():
    identity(path, pin)

coverage = read(HERE / 'CURRENT_COVERAGE.json')
ledger = read(HERE / 'READ_LEDGER.json')
source_rows = coverage['new_full_read_files']
need(len(source_rows) == 50, 'new full source count')
need(ledger['complete'] == 172 and len(ledger['rejected']) == 2 and ledger['rejected_credit'] == 0,
     'complete reads and rejected credit')
ledger_index = {row['id']: row for row in ledger['rows']}
need(len(ledger_index) == 174, 'distinct original display records')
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
need(total_bytes == 762263 and total_lines == 21338, 'raw totals')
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
need(prior_root['normal'] and prior_root['cumulative_accepted_paths'] == 1593, 'formal fixed predecessor')
need(prior_transfer['normal'] and prior_transfer['current_accepted_live_paths'] == 1595, 'formal live predecessor')
transfer = read(HERE / 'DD25_SAME_BLOB_TRANSFER.json')
prior_pin = transfer['root_prior_dd25_coverage']
prior = json.loads(identity(prior_pin['file'], prior_pin))
fixed = index(coverage['current_reviewed_files'])
old_live = index(prior['current_reviewed_files'])
new = index(source_rows)
need(len(fixed) == 1643 and len(old_live) == 1595 and len(new) == 50, 'candidate counts')
need(not (new.keys() & old_live.keys()), 'new paths absent in accepted live predecessor')
need(pairs(transfer['new_paths']) == pairs(source_rows), 'unchanged DD25 transfer identities')
live_rows = list(old_live.values()) + source_rows
live = index(live_rows)
need(len(live) == 1645, 'live candidate union')
unions = read(PEER / 'actual_one/VERIFIED_UNIONS.json')
need(pairs(list(fixed.values())) == pairs(unions['fixed']['rows']), 'independent fixed union agreement')
need(pairs(live_rows) == pairs(unions['dd25']['rows']), 'independent live union agreement')
result = read(PEER / 'actual_one/RESULT.json')
need(result['normal'] and result['checks'] == 176271 and result['all_input_postimages_equal'],
     'normal independent receiver original result')
need(result['project_tests_models_solvers_H_ref_calls'] == 0, 'metadata only')
need(result['verified_candidate_fixed'] == 1643 and result['verified_candidate_dd25'] == 1645,
     'independent candidate counts')

fixed_receipt = {
    'schema': 'hepta.root.batch33.delivery-review.v1', 'normal': True, 'checks': CHECKS,
    'fixed_commit': coverage['source_commit'], 'fixed_tree': coverage['source_tree'],
    'delivery_git_blob': 'e75666042223888aba7793faa121160fcdda8aa7',
    'independent_peer_runtime_preparation_delivery_git_blob': 'ce31fead43c79abf48a538195490a9876258a066',
    'independent_receiver_result_git_blob': 'b1b9e3cdac2e423ee58e0980e9647af2ff8ac83d',
    'independent_receiver_checks': 176271, 'payloads_verified': 40, 'payload_bytes': 3185501,
    'independent_peer_source_and_control_pins_verified': 4, 'independent_peer_outputs_verified': 5,
    'independent_peer_output_bytes': 565685,
    'input_postimages_verified': 100, 'raw_files_verified': 50, 'raw_bytes': total_bytes,
    'raw_lines': total_lines, 'accepted_full_read_segments': 172,
    'rejected_truncated_segments': 2, 'rejected_truncated_segments_credit': 0,
    'previous_accepted_paths': 1593, 'new_accepted_paths': 50, 'cumulative_accepted_paths': 1643,
    'report_root_fullread_git_blob': '739fd49e4ab738bb55a0e823b3fc708a799a99ae',
    'peer_report_root_fullread_git_blob': '32e14710548846c7c97cf4e22d2fd8b5cc885cee',
    'source_reader': 'P full semantic source reads; ROOT full report and peer report reads plus independent byte, complete-range, immutable postimage and union checks. T independently checked metadata and selected source findings.',
    'production_patch_in_this_batch': False, 'project_source_or_tests_executed': False,
    'whole_repository_audit_complete': False,
    'remaining_repository_class_counts': coverage['remaining_repository_class_counts'],
    'remaining_hepta_class_counts': coverage['remaining_hepta_class_counts']}
live_receipt = {
    'schema': 'hepta.root.batch33-dd25-transfer.v1', 'normal': True, 'checks': CHECKS,
    'source_commit': transfer['dd25_commit'], 'source_tree': transfer['dd25_tree'],
    'prior_accepted_live_paths': 1595, 'accepted_same_blob_transfers': 50,
    'current_accepted_live_paths': 1645, 'old_fixed_accepted_paths': 1643,
    'prior_coverage_git_blob': prior_pin['git_blob'],
    'complete_tree_transition_previously_independently_reconstructed': True,
    'changed_or_unread_blobs_inherited': False,
    'whole_repository_audit_complete': False, 'project_or_science_execution': False}
live_coverage = dict(prior)
live_coverage.update(schema='hepta.root.current-coverage-dd25.batch33.v1',
    source_commit=transfer['dd25_commit'], source_tree=transfer['dd25_tree'],
    current_reviewed_path_count=1645, current_reviewed_files=sorted(live_rows, key=lambda row: row['path']),
    root_review_pending=False, whole_repository_audit_complete=False,
    old_fixed_accepted_paths=1643, new_full_read_count=50,
    prior_coverage_git_blob=prior_pin['git_blob'],
    independent_union_git_blob='8e44512b70569082d116b98c92f9788dbc73fbf4',
    root_acceptance_batch=33)
outputs = [publish_local('ROOT_REVIEW.json', fixed_receipt),
           publish_local('ROOT_DD25_TRANSFER_REVIEW.json', live_receipt),
           publish_local('ROOT_CURRENT_COVERAGE_DD25.json', live_coverage)]
print(json.dumps({'normal': True, 'checks': CHECKS, 'accepted_fixed_paths': 1643,
                  'accepted_dd25_paths': 1645, 'outputs': outputs}, ensure_ascii=False))
