from pathlib import Path
import base64
import hashlib
import json
import os
import shutil
import subprocess

root = Path('/workspace/scratch/4379076ac21a')
repo = root / 'hepta_episode_work'
work = root / 'episode_work'
originals = work / 'objective_json_feature_v1'
receipt = originals / 'objective-json-feature-v1'
out = repo / 'qualification/decentralized-cell-learning-20261209-4379/objective_json_feature_producer'
# Read the exact baseline from the frozen input and require its known commit.
payload = json.loads((receipt / 'SOURCE_INPUT.json').read_text())
base = payload['base']
assert base == '3ffe1e370c2759322f6598b1221e11e7521f4c8e'
prior_tree = 'e506bc53c5b44b7083be2cbd41b105b301c6cfda'
result = json.loads((receipt / 'RESULT.json').read_text())
assert result['ok'] is True and result['guarded_sources_match'] is True
assert [item['name'] for item in result['stages']] == ['json-test', 'json-fix', 'fmt']
assert all(item['returncode'] == 0 for item in result['stages'])
final = json.loads((receipt / 'FINAL_SOURCE.json').read_text())['files']
postfix = {row['path']: row for row in json.loads((receipt / 'POST_FIX_SOURCE.json').read_text())['files']}
out.mkdir(parents=True, exist_ok=False)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write(name, raw):
    path = out / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)

def git(*args, input=None, env=None):
    return subprocess.check_output(['git', *args], cwd=repo, input=input, env=env)

files = {}
for row in final:
    raw = base64.b64decode(row['content_base64'], validate=True)
    assert sha(raw) == row['sha256']
    assert (repo / row['path']).read_bytes() == raw
    files[row['path']] = raw
    write('source/' + row['path'], raw)
contexts = []
for path in ['codex-rs/Cargo.toml', 'codex-rs/hepta-agentd/Cargo.toml']:
    raw = git('show', base + ':' + path)
    write('source/' + path, raw)
    contexts.append({'path': path, 'sha256': sha(raw), 'bytes': len(raw), 'role': 'exact baseline formatter ownership context, not a standalone build workspace'})

prefix = 'codex-rs/hepta-agentd/src/'
stages = [
    ('01_canonical_json_feature_owner', [prefix + name for name in ['objective_input_json_features.rs', 'objective_input_replay.rs', 'lib.rs']]),
    ('02_canonical_json_contract_controls', [prefix + name for name in ['objective_input_json_features_tests.rs', 'objective_input_features_tests.rs']]),
]
index = work / 'OBJECTIVE_JSON_PACKAGE_INDEX'
assert not index.exists()
env = os.environ.copy()
env['GIT_INDEX_FILE'] = str(index)
git('read-tree', prior_tree, env=env)
previous = prior_tree
review = []
for name, paths in stages:
    for path in paths:
        oid = git('hash-object', '-w', '--stdin', input=files[path]).decode().strip()
        git('update-index', '--add', '--cacheinfo', '100644,' + oid + ',' + path, env=env)
    tree = git('write-tree', env=env).decode().strip()
    patch = git('diff', '--binary', '--full-index', previous, tree)
    stat = git('diff', '--numstat', previous, tree).decode()
    count = sum(int(row.split('\t')[0]) + int(row.split('\t')[1]) for row in stat.splitlines())
    assert count < 800, (name, count)
    write('patches/' + name + '.patch', patch)
    review.append({'name': name, 'before_tree': previous, 'after_tree': tree, 'changed_lines': count, 'patch_sha256': sha(patch), 'numstat': stat})
    previous = tree
complete = git('diff', '--binary', '--full-index', prior_tree, previous)
write('patches/COMPLETE_INTEGRATION.patch', complete)
git('read-tree', prior_tree, env=env)
git('apply', '--cached', str(out / 'patches/COMPLETE_INTEGRATION.patch'), env=env)
assert git('write-tree', env=env).decode().strip() == previous
git('read-tree', prior_tree, env=env)
for name, _ in stages:
    git('apply', '--cached', str(out / ('patches/' + name + '.patch')), env=env)
assert git('write-tree', env=env).decode().strip() == previous
for path, raw in files.items():
    assert git('show', previous + ':' + path) == raw

shutil.copytree(originals, out / 'validation/originals')
for name in ['build_objective_json_profile_v1.py', 'OBJECTIVE_JSON_PROFILE_PREBUILD_V1.json', 'OBJECTIVE_JSON_PROFILE_V1_START.json', 'OBJECTIVE_JSON_PROFILE_V1_STATUS.json', 'OBJECTIVE_JSON_PROFILE_V1_READ.json']:
    write('validation/host/' + name, (work / name).read_bytes())
for name in ['DYNAMIC_CONTEXT_SOURCE_AUDIT.zh-CN.md', 'DYNAMIC_CONTEXT_SOURCE_AUDIT_PINS.json']:
    write('source_audit/' + name, (work / name).read_bytes())
write('package_objective_json_qualification.py', Path(__file__).read_bytes())
manifest = {
    'schema': 'hepta.objective-json-feature-source-qualification.v1',
    'base_commit': base,
    'requires_prior_objective_feature_source_tree': prior_tree,
    'final_source_tree': previous,
    'review_stages': review,
    'complete_patch_sha256': sha(complete),
    'staged_and_complete_apply_to_same_tree': True,
    'files': [{key: value for key, value in row.items() if key != 'content_base64'} | {'postfix_sha256': postfix[row['path']]['sha256']} for row in final],
    'formatter_context': contexts,
    'pretest_equal_postfix': all(row['pretest_sha256'] == postfix[row['path']]['sha256'] for row in final),
    'tests_after_fix_or_fmt': False,
    'actual_new_tests_passed': 5,
    'learned_encoder_used': False,
    'new_user_episodes': 0,
    'source_scope': 'owner authenticated ObjectiveFunction JSON only, not complete dynamic Agent context',
}
write('SOURCE_MANIFEST.json', (json.dumps(manifest, indent=2) + '\n').encode())
print(json.dumps({'out': str(out), 'final_source_tree': previous, 'review_stages': review, 'complete_patch_sha256': sha(complete)}))
