from pathlib import Path
import hashlib, json, os, subprocess

ROOT = Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
WORK = ROOT / 'payload'
COMMIT = 'b0dc529c12bd57294a01016860289ae9be910462'
PARENT = '249acc029a2519d4f7a28aeeea83adc916b5efea'
TREE = '4e35249e69e6c7202e3ea4af1f1a8b96e4e3ab60'
BRANCH = 'research/trace-useful-learning-20261214'
REF = 'refs/heads/' + BRANCH
env = dict(os.environ, GIT_DIR=str(ROOT / 'repo.git'), GIT_WORK_TREE=str(WORK),
           GIT_INDEX_FILE=str(ROOT / 'publication.index'), GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0',
           GIT_ALTERNATE_OBJECT_DIRECTORIES='/private/tmp/hepta-source-closure-deps-d01ae8c518bc/repo.git/objects',
           PATH='/opt/homebrew/bin:' + os.environ.get('PATH', ''))
command = ['/usr/bin/git', '-c', 'http.version=HTTP/1.1', '-c', 'protocol.version=2',
           '-c', 'credential.helper=!/opt/homebrew/bin/gh auth git-credential']

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def git(args):
    r = subprocess.run(command + args, cwd=WORK, env=env, capture_output=True, timeout=120)
    need(r.returncode == 0, r.stderr.decode(errors='replace'))
    return r.stdout

def api(path):
    r = subprocess.run(['/opt/homebrew/bin/gh', 'api', path], cwd=WORK, env=env, capture_output=True, timeout=60)
    need(r.returncode == 0, r.stderr.decode(errors='replace'))
    return json.loads(r.stdout)

def remote():
    r = api('repos/TrillionniumFoundation/hepta-private-ci/git/ref/heads/' + BRANCH)
    need(r['ref'] == REF and r['object']['type'] == 'commit', 'unexpected ref')
    return r['object']['sha']

path = ROOT / 'dependency-maintenance-v1-recovery-v1.json'
need(not path.exists(), 'reconcile existing recovery')
need(git(['rev-parse', 'refs/heads/trace-recovery-candidate']).decode().strip() == COMMIT, 'local commit changed')
need(git(['show', '-s', '--format=%T %P', COMMIT]).decode().strip() == TREE + ' ' + PARENT, 'original commit identity')
need(git(['rev-parse', COMMIT + ':codex-rs']).decode().strip() == '8006f2bae3ad16ccbaa6396b8f65db856a09c2d4', 'source tree changed')
stage = json.loads((ROOT / 'dependency-maintenance-v1-staging-receipt.json').read_bytes())
need(stage['tree'] == TREE and stage['parent'] == PARENT, 'stage mismatch')
need(git(['write-tree']).decode().strip() == TREE, 'index changed')
for name, digest in stage['file_sha256'].items():
    need(hashlib.sha256((WORK / name).read_bytes()).hexdigest() == digest, 'staged bytes changed')
need(git(['remote', 'get-url', 'origin']).decode().strip() == 'https://github.com/TrillionniumFoundation/hepta-private-ci.git', 'remote changed')
need(api('user')['login'] == 'ProfHepta', 'account changed')
before = remote()
need(before in [PARENT, COMMIT], 'remote advanced; stop without overwriting')
receipt = {'schema': 'hepta.original-commit-push-recovery.v1', 'original_commit': COMMIT, 'original_parent': PARENT,
 'tree': TREE, 'remote_before': before, 'account': 'ProfHepta', 'original_failed_job': '1a29c94f3dc-d253-88aa',
 'new_commit_created': False, 'force_push': False, 'new_functional_tests': 0,
 'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'confirmed': False}
path.write_text(json.dumps(receipt, indent=2) + '\n')
if before == PARENT:
    try:
        p = subprocess.run(command + ['push', '--porcelain', 'origin', COMMIT + ':' + REF],
                           cwd=WORK, env=env, capture_output=True, timeout=420)
        receipt['push'] = {'exit_code': p.returncode, 'stdout': p.stdout.decode(errors='replace'), 'stderr': p.stderr.decode(errors='replace')}
    except subprocess.TimeoutExpired as error:
        receipt['push'] = {'exit_code': None, 'timed_out': True,
                           'stdout': (error.stdout or b'').decode(errors='replace'), 'stderr': (error.stderr or b'').decode(errors='replace')}
    path.write_text(json.dumps(receipt, indent=2) + '\n')
else:
    receipt['push'] = {'not_needed': True}
try:
    receipt['remote_after'] = remote()
    receipt['confirmed'] = receipt['remote_after'] == COMMIT
except Exception as error:
    receipt['remote_read_error'] = str(error)
path.write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))
need(receipt['confirmed'], 'original commit still unconfirmed')
