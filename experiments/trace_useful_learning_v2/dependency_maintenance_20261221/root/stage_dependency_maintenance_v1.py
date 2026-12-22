from pathlib import Path, PurePosixPath
import hashlib, json, os, re, subprocess

ROOT = Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
WORK = ROOT / 'payload'
BASE = Path('/private/tmp/hepta-dependency-maintenance-d01ae8c518bc-v1')
PACKAGE = BASE / 'final-delivery-v1'
PREFIX = 'experiments/trace_useful_learning_v2/dependency_maintenance_20261221/'
PARENT = '249acc029a2519d4f7a28aeeea83adc916b5efea'
CODEX = '8006f2bae3ad16ccbaa6396b8f65db856a09c2d4'
README = 'experiments/trace_useful_learning_v2/README.md'
env = dict(os.environ, GIT_DIR=str(ROOT / 'repo.git'), GIT_WORK_TREE=str(WORK),
           GIT_INDEX_FILE=str(ROOT / 'publication.index'), GIT_NO_LAZY_FETCH='1',
           GIT_ALTERNATE_OBJECT_DIRECTORIES='/private/tmp/hepta-source-closure-deps-d01ae8c518bc/repo.git/objects')

def need(value, message):
    if not value:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pinned(path, digest):
    need(path.is_file() and not path.is_symlink(), 'nonregular input: ' + str(path))
    raw = path.read_bytes()
    need(sha(raw) == digest, 'changed input: ' + str(path))
    return raw

def git(args, data=None):
    r = subprocess.run(['/usr/bin/git'] + args, cwd=WORK, env=env, input=data, capture_output=True, timeout=120)
    need(r.returncode == 0, repr((args, r.returncode, r.stderr.decode(errors='replace'))))
    return r.stdout

need(git(['rev-parse', 'refs/heads/trace-recovery-candidate']).decode().strip() == PARENT, 'parent changed')
need(git(['rev-parse', PARENT + ':codex-rs']).decode().strip() == '57dd37d2332a8b84b07bc8e54da2ff95d7887ecc', 'C345 source changed')
manifest_raw = pinned(PACKAGE / 'PACKAGE_MANIFEST.json', '24d9c64cf58e2e5d91335a0cd281999e05d195855a13b22d496233ebf3cc9bd2')
manifest = json.loads(manifest_raw)
need(len(manifest['files']) == 153, 'package count')
files = {PREFIX + 'package/PACKAGE_MANIFEST.json': manifest_raw}
for item in manifest['files']:
    name = item['path']
    p = PurePosixPath(name)
    need(not p.is_absolute() and '..' not in p.parts, 'unsafe member')
    raw = pinned(PACKAGE / name, item['sha256'])
    need(len(raw) == item['bytes'] and PREFIX + 'package/' + name not in files, 'member identity/duplicate')
    files[PREFIX + 'package/' + name] = raw
need(len(files) == 154, 'complete package count')
source = json.loads(files[PREFIX + 'package/SOURCE_MANIFEST.json'])
need(sha(files[PREFIX + 'package/SOURCE_MANIFEST.json']) == '95786dfcb6405a06e74fef83c5a3e78bfd9da5f212db4381d5ff208a50c98f49', 'source manifest')
source_paths = [x['path'] for x in source['files']]
need(set(source_paths) == {'MODULE.bazel.lock', 'codex-rs/Cargo.toml', 'codex-rs/Cargo.lock', 'package.json', 'pnpm-lock.yaml'}, 'source scope')
previous = {}
for item in source['files']:
    name = item['path']
    before = git(['show', PARENT + ':' + name])
    need(before == files[PREFIX + 'package/before/' + name], 'source parent changed')
    after = files[PREFIX + 'package/after/' + name]
    need(sha(after) == item['after']['sha256'], 'source after digest')
    previous[name] = before
    files[name] = after
archive_name = 'hepta-dependency-maintenance-final-d01ae8c518bc-v1.tar.gz'
files[PREFIX + archive_name] = pinned(BASE / archive_name, 'b9eaf64127b62b2eb3d580833a881ad10b80c2901318ab8704d5b076edb3e364')
need(len(files[PREFIX + archive_name]) == 1387227, 'archive size')
files[PREFIX + 'README.md'] = pinned(Path('/private/tmp/hepta-dependency-wrapper-d01ae8c518bc-v1.md'), '42ec61ebbbd89d57b676e755fe06bd66ef3b34380e3832549cb09c8172ee8203')
extras = [
 ('DEPENDENCY_MAINTENANCE_ROOT_REVIEW_20261221_ZH.md', '/private/tmp/hepta-dependency-root-review-d01ae8c518bc-v1.md', 'd317e0e6f9704d73cc9a58f06fea23d8025267541dca3a7890e83a96710ef8ce'),
 ('ROOT_DEPENDENCY_CHECK.json', '/private/tmp/hepta-dependencies-root-check-d01ae8c518bc-v1/ROOT_DEPENDENCY_CHECK.json', '2ba940852e2f7d594abcc3b293975de032b2dd8342eeac112412a568aed7c28e'),
 ('check_dependency_maintenance_v1.py', '/private/tmp/hepta-root-check-dependencies-d01ae8c518bc-v1.py', '9f4942cfcc9f790d1d9dd6c5f0b05afc2ed86be2a3e3a325129a04ddb35df892'),
 ('FINAL_DELIVERY_RECEIPT.json', str(BASE / 'FINAL_DELIVERY_RECEIPT.json'), '7e3066da22142e0c075e21592fa7d08387d34a16a9351ae505028c2ff43a881c'),
 ('publish_staged_existing_account_v2.py', '/private/tmp/hepta-publish-staged-existing-account-d01ae8c518bc-v2.py', 'a2d8663fd36d735e86e5640571c36876c504d539eed1b4f59b7de76330a25307')]
for name, path, digest in extras:
    files[PREFIX + 'root/' + name] = pinned(Path(path), digest)
job_records = []
for job, code in [('1a29c8d60c2-d253-87d3', 0), ('1a29c3ccd60-d253-7fe2', 1)]:
    root = Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs') / job
    status = json.loads((root / 'exit.json').read_bytes())
    need(status.get('exit_code') == code and not status.get('timed_out') and not status.get('cancelled'), 'root job authority')
    for name in ['request.json', 'exit.json', 'exit.witness.json', 'started.json', 'child.json', 'launch.json', 'stdout.log', 'stderr.log']:
        raw = (root / name).read_bytes()
        files[PREFIX + 'root/runtime/' + job + '/' + name] = raw
        job_records.append({'job': job, 'path': name, 'bytes': len(raw), 'sha256': sha(raw)})
old = git(['show', PARENT + ':' + README])
need(sha(old) == '79ba164eea17a70083e9a8d5c964537b35ce33ef6a5e9818fe99cac8f5ee682b', 'root readme changed')
previous[README] = old
files[README] = old + '\n[依赖维护与消费方验证](dependency_maintenance_20261221/README.md)：gix/semver 与 Cargo/Bazel/pnpm 锁文件，40 项 git-utils、6 项 YAML 正常测试及五路径独立安装核验。\n'.encode()
delivery = {'schema': 'hepta.dependency-maintenance.root-delivery.v1', 'parent': PARENT,
 'codex_tree': CODEX, 'source_paths': sorted(source_paths), 'sealed_package_members': 154,
 'root_jobs': job_records, 'new_functional_runs_during_staging': 0,
 'files_excluding_this_manifest': [{'path': p, 'bytes': len(b), 'sha256': sha(b)} for p, b in sorted(files.items())]}
files[PREFIX + 'ROOT_DELIVERY_MANIFEST.json'] = (json.dumps(delivery, indent=2) + '\n').encode()
for target in re.findall(r'\]\(([^)]+)\)', files[PREFIX + 'README.md'].decode()):
    if '://' not in target and not target.startswith('#'):
        need(PREFIX + target in files, 'broken wrapper link: ' + target)
for name, raw in files.items():
    path = PurePosixPath(name)
    need(not path.is_absolute() and '..' not in path.parts, 'unsafe staged path')
    need(name in source_paths or name == README or name.startswith(PREFIX), 'outside scope')
    if name not in previous:
        need(not git(['ls-tree', '-z', PARENT, '--', name]), 'unexpected tracked file')
    target = WORK / name
    if target.exists():
        need(target.is_file() and not target.is_symlink() and target.read_bytes() in [raw, previous.get(name)], 'target collision')
git(['read-tree', PARENT])
for name, raw in sorted(files.items()):
    target = WORK / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    target.chmod(0o644)
    oid = git(['hash-object', '-w', '--stdin'], raw).decode().strip()
    git(['update-index', '--add', '--cacheinfo', '100644,' + oid + ',' + name])
tree = git(['write-tree']).decode().strip()
changed = git(['diff', '--name-only', '-z', PARENT, tree]).decode().strip('\0').split('\0')
need(sorted(changed) == sorted(files), 'changed path mismatch')
need(git(['rev-parse', tree + ':codex-rs']).decode().strip() == CODEX, 'combined code tree mismatch')
git(['diff', '--check', PARENT, tree, '--'] + source_paths + [README, PREFIX + 'README.md'])
receipt = {'schema': 'hepta.dependency-maintenance.staging.v1', 'parent': PARENT, 'tree': tree, 'codex_tree': CODEX,
 'paths': sorted(files), 'file_sha256': {p: sha(b) for p, b in sorted(files.items())}, 'source_paths': sorted(source_paths), 'stager_sha256': sha(Path(__file__).read_bytes())}
receipt_path = ROOT / 'dependency-maintenance-v1-staging-receipt.json'
need(not receipt_path.exists(), 'reconcile existing receipt')
receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
msg = ROOT / 'dependency-maintenance-v1-commit-message.txt'
need(not msg.exists(), 'existing message')
msg.write_text('Update gix and semver with verified Cargo, Bazel and pnpm locks\n\n'
 'Install five dependency files on the published C345 source, preserving the C1 Agentd dev dependency. '
 'Retain 40 git-utils tests, 6 YAML tests, scoped fix, formatting, frozen pnpm and required Bazel checks.\n\n'
 'Independently validate all 154 evidence members, source patch application, 239 dependency inputs, '
 '630 YAML source files and 13 same-version dependency edges. Preserve failed attempts and untested '
 'platform boundaries. This research branch update does not claim default-branch alerts are closed.\n')
print(json.dumps({'tree': tree, 'codex_tree': CODEX, 'changed_paths_count': len(files),
 'root_readme_sha256': receipt['file_sha256'][README], 'receipt_sha256': sha(receipt_path.read_bytes()), 'commit_message': str(msg)}, indent=2))
