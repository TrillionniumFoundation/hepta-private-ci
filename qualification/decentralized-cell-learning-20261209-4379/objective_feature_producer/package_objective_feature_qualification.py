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
out = repo / 'qualification/decentralized-cell-learning-20261209-4379/objective_feature_producer'
out.mkdir(exist_ok=False, parents=True)
base = '3ffe1e370c2759322f6598b1221e11e7521f4c8e'
prior_tree = 'cd52b108abc962205cb9483c513a626b86df313a'
freeze = json.loads((work / 'objective_feature_gate_v4/objective-feature-v4-gate-recovery/FORMATTED_SOURCE.json').read_text())

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write(relative, raw):
    path = out / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)

def git(*args, input=None, env=None):
    return subprocess.check_output(['git', *args], input=input, cwd=repo, env=env)

files = {}
for row in freeze['files']:
    raw = base64.b64decode(row['content_base64'], validate=True)
    assert sha(raw) == row['sha256'] and (repo / row['path']).read_bytes() == raw
    files[row['path']] = raw
    write('source/' + row['path'], raw)
contexts = []
for name in ['codex-rs/Cargo.toml', 'codex-rs/hepta-agentd/Cargo.toml']:
    raw = git('show', base + ':' + name)
    write('source/' + name, raw)
    contexts.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw), 'role': 'exact baseline formatter ownership context; not a standalone workspace'})

prefix = 'codex-rs/hepta-agentd/src/'
feature = prefix + 'objective_input_features.rs'
tests = prefix + 'objective_input_features_tests.rs'
lib = prefix + 'lib.rs'
replay = prefix + 'objective_input_replay.rs'
replay_tests = prefix + 'objective_input_replay_tests.rs'
episode_names = [prefix + x for x in ['objective_input_episode.rs', 'objective_input_episode_tests.rs', 'objective_input_episode_test_support.rs']]
feature_first = files[feature].decode().replace('#[path = "objective_input_episode.rs"]\nmod episode;\npub use episode::AgentdObjectiveEpisodeFeaturesV1;\npub use episode::ObjectiveEpisodeFeatureErrorV1;\n\n', '').encode()
test_first = files[tests].decode().replace('#[path = "objective_input_episode_tests.rs"]\nmod episode;\n\n', '').encode()
lib_first = files[lib].decode().replace('pub use objective_input_replay::AgentdObjectiveEpisodeFeaturesV1;\n', '').replace('pub use objective_input_replay::ObjectiveEpisodeFeatureErrorV1;\n', '').encode()
replay_first = files[replay].decode().replace('pub use features::AgentdObjectiveEpisodeFeaturesV1;\n', '').replace('pub use features::ObjectiveEpisodeFeatureErrorV1;\n', '').encode()
assert feature_first != files[feature] and test_first != files[tests]
stages = [
    ('01_owner_feature_witness', {feature: feature_first, lib: lib_first, replay: replay_first}),
    ('02_feature_contract_controls', {tests: test_first, replay_tests: files[replay_tests]}),
    ('03_signed_episode_source_join', {name: files[name] for name in [feature, tests, lib, replay, *episode_names]}),
]
index = work / 'OBJECTIVE_FEATURE_PACKAGE_INDEX'
assert not index.exists()
env = os.environ.copy()
env['GIT_INDEX_FILE'] = str(index)
git('read-tree', prior_tree, env=env)
previous = prior_tree
review = []
for name, changes in stages:
    for path, raw in changes.items():
        oid = git('hash-object', '-w', '--stdin', input=raw).decode().strip()
        git('update-index', '--add', '--cacheinfo', '100644,' + oid + ',' + path, env=env)
    tree = git('write-tree', env=env).decode().strip()
    patch = git('diff', '--binary', '--full-index', previous, tree)
    stat = git('diff', '--numstat', previous, tree).decode()
    count = sum(int(x.split('\t')[0]) + int(x.split('\t')[1]) for x in stat.splitlines())
    assert count < 800, (name, count)
    write('patches/' + name + '.patch', patch)
    review.append({'name': name, 'before_tree': previous, 'after_tree': tree, 'changed_lines': count, 'patch_sha256': sha(patch), 'numstat': stat})
    previous = tree
final_tree = previous
complete = git('diff', '--binary', '--full-index', prior_tree, final_tree)
write('patches/COMPLETE_INTEGRATION.patch', complete)
git('read-tree', prior_tree, env=env)
git('apply', '--cached', str(out / 'patches/COMPLETE_INTEGRATION.patch'), env=env)
assert git('write-tree', env=env).decode().strip() == final_tree
git('read-tree', prior_tree, env=env)
for name, _ in stages:
    git('apply', '--cached', str(out / ('patches/' + name + '.patch')), env=env)
assert git('write-tree', env=env).decode().strip() == final_tree
for name, raw in files.items():
    assert git('show', final_tree + ':' + name) == raw

for source, dest in [
    (work / 'objective_feature_originals_v1_v3', out / 'validation/originals_v1_v3'),
    (work / 'objective_feature_gate_v4', out / 'validation/gate_recovery_v4'),
]:
    shutil.copytree(source, dest)
for name in ['build_objective_features_v1.py', 'build_objective_features_v2.py', 'build_objective_features_v3.py', 'recover_objective_feature_v4.py', 'OBJECTIVE_FEATURE_BUILD_V1_START.json', 'OBJECTIVE_FEATURE_BUILD_V1_STATUS.json', 'OBJECTIVE_FEATURE_BUILD_V1_READ.json', 'OBJECTIVE_FEATURE_BUILD_V2_START.json', 'OBJECTIVE_FEATURE_BUILD_V3_START.json', 'OBJECTIVE_FEATURE_BUILD_V4_START.json', 'OBJECTIVE_FEATURE_BUILD_V4_STATUS.json', 'OBJECTIVE_FEATURE_BUILD_V4_READ.json', 'OBJECTIVE_FEATURE_V3_LOCAL_PREP_FAILURE.json']:
    write('validation/host/' + name, (work / name).read_bytes())
write('package_objective_feature_qualification.py', Path(__file__).read_bytes())
write('SOURCE_MANIFEST.json', (json.dumps({'schema': 'hepta.objective-feature-source-qualification.v1', 'base_commit': base, 'requires_prior_episode_source_tree': prior_tree, 'final_source_tree': final_tree, 'review_stages': review, 'complete_patch_sha256': sha(complete), 'staged_and_complete_apply_to_same_tree': True, 'files': [{key: value for key, value in row.items() if key != 'content_base64'} for row in freeze['files']], 'formatter_context': contexts, 'tests_after_fix_or_fmt': False, 'all_eight_pretest_equal_postfix': all(row['pretest_sha256'] == row['postfix_sha256'] for row in freeze['files']), 'actual_new_tests_passed': 9, 'learned_encoder_used': False, 'new_user_episodes': 0}, indent=2) + '\n').encode())
print(json.dumps({'out': str(out), 'final_source_tree': final_tree, 'review_stages': [{k:v for k,v in x.items() if k not in ['numstat']} for x in review], 'complete_patch_sha256': sha(complete)}))
