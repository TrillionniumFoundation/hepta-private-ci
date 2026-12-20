"""Independently check fixed identities, Git tree transition and coverage transfer."""
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
checks = 0


def check(value, label):
    global checks
    assert value, label
    checks += 1


def read(name):
    return json.loads((BASE / name).read_text())


def oid(raw, kind='blob'):
    return hashlib.sha1(kind.encode() + b' ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


raw = (BASE / 'ROOT_GIT_DELIVERY.json').read_bytes()
check(raw == (BASE / 'DELIVERY.json').read_bytes(), 'normal Git delivery equals local full bytes')
check(len(raw) == 39922 and hashlib.sha256(raw).hexdigest() == 'a5efd53c8a033985ff74f11a6140dbd038d3fa599f85ced93b6474b92c25cb16', 'delivery identity')
delivery = json.loads(raw)
check(delivery['old_source_commit'] == '9b849ab60cb26677831b3fcac409317093e9585e', 'old commit')
check(delivery['new_source_commit'] == 'dd25ea192c1be82044066706d38d894f74865ee6', 'new commit')
check(delivery['new_source_tree'] == '7dbed7e359f00a64af682449c248624fe734c2d7', 'new root')
check(len(delivery['payload_files']) == delivery['payload_count'] == 23, 'payload count')
check(sum(row['bytes'] for row in delivery['payload_files']) == delivery['payload_total_bytes'] == 1625437, 'payload bytes')
for row in delivery['payload_files'] + delivery['new_source_files'] + delivery['old_source_files_data_only']:
    p = Path(row['local_path'])
    check(p.resolve().is_relative_to(BASE), 'payload path')
    b = p.read_bytes()
    check(len(b) == row['bytes'], 'payload size')
    check(hashlib.sha256(b).hexdigest() == row['sha256'], 'payload SHA256')
    check(oid(b) == row['git_blob'], 'payload Git identity')
    if 'normal_create' in row:
        check(row['normal_create'] and row['normal_fullfetch'] and row['full_text_equal'], 'normal immutable payload')

identities = read('SOURCE_IDENTITIES.json')
new_rows = [row for row in identities['files'] if row['role'] == 'new']
old_rows = [row for row in identities['files'] if row['role'] == 'old']
check(len(new_rows) == len(old_rows) == 4, 'source row sets')
check(sum(row['bytes'] for row in new_rows) == 73404, 'new source bytes')
check(sum(row['lines'] for row in new_rows) == 1944, 'new source lines')
check(identities['old_read_credit_added'] == 0, 'old source data not backfilled')
segments = read('READ_SEGMENTS.json')
check(len(segments) == 11 and len({row['id'] for row in segments}) == 11, 'complete read segments')
check(read('REJECTED_READ_SEGMENTS.json') == [], 'zero rejected segments')
for row in new_rows:
    b = Path(row['local_path']).read_bytes()
    check(len(b.splitlines()) == row['lines'] and oid(b) == row['git_blob'], 'new read exact blob and lines')
    check(row['local_exact'] and row['normal_git_fetch'] and row['semantic_read_complete'] and row['new_read_credit'] == 1, 'new read completion')
    cursor = 1
    for span in sorted([s for s in segments if s['path'] == row['path']], key=lambda s: s['start']):
        check(span['start'] == cursor and span['end'] >= cursor, 'contiguous source ranges')
        check(span['git_blob'] == row['git_blob'] and span['display_complete'] and span['model_read_complete'] and span['read_credit'] == 1, 'same complete source read')
        cursor = span['end'] + 1
    check(cursor == row['lines'] + 1, 'full source read union')

frontier = read('OLD_TREE_FRONTIER.json')
check(frontier['commit'] == delivery['old_source_commit'] and frontier['root_tree'] == delivery['old_source_tree'], 'old frontier root')
check(len(frontier['entries']) == 268, 'old frontier item count')
levels = ['', 'codex-rs', 'codex-rs/hepta-intelligence', 'codex-rs/hepta-intelligence/src']
expected_old = delivery['old_source_tree']
expected_new = delivery['new_source_tree']
changed_leaves = {}
unchanged_items = 0


def tree_oid(rows):
    key = lambda row: (row['path'] + ('/' if row['type'] == 'tree' else '')).encode()
    payload = b''.join(row['mode'].lstrip('0').encode() + b' ' + row['path'].encode() + b'\0' + bytes.fromhex(row['sha']) for row in sorted(rows, key=key))
    return oid(payload, 'tree')


for index, level in enumerate(levels):
    prefix = level + '/' if level else ''
    old = [{**row, 'path': row['path'][len(prefix):]} for row in frontier['entries'] if row['path'].startswith(prefix) and '/' not in row['path'][len(prefix):]]
    new_record = read(f'TREE_{index}.actual.json')
    new = new_record['tree']
    check(new_record['truncated'] is False, 'normal complete nonrecursive tree')
    check(tree_oid(old) == expected_old, 'old tree independently reconstructed')
    check(tree_oid(new) == expected_new == new_record['sha'], 'new tree independently reconstructed')
    old_map = {row['path']: row for row in old}
    new_map = {row['path']: row for row in new}
    check(set(old_map) == set(new_map) and len(old_map) == len(old) and len(new_map) == len(new), 'same exact child set')
    changed = []
    for name, a in old_map.items():
        z = new_map[name]
        check(a['mode'] == z['mode'] and a['type'] == z['type'], 'mode and type unchanged')
        if a['sha'] == z['sha']:
            check(a.get('size') == z.get('size'), 'same immutable size')
            unchanged_items += 1
        else:
            changed.append(name)
            if index == 3:
                changed_leaves[prefix + name] = (a['sha'], z['sha'])
    if index < 3:
        child = levels[index + 1][len(prefix):]
        check(changed == [child], 'only expected child tree changed')
        expected_old = old_map[child]['sha']
        expected_new = new_map[child]['sha']
    else:
        check(len(changed) == 4, 'only four changed leaves')
check(unchanged_items == 261, 'exact unchanged frontier entries')
check(changed_leaves == {row['path']: (next(x['git_blob'] for x in old_rows if x['path'] == row['path']), row['git_blob']) for row in new_rows}, 'all changed leaves are full-read source')

prior_dir = BASE.parent / 'batch_22_shadow_training_owner_current_9b849'
prior = json.loads((prior_dir / 'CURRENT_COVERAGE.json').read_text())
prior_review = json.loads((prior_dir / 'ROOT_REVIEW.json').read_text())
check(prior_review['normal'] and prior_review['cumulative_accepted_paths'] == 1093, 'actual ROOT accepted baseline')
check(oid((prior_dir / 'ROOT_REVIEW.json').read_bytes()) == '6c0c427403ac4417a4441f5f4d389a1697f78207', 'exact baseline receipt')
coverage = read('CURRENT_COVERAGE_DD25_CANDIDATE.json')
old_map = {row['path']: row['git_blob'] for row in prior['current_reviewed_files']}
new_map = {row['path']: row['git_blob'] for row in coverage['current_reviewed_files']}
same = {path: sha for path, sha in old_map.items() if path not in changed_leaves}
expected = {**same, **{row['path']: row['git_blob'] for row in new_rows}}
check(len(same) == 1091 and len(old_map) == 1093, 'two previous credits require refresh')
check(len(new_map) == len(expected) == 1095 and new_map == expected, 'exact new source coverage')
check(coverage['prior_root_review_git_blob'] == '6c0c427403ac4417a4441f5f4d389a1697f78207', 'candidate baseline binding')
transfer = read('COVERAGE_TRANSFER.json')
check(len(transfer['prior_paths']) == 1093, 'one transfer record per prior path')
for row in transfer['prior_paths']:
    path = row['path']
    check(row['old_git_blob'] == old_map[path], 'old transfer identity')
    check(row['new_git_blob'] == (changed_leaves[path][1] if path in changed_leaves else old_map[path]), 'new transfer identity')
    check(row['same_blob'] == (path not in changed_leaves), 'same blob transfer classification')

out = {'schema': 'hepta.root.dd25-full-delta-acceptance.v1', 'normal': True, 'checks': checks,
       'old_commit': delivery['old_source_commit'], 'new_commit': delivery['new_source_commit'],
       'new_tree': delivery['new_source_tree'], 'old_fixed_accepted_paths_unchanged': 1093,
       'new_source_accepted_paths': 1095, 'same_blob_inherited_paths': 1091,
       'new_full_read_files': 4, 'new_full_read_bytes': 73404, 'new_full_read_lines': 1944,
       'new_complete_segments': 11, 'net_added_unique_paths': 2,
       'independently_reconstructed_old_and_new_trees': 8, 'frontier_entries': 268,
       'report_root_fullread_blob': '6b9a00f6aee42ccc97f83d4944f36e6d84657d7b',
       'whole_repository_audit_complete': False, 'project_or_test_execution': False,
       'source_reader': 'Audit agent full-source reading; ROOT full report and independent byte, range, tree and coverage verification.'}
with (BASE / 'ROOT_REVIEW.json').open('x') as stream:
    stream.write(json.dumps(out, indent=2) + '\n')
print(json.dumps(out))
