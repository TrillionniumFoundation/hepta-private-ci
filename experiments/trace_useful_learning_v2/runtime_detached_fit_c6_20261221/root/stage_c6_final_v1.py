from pathlib import Path, PurePosixPath
import base64
import hashlib
import json
import os
import subprocess
import sys


def need(value, message):
    if not value:
        raise RuntimeError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


root = Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
work = root / 'payload'
config_path = Path(sys.argv[1])
config = json.loads(config_path.read_bytes())
env = dict(os.environ)
env.update(GIT_DIR=str(root / 'repo.git'), GIT_WORK_TREE=str(work),
           GIT_INDEX_FILE=str(root / 'publication.index'), GIT_NO_LAZY_FETCH='1',
           GIT_ALTERNATE_OBJECT_DIRECTORIES='/private/tmp/hepta-source-closure-deps-d01ae8c518bc/repo.git/objects')


def git(args, data=None):
    r = subprocess.run(['/usr/bin/git'] + args, input=data, env=env,
                       cwd=work, capture_output=True, timeout=120)
    need(r.returncode == 0, repr((args, r.returncode, r.stderr.decode(errors='replace'))))
    return r.stdout


parent = config['parent']
need(git(['rev-parse', 'refs/heads/trace-recovery-candidate']).decode().strip() == parent,
     'local publication parent changed')
need(git(['rev-parse', parent + ':codex-rs']).decode().strip() == config['codex_tree'],
     'parent code subtree changed')
receipt_path = root / (config['receipt_prefix'] + '-staging-receipt.json')
need(not receipt_path.exists(), 'reconcile original staging receipt')
files = dict(config['files'])
root_readme = 'experiments/trace_useful_learning_v2/README.md'
need(root_readme not in files, 'root README uses append contract')
old_readme = git(['show', parent + ':' + root_readme])
need(digest(old_readme) == config['root_readme_sha256'], 'root README identity changed')
new_readme = old_readme + config['root_readme_append'].encode()
files[root_readme] = {'base64': base64.b64encode(new_readme).decode(),
                      'sha256': digest(new_readme), 'previous_sha256': digest(old_readme),
                      'bytes': len(new_readme)}
decoded = {}
for name, entry in files.items():
    p = PurePosixPath(name)
    need(not p.is_absolute() and '..' not in p.parts and str(p) == name,
         'unsafe repository path')
    need(name.startswith('experiments/trace_useful_learning_v2/') or name in config['source_paths'], 'outside reviewed source/document scope')
    need(('source' in entry) != ('base64' in entry), 'one source required')
    if 'source' in entry:
        src = Path(entry['source'])
        need(src.is_absolute() and src.is_file() and not src.is_symlink(), 'invalid input source')
        raw = src.read_bytes()
    else:
        raw = base64.b64decode(entry['base64'], validate=True)
    need(digest(raw) == entry['sha256'] and len(raw) == entry['bytes'], 'input changed ' + name)
    found = git(['ls-tree', '-z', parent, '--', name])
    previous = entry.get('previous_sha256')
    old = None
    if previous is None:
        need(not found, 'new file already tracked ' + name)
    else:
        need(bool(found), 'replacement missing ' + name)
        old = git(['show', parent + ':' + name])
        need(digest(old) == previous, 'previous identity changed ' + name)
    dest = work / name
    if dest.exists():
        need(dest.is_file() and not dest.is_symlink(), 'nonregular destination')
        need(dest.read_bytes() in (raw, old), 'unexpected preexisting destination ' + name)
    decoded[name] = raw

authored = set(config['whitespace_checked_paths']) | {root_readme}
need(authored <= set(files), 'unknown authored path')
production = sorted(config['production_paths'])
need(len(production) == 6 and set(production) <= set(decoded), 'six production files required')
need(all('/src/' in name and name in config['source_paths'] for name in production), 'production scope')
git(['read-tree', parent])
for name in production + sorted(set(decoded) - set(production)):
    raw = decoded[name]
    dest = work / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    dest.chmod(0o644)
    blob = git(['hash-object', '-w', '--stdin'], raw).decode().strip()
    git(['update-index', '--add', '--cacheinfo', '100644,' + blob + ',' + name])
    need(git(['cat-file', 'blob', blob]) == raw, 'Git stored bytes changed')
    if name == production[-1]:
        production_tree = git(['write-tree']).decode().strip()
        need(sorted(git(['diff', '--name-only', parent, production_tree]).decode().splitlines()) == production, 'first stage path scope')
tree = git(['write-tree']).decode().strip()
changed = git(['diff', '--name-only', '-z', parent, tree]).decode().strip('\0').split('\0')
need(sorted(changed) == sorted(files), 'unexpected changed path set')
need(git(['rev-parse', tree + ':codex-rs']).decode().strip() == config['final_codex_tree'], 'final code tree changed')
git(['diff', '--check', parent, tree, '--'] + sorted(authored))
receipt = {'schema': 'hepta.pinned-document-staging.v1', 'parent': parent, 'tree': tree,
           'paths': sorted(files), 'file_sha256': {p: files[p]['sha256'] for p in sorted(files)},
           'codex_tree': config['final_codex_tree'], 'source_paths': config['source_paths'], 'review_stages': [
               {'tree': production_tree, 'paths': production, 'body': config['production_commit_body']},
               {'tree': tree, 'paths': sorted(set(files)-set(production)), 'body_from_argument': True}], 'whitespace_checked_paths': sorted(authored),
           'immutable_evidence_preserved': sorted(set(files) - authored),
           'source_config_sha256': digest(config_path.read_bytes()),
           'source_stager_sha256': digest(Path(__file__).read_bytes())}
for previous, current, names, expected in [(parent, production_tree, production, 388), (production_tree, tree, sorted(set(config['source_paths'])-set(production)), 750)]:
    lines = git(['diff', '--numstat', previous, current, '--'] + names).decode().splitlines()
    need(sum(int(x) for line in lines for x in line.split('\t')[:2]) == expected, 'source stage size changed')
receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({'parent': parent, 'tree': tree, 'paths': len(files),
                  'root_readme_sha256': digest(new_readme), 'receipt': str(receipt_path),
                  'receipt_sha256': digest(receipt_path.read_bytes())}, indent=2))
