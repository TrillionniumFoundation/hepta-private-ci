"""Read-only Git-object identity comparison. No project imports or execution."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
BASE = 'dae7d4d28e332fc0e6d1569a2b64e87ef4c3e958'
HEAD = '1dc642a0fa2ed57099c962476e4bbdd75de66ce9'

def read(name):
    return json.loads((ROOT / name).read_bytes())

def tree_sha(entries):
    entries = sorted(entries, key=lambda e: e['path'].encode() + (b'/' if e['type'] == 'tree' else b''))
    body = b''.join(e['mode'].lstrip('0').encode() + b' ' + e['path'].encode() + b'\0' + bytes.fromhex(e['sha']) for e in entries)
    return hashlib.sha1(b'tree ' + str(len(body)).encode() + b'\0' + body).hexdigest()

def check_tree(name, data):
    assert data['truncated'] is False
    expected = {'': data['sha']}
    children = {'': []}
    for row in data['tree']:
        path = row['path']
        assert not path.startswith('/') and all(x not in ('', '.', '..') for x in path.split('/'))
        parent, _, leaf = path.rpartition('/')
        children.setdefault(parent, []).append(dict(row, path=leaf))
        if row['type'] == 'tree':
            expected[path] = row['sha']
            if name in RECURSIVE:
                children.setdefault(path, [])
    records = []
    for directory, rows in children.items():
        got = tree_sha(rows)
        assert directory in expected and got == expected[directory], (name, directory, got, expected.get(directory))
        records.append({'response': name, 'directory': directory, 'sha': got, 'entries': len(rows)})
    return records

RECURSIVE = {'base_wsp', 'head_wsp', 'head_hcsn_audit', 'base_hcsn_tools', 'head_hcsn_tools'}
raw = read('TREE_RESPONSES.original.json')
trees = {name: json.loads(value) for name, value in raw.items()}
checks = []
for name, data in trees.items():
    checks.extend(check_tree(name, data))

def mapping(name, blobs=False):
    return {x['path']: x for x in trees[name]['tree'] if not blobs or x['type'] != 'tree'}

def different(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k, {}).get('sha') != b.get(k, {}).get('sha') or a.get(k, {}).get('mode') != b.get(k, {}).get('mode'))

root_before, root_after = mapping('base_root'), mapping('head_root')
assert different(root_before, root_after) == ['research', 'tools']
assert different(mapping('base_research'), mapping('head_research')) == ['hcsn_audit_20261227', 'wsp_continuation_20261226_29b5']
assert different(mapping('base_tools'), mapping('head_tools')) == ['hcsn']
assert root_before['research']['sha'] == trees['base_research']['sha']
assert root_after['research']['sha'] == trees['head_research']['sha']
assert root_before['tools']['sha'] == trees['base_tools']['sha']
assert root_after['tools']['sha'] == trees['head_tools']['sha']

parts = [
    ('research/wsp_continuation_20261226_29b5', 'base_wsp', 'head_wsp', 'research'),
    ('research/hcsn_audit_20261227', None, 'head_hcsn_audit', 'research'),
    ('tools/hcsn', 'base_hcsn_tools', 'head_hcsn_tools', 'tools'),
]
changed = []
for prefix, before, after, parent in parts:
    leaf = prefix.split('/', 1)[1]
    assert mapping('head_' + parent)[leaf]['sha'] == trees[after]['sha']
    if before:
        assert mapping('base_' + parent)[leaf]['sha'] == trees[before]['sha']
    a = mapping(before, True) if before else {}
    b = mapping(after, True)
    for path in different(a, b):
        changed.append({'path': prefix + '/' + path, 'before': a.get(path), 'after': b.get(path),
                        'status': 'added' if path not in a else 'removed' if path not in b else 'modified'})
changed.sort(key=lambda x: x['path'])
compare = read('COMPARE.tool.json')['structuredContent']
assert compare['base'] == BASE and compare['head'] == HEAD
assert compare['status'] == 'ahead' and compare['ahead_by'] == compare['total_commits'] == 15 and compare['behind_by'] == 0
assert compare['merge_base_commit']['sha'] == BASE
assert {x['path'] for x in changed} == {x['filename'] for x in compare['files']}
assert len(changed) == len(compare['files']) == 241
by_path = {x['filename']: x for x in compare['files']}
assert all(by_path[x['path']]['status'] == x['status'] for x in changed)
commits = json.loads(read('COMMIT_LIST.tool.json')['structuredContent']['content'])
assert len(commits) == 16 and commits[0]['sha'] == HEAD and commits[-1]['sha'] == BASE
for i in range(15):
    assert len(commits[i]['parents']) == 1 and commits[i]['parents'][0]['sha'] == commits[i+1]['sha']
report = {
    'schema': 'repo-audit.main-metadata-delta.v1', 'passed': True, 'base': BASE, 'head': HEAD,
    'root_trees': {'base': trees['base_root']['sha'], 'head': trees['head_root']['sha']},
    'complete_changed_path_inventory': True,
    'scope': 'Complete tree difference through equal-subtree pruning and complete recursive expansion of the three differing subtrees; not a full content read of the repository.',
    'tree_object_hash_checks': checks, 'tree_objects_verified': len(checks),
    'commit_chain': [{'sha': x['sha'], 'parents': [p['sha'] for p in x['parents']], 'message': x['commit']['message']} for x in commits],
    'changed_paths': changed,
    'counts': {'added': sum(x['status'] == 'added' for x in changed), 'modified': sum(x['status'] == 'modified' for x in changed), 'removed': sum(x['status'] == 'removed' for x in changed)},
    'unchanged_top_level': {k: v for k,v in root_before.items() if k not in ('research','tools')},
    'no_product_rust_or_docs_or_runtime_script_delta': True,
    'unavailable_attempts': ['Whole-root recursive tree request returned Transport closed; one sibling response was not captured after a local response-shape exception. Bounded subtree responses subsequently close the full difference.'],
    'science_calls': 0, 'candidate_imports': 0, 'CI_runs': 0, 'ref_mutations': 0,
}
out = ROOT / 'TREE_DELTA_VERIFICATION.json'
body = (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
with out.open('xb') as f:
    f.write(body)
assert out.read_bytes() == body
print(json.dumps({'path': str(out), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(), 'verified_tree_objects': len(checks), 'changed_paths': len(changed), 'counts': report['counts']}))
