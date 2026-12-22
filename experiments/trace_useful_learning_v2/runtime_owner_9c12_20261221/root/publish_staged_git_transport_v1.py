"""Publish a reviewed staged tree using the existing authenticated Git remote.

GitHub REST calls are deliberately absent while the recorded API budget is
exhausted. This uses the unchanged Git transport and existing credential helper;
it does not change accounts, tokens, remotes, branch protection, or permissions.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

ROOT = Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
WORK = ROOT / 'payload'
BRANCH = 'research/trace-useful-learning-20261214'
LOCAL_REF = 'refs/heads/trace-recovery-candidate'
REMOTE_REF = 'refs/heads/' + BRANCH
prefix, body_file = sys.argv[1:]
if '/' in prefix or '..' in prefix:
    raise ValueError('invalid receipt prefix')
stage = json.loads((ROOT / (prefix + '-staging-receipt.json')).read_bytes())
body = Path(body_file).read_bytes()
env = dict(os.environ)
env.update(
    GIT_DIR=str(ROOT / 'repo.git'), GIT_WORK_TREE=str(WORK),
    GIT_INDEX_FILE=str(ROOT / 'publication.index'), GIT_NO_LAZY_FETCH='1',
    GIT_TERMINAL_PROMPT='0',
    GIT_ALTERNATE_OBJECT_DIRECTORIES='/private/tmp/hepta-source-closure-deps-d01ae8c518bc/repo.git/objects',
    GIT_AUTHOR_NAME='Codex', GIT_AUTHOR_EMAIL='codex@openai.com',
    GIT_COMMITTER_NAME='Codex', GIT_COMMITTER_EMAIL='codex@openai.com',
    PATH='/opt/homebrew/bin:' + os.environ.get('PATH', ''),
)
git_command = ['/usr/bin/git', '-c',
               'credential.helper=!/opt/homebrew/bin/gh auth git-credential']


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def git(args, data=None, timeout=120):
    result = subprocess.run(git_command + args, input=data, cwd=WORK,
                            env=env, capture_output=True, timeout=timeout)
    need(result.returncode == 0,
         repr((args, result.returncode, result.stdout.decode(errors='replace'),
               result.stderr.decode(errors='replace'))))
    return result.stdout


def remote_head():
    lines = git(['ls-remote', '--refs', 'origin', REMOTE_REF]).decode().splitlines()
    need(len(lines) == 1, 'remote branch missing or ambiguous')
    commit, ref = lines[0].split('\t')
    need(ref == REMOTE_REF and len(commit) == 40, 'unexpected remote ref')
    return commit


publication_path = ROOT / (prefix + '-publication.json')
commit_path = ROOT / (prefix + '-commit.json')
need(not publication_path.exists() and not commit_path.exists(),
     'receipt already exists; reconcile its original commit, do not create a new one')
parent = stage['parent']
need(git(['rev-parse', LOCAL_REF]).decode().strip() == parent, 'local parent changed')
need(sorted(git(['diff', '--cached', '--name-only', parent]).decode().splitlines())
     == sorted(stage['paths']), 'staged path set changed')
for name, digest in stage['file_sha256'].items():
    need(hashlib.sha256((WORK / name).read_bytes()).hexdigest() == digest,
         'worktree bytes changed: ' + name)
tree = git(['write-tree']).decode().strip()
need(tree == stage['tree'], 'staged tree changed')
need(git(['remote', 'get-url', 'origin']).decode().strip()
     == 'https://github.com/TrillionniumFoundation/hepta-private-ci.git',
     'unexpected remote URL')
before = remote_head()
need(before == parent, 'remote parent changed')
commit = git(['commit-tree', tree, '-p', parent], body).decode().strip()
git(['update-ref', LOCAL_REF, commit, parent])
receipt = {
    **stage, 'commit': commit, 'remote_before': before,
    'authenticated_github_identity_previously_verified': 'ProfHepta',
    'identity_verification_scope': 'existing session; no fresh REST identity request',
    'git_credential_helper_unchanged': True,
    'api_requests': 0, 'force_push': False,
    'publisher_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
}
commit_path.write_text(json.dumps(receipt, indent=2) + '\n')
try:
    push = subprocess.run(git_command + ['push', '--porcelain', 'origin',
                           LOCAL_REF + ':' + REMOTE_REF], cwd=WORK, env=env,
                          capture_output=True, timeout=600)
    receipt['push'] = {'exit_code': push.returncode,
                       'stdout': push.stdout.decode(errors='replace'),
                       'stderr': push.stderr.decode(errors='replace')}
except subprocess.TimeoutExpired as error:
    receipt['push'] = {'exit_code': None, 'timed_out': True,
                       'stdout': (error.stdout or b'').decode(errors='replace'),
                       'stderr': (error.stderr or b'').decode(errors='replace')}
publication_path.write_text(json.dumps(receipt, indent=2) + '\n')
try:
    receipt['remote_after'] = remote_head()
    receipt['confirmed'] = receipt['remote_after'] == commit
except Exception as error:
    receipt['remote_read_error'] = str(error)
    receipt['confirmed'] = False
publication_path.write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({
    'commit': commit, 'tree': tree, 'push': receipt['push'],
    'remote_after': receipt.get('remote_after'), 'confirmed': receipt['confirmed'],
    'changed_paths_count': len(stage['paths']),
    'root_readme_sha256': stage['file_sha256'].get('experiments/trace_useful_learning_v2/README.md'),
    'api_requests': 0,
}, indent=2))
need(receipt['confirmed'], 'remote state not confirmed; reconcile original commit')
