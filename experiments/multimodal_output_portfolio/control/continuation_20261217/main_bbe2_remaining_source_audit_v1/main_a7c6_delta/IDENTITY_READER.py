"""Saved Git metadata/source identity audit only. Never imports repository source."""
import collections
import difflib
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/main_bbe2_remaining_source_audit_v1')
OUT = BASE / 'main_a7c6_delta'
old = json.loads((BASE / 'FULL_TREE.json').read_text())
meta = json.loads((OUT / 'TREE_DERIVATION.json').read_text())
root = json.loads((OUT / 'ROOT_TREE.actual.json').read_text())
commit = json.loads((OUT / 'COMMIT.actual.json').read_text())
declared = json.loads((OUT / 'ALL_PATH_DELTA.json').read_text())
prior = json.loads((OUT / 'PRIOR_READ_230.json').read_text())
full_path = OUT / 'FULL_TREE_A7C6.json'
if full_path.exists():
    entries = json.loads(full_path.read_text())['entries']
else:
    parts = sorted((OUT / 'tree_parts').glob('*.json'))
    entries = [e for part in parts for e in json.loads(part.read_text())]
checks = []

def check(label, value):
    checks.append({'label': label, 'passed': bool(value)})
    if not value:
        raise ValueError(label)

check('fixed_before', old['commit'] == 'bbe2f802c42748a3fbc53ad04937058f0dc459d9')
check('fixed_after', meta['commit'] == commit['sha'] == 'a7c6c37848ffaddba8f4addd808c4a97945b3975')
check('fixed_after_tree', meta['root_tree'] == root['sha'] == commit['tree']['sha'] == 'fcf92c91d8d27e13aba7c1133f7d129dd71f424c')
check('not_truncated', root['truncated'] is False and all(x['truncated'] is False for x in meta['derivation']['refetched_subtrees']))
check('entries_unique', len({e['path'] for e in entries}) == len(entries))
old_by = {e['path']: e for e in old['entries']}
new_by = {e['path']: e for e in entries}
children = collections.defaultdict(list)
for e in entries:
    parent, _, name = e['path'].rpartition('/')
    children[parent].append((name, e))
directories = [''] + [e['path'] for e in entries if e['type'] == 'tree']
for path in directories:
    content = bytearray()
    ordered = sorted(children[path], key=lambda x: (x[0] + ('/' if x[1]['type'] == 'tree' else '')).encode())
    for name, e in ordered:
        mode = e['mode'].lstrip('0') if e['type'] == 'tree' else e['mode']
        content += mode.encode() + b' ' + name.encode() + b'\0' + bytes.fromhex(e['sha'])
    got = hashlib.sha1(b'tree ' + str(len(content)).encode() + b'\0' + content).hexdigest()
    expected = meta['root_tree'] if not path else new_by[path]['sha']
    check('tree:' + (path or '(root)'), got == expected)
for e in root['tree']:
    check('root_member:' + e['path'], all(new_by[e['path']][k] == e[k] for k in ('mode', 'type', 'sha')))
actual = []
for path in sorted(old_by.keys() | new_by.keys()):
    a, b = old_by.get(path), new_by.get(path)
    if a is None or b is None or any(a[k] != b[k] for k in ('mode','type','sha')):
        def compact(x):
            return None if x is None else {k: x.get(k) for k in ('sha','type','mode','size')}
        actual.append({'path': path, 'status': 'added' if a is None else 'deleted' if b is None else 'modified', 'old': compact(a), 'new': compact(b)})
check('complete_path_delta', actual == declared['changes'])
check('no_unrelated_root_change', [e['path'] for e in actual if '/' not in e['path']] == ['codex-rs'])
readback = []
check('prior230', len(prior) == len({e['path'] for e in prior}) == 230)
for item in prior:
    a, b = old_by[item['path']], new_by.get(item['path'])
    check('prior_identity:' + item['path'], a['sha'] == item['blob'] and a['size'] == item['bytes'])
    same = b is not None and all(a[k] == b[k] for k in ('mode','type','sha','size'))
    readback.append({'path': item['path'], 'prior_blob': a['sha'], 'current_blob': b['sha'] if b else None,
                     'current_bytes': b.get('size') if b else None, 'unchanged_full_read_inheritable': same,
                     'semantic_status': 'unchanged_prior_full_read' if same else 'changed_needs_exact_delta_read'})
changed_files = [e for e in actual if (e['new'] or e['old'])['type'] == 'blob']
identities, patches = [], []
patch_text = []
for item in changed_files:
    path = item['path']
    raw = (OUT / 'source' / path).read_bytes()
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    check('current_bytes:' + path, len(raw) == item['new']['size'])
    check('current_blob:' + path, blob == item['new']['sha'])
    identities.append({'path': path, 'status': item['status'], 'bytes':len(raw), 'lines':len(raw.decode().splitlines()),
                       'git_blob':blob, 'sha256':hashlib.sha256(raw).hexdigest(), 'source_executed':False})
    if item['status'] != 'modified':
        continue
    before = (OUT / 'prior_modified' / path).read_bytes()
    before_blob = hashlib.sha1(b'blob ' + str(len(before)).encode() + b'\0' + before).hexdigest()
    check('before_blob:' + path, len(before) == item['old']['size'] and before_blob == item['old']['sha'])
    a, b = before.decode().splitlines(keepends=True), raw.decode().splitlines(keepends=True)
    ops = difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes()
    rebuilt, reverse, changes = [], [], []
    for tag, i, j, k, l in ops:
        rebuilt.extend(a[i:j] if tag == 'equal' else b[k:l])
        reverse.extend(b[k:l] if tag == 'equal' else a[i:j])
        if tag != 'equal':
            changes.append({'tag':tag,'old_line_start0':i,'old_line_end0':j,'new_line_start0':k,'new_line_end0':l,
                            'old_text':''.join(a[i:j]),'new_text':''.join(b[k:l])})
    check('forward_full:' + path, ''.join(rebuilt).encode() == raw)
    check('reverse_full:' + path, ''.join(reverse).encode() == before)
    patches.append({'path':path,'before_blob':before_blob,'after_blob':blob,'changes':changes})
    patch_text.extend(difflib.unified_diff(a,b,fromfile='bbe2/'+path,tofile='a7c6/'+path,n=5))
manifest = {'schema':'hepta.bbe2-to-a7c6-complete-tree-delta.v1',
            'from_commit':old['commit'],'from_tree':old['root_tree'],'to_commit':meta['commit'],'to_tree':meta['root_tree'],
            'entries':len(entries),'files':sum(e['type']=='blob' for e in entries),
            'directories_excluding_root':sum(e['type']=='tree' for e in entries),'gitlinks':sum(e['type']=='commit' for e in entries),
            'tree_hashes_reconstructed':len(directories),'path_changes_including_tree_nodes':len(actual),
            'changed_file_count':len(changed_files),'added_files':sum(e['status']=='added' for e in changed_files),
            'modified_files':sum(e['status']=='modified' for e in changed_files),'deleted_files':sum(e['status']=='deleted' for e in changed_files),
            'prior208_unchanged':sum(e['unchanged_full_read_inheritable'] for e in readback[:208]),
            'prior208_changed':sum(not e['unchanged_full_read_inheritable'] for e in readback[:208]),
            'prior230_unchanged':sum(e['unchanged_full_read_inheritable'] for e in readback),
            'prior230_changed':sum(not e['unchanged_full_read_inheritable'] for e in readback),
            'identity_only_current_files':identities,'read_coverage_recheck':readback,
            'scope':'Full tree identity/delta and saved text hashes. New files are not semantically read merely by this reader. Commit message test claims are not checked CI results.',
            'git_compare_used':False,'repository_source_executed':False,'tests_run':False,'ref_updated':False}
for filename, value in [('FULL_TREE_A7C6.json',dict(meta, entries=entries)),('TREE_AND_COVERAGE_MANIFEST.json',manifest),
                        ('MODIFIED_SOURCE_DELTAS.json',patches),
                        ('IDENTITY_CHECKS.json',{'count':len(checks),'passed':all(x['passed'] for x in checks),'checks':checks,
                         'scope':'Pure metadata/source-byte audit only'})]:
    (OUT/filename).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')
(OUT/'MODIFIED_SOURCE_DIFF.patch').write_text(''.join(patch_text))
print(json.dumps({k:v for k,v in manifest.items() if k not in ('identity_only_current_files','read_coverage_recheck')}, ensure_ascii=False))
print(json.dumps({'checks':len(checks),'modified_blocks':sum(len(x['changes']) for x in patches)}, ensure_ascii=False))
