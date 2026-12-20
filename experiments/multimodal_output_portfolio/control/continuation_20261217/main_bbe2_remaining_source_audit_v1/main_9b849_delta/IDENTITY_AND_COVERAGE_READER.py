"""Pure saved Git-tree/source-byte/coverage arithmetic. No repository code import."""
import collections
import difflib
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1')
OLD = BASE / 'main_a7c6_delta'
OUT = BASE / 'main_9b849_delta'
checks = []

def check(label, value):
    checks.append({'label': label, 'passed': bool(value)})
    if not value:
        raise ValueError(label)

def read(path):
    return json.loads(path.read_text())

def write(name, value, compact=False):
    (OUT/name).write_text(json.dumps(value, ensure_ascii=False, indent=None if compact else 2,
                                   separators=(',', ':') if compact else None)+'\n')

def clean(entry, prefix=''):
    return {k: (prefix+v if k=='path' else v) for k,v in entry.items() if k!='url'}

def git_blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

old = read(OLD/'FULL_TREE_A7C6.json')
old_entries = {e['path']: e for e in old['entries']}
root = read(OUT/'ROOT_TREE.actual.json')
codex = read(OUT/'CODEX_TREE.actual.json')
host = read(OUT/'HOST_TREE.actual.json')
neuron = read(OUT/'NEURON_TREE.actual.json')
commit = read(OUT/'COMMIT.actual.json')
comparison = read(OUT/'COMPARE.actual.json')
for name, node in [('root',root),('codex',codex),('host',host),('neuron',neuron)]:
    check('complete GET:'+name, node['truncated'] is False)
check('commit and root binding',commit['sha']=='9b849ab60cb26677831b3fcac409317093e9585e' and commit['tree']['sha']==root['sha']=='87bc796d1993c52fb13ebd1a45edd7b0cc446af2')
check('prior complete tree',old['complete'] and old['commit']==comparison['base']=='a7c6c37848ffaddba8f4addd808c4a97945b3975')
check('compare ancestry',comparison['status']=='ahead' and comparison['ahead_by']==comparison['total_commits']==6 and comparison['behind_by']==0)

new_root = {e['path']:clean(e) for e in root['tree']}
old_root = {p:e for p,e in old_entries.items() if '/' not in p}
check('root membership unchanged',set(new_root)==set(old_root))
check('only codex root changed',{p for p in new_root if new_root[p]!=old_root[p]}=={'codex-rs'})
new_codex = {'codex-rs/'+e['path']:clean(e,'codex-rs/') for e in codex['tree']}
old_codex = {p:e for p,e in old_entries.items() if p.startswith('codex-rs/') and p.count('/')==1}
check('codex membership unchanged',set(new_codex)==set(old_codex))
check('only host and neuron children changed',{p for p in new_codex if new_codex[p]!=old_codex[p]}=={'codex-rs/hepta-infer-worker-host','codex-rs/hepta-neuron'})
check('codex identity',new_root['codex-rs']['sha']==codex['sha'])
entries = dict(old_entries)
entries.update(new_root)
entries.update(new_codex)
for prefix,node in [('codex-rs/hepta-infer-worker-host',host),('codex-rs/hepta-neuron',neuron)]:
    check('subtree binding:'+prefix,entries[prefix]['sha']==node['sha'])
    entries = {p:e for p,e in entries.items() if not p.startswith(prefix+'/')}
    entries.update({prefix+'/'+e['path']:clean(e,prefix+'/') for e in node['tree']})

children = collections.defaultdict(list)
for path,entry in entries.items():
    parent,name = path.rsplit('/',1) if '/' in path else ('',path)
    children[parent].append((name,entry))
    check('tree parent exists:'+path,parent=='' or (parent in entries and entries[parent]['type']=='tree'))
tree_count = 0
for path,immediate in sorted(children.items()):
    ordered = sorted(immediate,key=lambda item:(item[0]+('/' if item[1]['type']=='tree' else '')).encode())
    raw = b''.join((('40000' if e['type']=='tree' else e['mode'])+' '+name).encode()+b'\0'+bytes.fromhex(e['sha']) for name,e in ordered)
    actual = hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    expected = root['sha'] if path=='' else entries[path]['sha']
    check('reconstructed tree:'+path,actual==expected)
    tree_count += 1

delta = []
for path in sorted(set(old_entries)|set(entries)):
    before,after = old_entries.get(path),entries.get(path)
    if before!=after:
        delta.append({'path':path,'status':'added' if before is None else 'deleted' if after is None else 'modified','before':before,'after':after})
file_delta = [x for x in delta if (x['after'] or x['before'])['type']=='blob']
check('compare matches independently derived file set',{(x['path'],x['status']) for x in file_delta}=={(x['filename'],x['status']) for x in comparison['files']})
check('eight added nine modified',collections.Counter(x['status'] for x in file_delta)=={'added':8,'modified':9})

identity = {x['path']:x for x in read(OUT/'SOURCE_FETCH_IDENTITIES.json')}
source_records = []
exact_deltas = []
for change in file_delta:
    path = change['path']; raw = (OUT/'source'/path).read_bytes()
    check('current source exact:'+path,git_blob(raw)==identity[path]['git_blob']==entries[path]['sha'] and len(raw)==entries[path]['size'])
    source_records.append({'path':path,'status':change['status'],'git_blob':git_blob(raw),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'lines':len(raw.decode().splitlines())})
    if change['status']=='modified':
        prior = (OUT/'prior_modified'/path).read_bytes()
        check('prior source exact:'+path,git_blob(prior)==old_entries[path]['sha'] and len(prior)==old_entries[path]['size'])
        a,b = prior.decode().splitlines(True),raw.decode().splitlines(True)
        segments=[]; rebuilt=[]; reverse=[]
        for op,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
            if op=='equal':
                rebuilt.extend(a[i:j]);reverse.extend(b[k:l])
            else:
                segments.append({'old_start_line':i+1,'new_start_line':k+1,'old':''.join(a[i:j]),'new':''.join(b[k:l])})
                rebuilt.extend(b[k:l]);reverse.extend(a[i:j])
        check('forward exact:'+path,''.join(rebuilt).encode()==raw)
        check('reverse exact:'+path,''.join(reverse).encode()==prior)
        exact_deltas.append({'path':path,'prior_blob':git_blob(prior),'current_blob':git_blob(raw),'segments':segments,'forward_exact':True,'reverse_exact':True})

prior_coverage = read(OLD/'CURRENT_COVERAGE.json')
prior_reviewed = {e['path']:e for e in prior_coverage['current_reviewed_files']}
new_full = [x for x in source_records if x['path'] not in prior_reviewed]
changed_old = [x for x in source_records if x['path'] in prior_reviewed]
check('244 prior plus10 new',len(prior_reviewed)==244 and len(new_full)==10 and len(changed_old)==7)
covered = {}
for path,prior in prior_reviewed.items():
    changed = next((x for x in changed_old if x['path']==path),None)
    if changed:
        check('changed inherited prior identity:'+path,prior['git_blob']==old_entries[path]['sha'])
        covered[path] = dict(changed,scope='prior_full_body_plus_complete_exact_delta_static_read')
    else:
        check('unchanged inherited identity:'+path,prior['git_blob']==entries[path]['sha'] and prior['bytes']==entries[path]['size'])
        covered[path] = {'path':path,'git_blob':entries[path]['sha'],'bytes':entries[path]['size'],'scope':'inherited_full_read_same_blob'}
for item in new_full:
    covered[item['path']] = dict(item,scope='full_text_static_semantics_no_execution',read_ranges='entire file')
check('254 current paths',len(covered)==254)

original_inventory = {x['path']:x for x in read(BASE/'INVENTORY.json')['files']}
classified=[]
for path,entry in sorted(entries.items()):
    if entry['type']!='blob':continue
    if path in original_inventory:
        kind=original_inventory[path]['inventory_class'];group=original_inventory[path]['directory_group']
    else:
        p=Path(path);group='/'.join(p.parts[:2])
        check('new Hepta scope:'+path,group in ['codex-rs/hepta-infer-worker-host','codex-rs/hepta-neuron'])
        if p.suffix=='.md':kind='documentation_or_license'
        elif p.suffix=='.rs' and (p.stem.endswith('_tests') or '_test_support' in p.stem):kind='test_or_test_support_source'
        elif p.suffix=='.rs':kind='implementation_candidate'
        else:raise ValueError(path)
    classified.append({'path':path,'inventory_class':kind,'directory_group':group,'read':path in covered})
remaining=collections.Counter(x['inventory_class'] for x in classified if not x['read'])
hepta_remaining=collections.Counter(x['inventory_class'] for x in classified if not x['read'] and x['directory_group'].startswith('codex-rs/hepta-'))
groups={}
for x in classified:
    if not x['directory_group'].startswith('codex-rs/hepta-'):continue
    group=groups.setdefault(x['directory_group'],{'all':collections.Counter(),'unread':collections.Counter()})
    group['all'][x['inventory_class']]+=1
    if not x['read']:group['unread'][x['inventory_class']]+=1
full={'schema':'hepta.repository.fixed-tree.derived-complete.v1','commit':commit['sha'],'root_tree':root['sha'],'complete':True,
      'derivation':{'base_commit':old['commit'],'base_tree':old['root_tree'],'complete_gets':['ROOT_TREE.actual.json','CODEX_TREE.actual.json','HOST_TREE.actual.json','NEURON_TREE.actual.json'],'unchanged_subtrees_reused_only_after_same_hash':True,'git_compare_used_for_crosscheck_only':True},'entries':sorted(entries.values(),key=lambda e:e['path'])}
write('FULL_TREE_9B849.json',full,compact=True)
write('ALL_PATH_DELTA.json',delta)
write('MODIFIED_SOURCE_DELTAS.json',exact_deltas)
write('SOURCE_IDENTITIES.json',source_records)
write('CURRENT_COVERAGE.json',{'schema':'hepta.9b849.incremental-semantic-coverage.v1','source_commit':commit['sha'],'source_tree':root['sha'],
 'prior_a7c6_full_file_count':244,'same_blob_inherited_count':237,'prior_full_plus_complete_delta_count':7,
 'new_full_read_files':new_full,'new_full_read_count':10,'new_full_lines':sum(x['lines'] for x in new_full),'new_full_bytes':sum(x['bytes'] for x in new_full),
 'current_reviewed_path_count':254,'current_reviewed_files':sorted(covered.values(),key=lambda x:x['path']),
 'remaining_repository_class_counts':dict(remaining),'remaining_hepta_class_counts':dict(hepta_remaining),
 'hepta_directory_counts':{k:{a:dict(b) for a,b in v.items()} for k,v in sorted(groups.items())},
 'scope':'Inherited exact bodies or complete old/new changed-block read, plus ten full files. No repository/scientific code, compiler, AST, tests or H/cloud invoked.',
 'repository_code_executed':False,'tests_executed':False,'ref_updated':False})
manifest={'schema':'hepta.a7c6-to-9b849-tree-and-coverage.v1','from_commit':old['commit'],'from_tree':old['root_tree'],'to_commit':commit['sha'],'to_tree':root['sha'],
 'entries':len(entries),'files':len(classified),'directories_excluding_root':sum(x['type']=='tree' for x in entries.values()),'gitlinks':sum(x['type']=='commit' for x in entries.values()),
 'tree_hashes_reconstructed':tree_count,'path_changes_including_tree_nodes':len(delta),'changed_file_count':len(file_delta),'added_files':8,'modified_files':9,'deleted_files':0,
 'prior244_unchanged':237,'prior244_changed':7,'new_full_read':10,'current_semantic_paths':254,
 'whole_repository_semantics_complete':False,'repository_code_executed':False,'tests_run':False,'ref_updated':False}
write('TREE_AND_COVERAGE_MANIFEST.json',manifest)
write('IDENTITY_AND_COVERAGE_CHECKS.json',{'schema':'hepta.saved-byte-coverage-checks.v1','count':len(checks),'passed':all(x['passed'] for x in checks),'checks':checks,'scope':'Pure saved Git identity, literal diff and coverage arithmetic. No scientific claim.'},compact=True)
print(json.dumps({'manifest':manifest,'checks':len(checks),'new_full_lines':sum(x['lines'] for x in new_full),'new_full_bytes':sum(x['bytes'] for x in new_full),'remaining_hepta':dict(hepta_remaining),'neuron':{k:dict(v) for k,v in groups['codex-rs/hepta-neuron'].items()}},ensure_ascii=False))
