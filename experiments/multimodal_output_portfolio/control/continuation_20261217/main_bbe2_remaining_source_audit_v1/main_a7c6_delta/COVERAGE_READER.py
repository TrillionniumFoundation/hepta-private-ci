"""Pure fixed-tree classification and already-read coverage ledger verification."""
import collections
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/main_bbe2_remaining_source_audit_v1')
OUT = BASE / 'main_a7c6_delta'
tree = json.loads((OUT/'FULL_TREE_A7C6.json').read_text())
inventory = json.loads((BASE/'INVENTORY.json').read_text())
before = {e['path']:e for e in inventory['files']}
prior = json.loads((OUT/'PRIOR_READ_230.json').read_text())
review = json.loads((OUT/'READ_LEDGER.json').read_text())
base_check = json.loads((OUT/'IDENTITY_CHECKS.json').read_text())
metadata = json.loads((OUT/'TREE_AND_COVERAGE_MANIFEST.json').read_text())
entries = {e['path']:e for e in tree['entries']}
checks=[]

def check(name,value):
    checks.append({'label':name,'passed':bool(value)})
    if not value:
        raise ValueError(name)

check('2054_identity_prerequisite',base_check['passed'] and base_check['count']==2054)
check('fixed_current',tree['commit']==review['fixed_commit']==metadata['to_commit'])
check('fixed_tree',tree['root_tree']==review['fixed_tree']==metadata['to_tree'])
covered={e['path']:{'path':e['path'],'git_blob':entries[e['path']]['sha'],'bytes':entries[e['path']]['size'],
         'scope':'inherited_full_read_same_blob'} for e in prior}
check('prior230_unique',len(covered)==230)
expected_changes={e['path'] for e in metadata['read_coverage_recheck'] if not e['unchanged_full_read_inheritable']}
check('six_deltas_scope',expected_changes=={e['path'] for e in review['updated_prior_files']} and len(expected_changes)==6)
for e in review['updated_prior_files']:
    check('prior_updated:'+e['path'],before[e['path']]['blob']==e['prior_blob'] and entries[e['path']]['sha']==e['current_blob'])
    covered[e['path']]['scope']='prior_full_body_plus_complete_exact_delta_static_read'
fresh=[]
for e in review['full_new_files']:
    p=e['path']
    raw=(OUT/'source'/p).read_bytes()
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    check('new_path:'+p,p not in covered)
    check('bytes_blob:'+p,len(raw)==e['bytes']==entries[p]['size'] and blob==e['git_blob']==entries[p]['sha'])
    check('lines_scope:'+p,len(raw.decode().splitlines())==e['lines'] and e['read_ranges']=='entire file')
    item=dict(e,sha256=hashlib.sha256(raw).hexdigest())
    fresh.append(item)
    covered[p]=item
check('14new_244current',len(fresh)==14 and len(covered)==244)
check('2757lines_108268bytes',sum(e['lines'] for e in fresh)==2757 and sum(e['bytes'] for e in fresh)==108268)
files=[]
new_classes=collections.Counter()
for e in tree['entries']:
    if e['type']!='blob':
        continue
    p=e['path']
    if p in before:
        kind,group=before[p]['inventory_class'],before[p]['directory_group']
    else:
        path=Path(p)
        check('known_new_scope:'+p,p.startswith('codex-rs/hepta-infer-worker-host/') or p.startswith('codex-rs/hepta-neuron/'))
        group='/'.join(path.parts[:2])
        if path.suffix=='.md':
            kind='documentation_or_license'
        elif path.suffix=='.rs' and (path.stem.endswith('_tests') or '_test_support' in path.stem):
            kind='test_or_test_support_source'
        elif path.suffix=='.rs':
            kind='implementation_candidate'
        else:
            raise ValueError('unexpected new classification:'+p)
        new_classes[kind]+=1
    files.append({'path':p,'inventory_class':kind,'directory_group':group,'read':p in covered})
check('24_added_classes',dict(new_classes)=={'documentation_or_license':2,'implementation_candidate':9,'test_or_test_support_source':13})
remaining=collections.Counter(e['inventory_class'] for e in files if not e['read'])
hepta_remaining=collections.Counter(e['inventory_class'] for e in files if not e['read'] and e['directory_group'].startswith('codex-rs/hepta-'))
groups={}
for e in files:
    if not e['directory_group'].startswith('codex-rs/hepta-'):
        continue
    group=groups.setdefault(e['directory_group'],{'all':collections.Counter(),'unread':collections.Counter()})
    group['all'][e['inventory_class']]+=1
    if not e['read']:
        group['unread'][e['inventory_class']]+=1
neuron=groups['codex-rs/hepta-neuron']
check('neuron50impl',neuron['all']['implementation_candidate']==50 and neuron['unread']['implementation_candidate']==0)
check('neuron52test4examples_unread',neuron['unread']['test_or_test_support_source']==52 and neuron['unread']['example_source']==4)
manifest={'schema':'hepta.a7c6.incremental-semantic-coverage.v1','source_commit':tree['commit'],'source_tree':tree['root_tree'],
          'prior_bbe2_full_file_count':230,'same_blob_inherited_count':224,'prior_full_plus_complete_delta_count':6,
          'new_full_read_files':fresh,'new_full_read_count':len(fresh),'new_full_lines':2757,'new_full_bytes':108268,
          'current_reviewed_path_count':len(covered),'current_reviewed_files':list(covered.values()),
          'added_inventory_classes':dict(new_classes),'remaining_repository_class_counts':dict(remaining),
          'remaining_hepta_class_counts':dict(hepta_remaining),
          'hepta_directory_counts':{k:{a:dict(b) for a,b in v.items()} for k,v in sorted(groups.items())},
          'new13_test_support_scope':'Fetched and exact byte identities checked; symbol discovery only, not full semantic read or execution.',
          'scope':'Coverage is inherited exact bodies or complete changed-block review plus newly read files. Not full-repository functional verification.',
          'repository_code_executed':False,'tests_executed':False,'ref_updated':False}
(OUT/'CURRENT_COVERAGE.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
(OUT/'COVERAGE_CHECKS.json').write_text(json.dumps({'count':len(checks),'passed':all(e['passed'] for e in checks),'checks':checks,'scope':'Pure saved-source bytes and coverage arithmetic.'},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'count':len(checks),'current_paths':len(covered),'new_full':len(fresh),'remaining':dict(remaining),'hepta_remaining':dict(hepta_remaining),'neuron_unread':dict(neuron['unread'])},ensure_ascii=False))
