"""Publish a reviewed staged tree through the existing ProfHepta account.

The original preflight timeout is retained. The normal REST rate budget was
confirmed restored before this attempt. Remote identity/ref reads use that
existing account; push uses the same HTTPS remote and credential helper with
HTTP/1.1 and Git protocol v2. No force, account switch or persistent config edit.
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
git_command = ['/usr/bin/git', '-c', 'http.version=HTTP/1.1',
               '-c', 'protocol.version=2', '-c',
               'credential.helper=!/opt/homebrew/bin/gh auth git-credential']
api_requests = 0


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


def api(path):
    global api_requests
    api_requests += 1
    result = subprocess.run(['/opt/homebrew/bin/gh', 'api', path], cwd=WORK,
                            env=env, capture_output=True, timeout=60)
    need(result.returncode == 0, repr((path, result.returncode,
        result.stderr.decode(errors='replace'))))
    return json.loads(result.stdout)


def remote_head():
    value = api('repos/TrillionniumFoundation/hepta-private-ci/git/ref/heads/' + BRANCH)
    need(value['ref'] == REMOTE_REF and value['object']['type'] == 'commit',
         'unexpected remote ref object')
    commit = value['object']['sha']
    need(len(commit) == 40, 'unexpected remote commit')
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
need(api('user')['login'] == 'ProfHepta', 'authenticated account changed')
before = remote_head()
need(before == parent, 'remote parent changed')
stages = stage.get('review_stages', [])
need(len(stages) == 2 and stages[-1]['tree'] == tree, 'two reviewed stages required')
created_commits = []
previous_commit = parent
previous_tree = git(['rev-parse', parent + '^{tree}']).decode().strip()
stage_paths = set()
for number, item in enumerate(stages, 1):
    changed = sorted(git(['diff', '--name-only', previous_tree, item['tree']]).decode().splitlines())
    need(changed == sorted(item['paths']) and not (set(changed) & stage_paths), 'stage partition')
    for name in changed:
        need(hashlib.sha256(git(['show', item['tree'] + ':' + name])).hexdigest()
             == stage['file_sha256'][name], 'stage bytes changed')
    stage_paths.update(changed)
    stage_body = body if item.get('body_from_argument') else item['body'].encode()
    next_commit = git(['commit-tree', item['tree'], '-p', previous_commit], stage_body).decode().strip()
    created_commits.append({'stage': number, 'parent': previous_commit, 'tree': item['tree'],
                            'commit': next_commit, 'paths': changed})
    commit_path.write_text(json.dumps({'schema': 'hepta.review-stages.commit-construction.v1',
        'original_parent': parent, 'created_commits': created_commits,
        'complete': number == len(stages)}, indent=2) + '\n')
    previous_commit = next_commit
    previous_tree = item['tree']
need(stage_paths == set(stage['paths']), 'stages do not cover all changes')
commit = previous_commit
git(['update-ref', LOCAL_REF, commit, parent])
receipt = {
    **stage, 'commit': commit, 'created_commits': created_commits, 'remote_before': before,
    'authenticated_github_identity': 'ProfHepta',
    'identity_verification_scope': 'fresh existing-account gh api user',
    'prior_preflight_timeout_job': '1a29c4f0fc4-d253-815f',
    'network_diagnostic_jobs': ['1a29c56ba4a-d253-8201', '1a29c592b63-d253-824a', '1a29c5a5cef-d253-8274'],
    'git_http_version': 'HTTP/1.1', 'git_protocol_version': 2,
    'rest_budget_observed_remaining': 2551,
    'git_credential_helper_unchanged': True,
    'api_requests': api_requests, 'force_push': False,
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
receipt['api_requests'] = api_requests
publication_path.write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({
    'commit': commit, 'tree': tree, 'push': receipt['push'],
    'remote_after': receipt.get('remote_after'), 'confirmed': receipt['confirmed'],
    'changed_paths_count': len(stage['paths']),
    'root_readme_sha256': stage['file_sha256'].get('experiments/trace_useful_learning_v2/README.md'),
    'api_requests': api_requests,
}, indent=2))
need(receipt['confirmed'], 'remote state not confirmed; reconcile original commit')

