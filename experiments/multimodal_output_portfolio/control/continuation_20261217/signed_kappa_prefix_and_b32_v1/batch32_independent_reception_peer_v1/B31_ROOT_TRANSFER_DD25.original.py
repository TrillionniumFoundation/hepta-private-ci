import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
PRIOR = BASE.parent / 'main_dd25_four_prompt_delta_v1'
checks = 0

def need(ok, why):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(why)

def read(path):
    return json.loads(path.read_bytes())

def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

accepted = read(BASE / 'ROOT_REVIEW.json')
need(accepted['normal'] and accepted['cumulative_accepted_paths'] == 1543, 'Batch31 independently accepted on fixed old tree')
old_review_raw = (PRIOR / 'ROOT_REVIEW.json').read_bytes()
need(blob(old_review_raw) == 'ed7a2a3849c679a78664614a9dfa4a502ab26f38', 'exact accepted tree-transition review')
old_review = json.loads(old_review_raw)
need(old_review['normal'] and old_review['new_source_accepted_paths'] == 1095, 'prior live tree transition accepted')
previous_batch = BASE.parent / 'batch_30_matrixd_agentd_adapter_consumers_9b849'
previous_review_raw = (previous_batch / 'ROOT_DD25_TRANSFER_REVIEW.json').read_bytes()
need(blob(previous_review_raw) == '451e713a270bdf755c95fe01fcbed3c7d9e9cb34', 'previous exact ROOT transfer review')
previous_review = json.loads(previous_review_raw)
need(previous_review['normal'] and previous_review['current_accepted_live_paths'] == 1495, 'previous accepted live union')
prior_raw = (previous_batch / 'ROOT_CURRENT_COVERAGE_DD25.json').read_bytes()
need(blob(prior_raw) == '893c9aeb524bc16bcf1658602d02e1ca5019846e', 'exact prior live coverage')
prior = json.loads(prior_raw)
before = {row['path']: row for row in prior['current_reviewed_files']}
need(len(before) == 1495, 'prior unique paths')
proof_raw = (PRIOR / 'TREE_TRANSITION_PROOF.json').read_bytes()
need(blob(proof_raw) == '290d327d44097f7da1f6ca7942a703872cadd311', 'exact independently reconstructed tree transition')
proof = json.loads(proof_raw)
need(proof['new_or_removed_paths'] == 0 and proof['changed_leaf_blobs'] == 4, 'complete transition changes only four blobs')
need(proof['old_commit'] == '9b849ab60cb26677831b3fcac409317093e9585e' and proof['new_commit'] == 'dd25ea192c1be82044066706d38d894f74865ee6', 'exact immutable commit transition')
whole_raw = (BASE.parent / 'batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json').read_bytes()
need(blob(whole_raw) == 'dd2065c4d76fe919e0f649046336ae1fd76b380a', 'complete old tree metadata identity')
whole = json.loads(whole_raw)
need(whole['complete'] is True and whole['commit'] == proof['old_commit'], 'complete original tree')
tree = {row['path']: row for row in whole['entries']}
sources = read(BASE / 'SOURCE_IDENTITIES.json')['files']
old_coverage = read(BASE / 'CURRENT_COVERAGE.json')
old_rows = {row['path']: row for row in old_coverage['current_reviewed_files']}
transfer_raw = (BASE / 'LIVE_DD25_SAME_BLOB_TRANSFER_CANDIDATE.json').read_bytes()
need(blob(transfer_raw) == '0e6f2eafa52e3452acded7e0f44dd06eeafdc3fb', 'frozen transfer metadata')
transfer = json.loads(transfer_raw)
need(transfer['formal_prior_root_receipt'] == blob(previous_review_raw) and transfer['formal_prior_coverage_git'] == blob(prior_raw), 'frozen transfer predecessor matches')
mapping = {row['path']: row for row in transfer['files']}
changed = set(transfer['changed_leaf_paths'])
need(changed == {'codex-rs/hepta-intelligence/src/prompt_delivery.rs', 'codex-rs/hepta-intelligence/src/prompt_delivery_tests.rs', 'codex-rs/hepta-intelligence/src/prompt_pipeline.rs', 'codex-rs/hepta-intelligence/src/prompt_pipeline_tests.rs'}, 'same four changed leaves excluded')
need(len(mapping) == len(sources) == 50 and set(mapping) == {row['path'] for row in sources}, 'exact new transfer set')
need(set(mapping).isdisjoint(before) and set(mapping).isdisjoint(changed), 'no duplicate or changed-source credit')
after = dict(before)
for source in sources:
    path = source['path']
    row = mapping[path]
    need(tree[path]['sha'] == source['git_blob'] == row['old_git_blob'] == row['new_git_blob'], 'fixed-tree identity and unchanged-subtree transfer')
    need(tree[path]['size'] == source['bytes'] == row['bytes'], 'same full source length')
    need(row['read_ids'] == source['read_ids'], 'same full semantic read spans')
    need(old_rows[path]['git_blob'] == source['git_blob'] and source['semantic_read_complete'], 'accepted full reading transfers by same blob')
    after[path] = dict(old_rows[path], scope='Batch31 full semantic source read at 9b849, exact same-blob transfer to dd25 after ROOT independent tree-delta acceptance')
need(len(after) == 1545 and all(after[p] == row for p, row in before.items()), 'exact live union, original 1495 rows unchanged')
coverage = {'schema': 'hepta.root.dd25-batch31-current-coverage.v1', 'source_commit': proof['new_commit'], 'source_tree': proof['new_tree'], 'current_reviewed_path_count': len(after), 'current_reviewed_files': [after[p] for p in sorted(after)], 'root_review_pending': False, 'whole_repository_audit_complete': False, 'previous_review_git_blob': '451e713a270bdf755c95fe01fcbed3c7d9e9cb34', 'old_fixed_accepted_paths': 1543, 'new_same_blob_transfers': 50}
(BASE / 'ROOT_CURRENT_COVERAGE_DD25.json').open('x').write(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')
result = {'schema': 'hepta.root.batch31-dd25-transfer.v1', 'normal': True, 'checks': checks, 'source_commit': proof['new_commit'], 'source_tree': proof['new_tree'], 'prior_accepted_live_paths': 1495, 'accepted_same_blob_transfers': 50, 'current_accepted_live_paths': 1545, 'old_fixed_accepted_paths': 1543, 'complete_tree_transition_previously_independently_reconstructed': True, 'changed_or_unread_blobs_inherited': False, 'whole_repository_audit_complete': False, 'project_or_science_execution': False}
(BASE / 'ROOT_DD25_TRANSFER_REVIEW.json').open('x').write(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
