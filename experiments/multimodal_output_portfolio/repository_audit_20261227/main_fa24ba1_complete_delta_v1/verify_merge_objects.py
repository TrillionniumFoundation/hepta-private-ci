"""Check fetched immutable merge objects against every audited source entry."""
from pathlib import Path
import hashlib,json
from collections import defaultdict

D=Path(__file__).resolve().parent
def read(p):return json.loads((D/p).read_bytes())
def digest(rows):
 ordered=sorted(rows,key=lambda r:(r['path']+('/' if r['type']=='tree' else '')).encode())
 raw=b''.join(r['mode'].lstrip('0').encode()+b' '+r['path'].encode()+b'\0'+bytes.fromhex(r['sha']) for r in ordered)
 return hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def stripped(rows):return [{k:r[k] for k in ('mode','path','type','sha')} for r in rows]
p=read('EXPECTED_MERGE.json')
root,research,prefix=(read('merge/'+n+'_actual.json') for n in ('root','research','prefix'))
assert read('merge/create_tree_actual.json')['sha']==p['expected_tree']
assert root['sha']==digest(root['tree'])==p['expected_tree']
assert research['sha']==digest(research['tree'])==p['expected_research']
assert stripped(root['tree'])==p['expected_root_entries']
assert not any(x['truncated'] for x in (root,research,prefix))
assert next(r['sha'] for r in root['tree'] if r['path']=='research')==research['sha']
assert next(r['sha'] for r in research['tree'] if r['path']=='wsp_continuation_20261226_29b5')==prefix['sha']==p['expected_prefix']
children=defaultdict(list);dirs={'':prefix['sha']}
for r in prefix['tree']:
 parent=str(Path(r['path']).parent);parent='' if parent=='.' else parent
 children[parent].append(dict(r,path=Path(r['path']).name))
 if r['type']=='tree':dirs[r['path']]=r['sha']
for name,want in dirs.items():assert digest(children[name])==want,name
actual={r['path']:r for r in prefix['tree'] if r['type']=='blob'}
main={r['path']:r for r in read('SUBTREE.json')['tree'] if r['type']=='blob'}
csv='figures/Hepta_WSP_Third_Study_Pooled_20261226.csv'
assert set(actual)==set(main) and len(actual)==263
for name,r in actual.items():
 if name==csv:
  assert r['sha']=='fe62e58c2f5604ef50b825d71a1b830d27cca138' and r['size']==2032
 else:assert all(r[k]==main[name][k] for k in ('mode','type','sha','size')),name
for r in p['updates']:
 short=r['path'].removeprefix('research/wsp_continuation_20261226_29b5/')
 assert actual[short]['sha']==r['sha'] and short!=csv
result={'schema':'hepta.current-main-followup-merge-review.v1','passed':True,
 'branch_parent':p['branch_parent'],'main_parent':p['main_parent'],'root_tree':root['sha'],
 'research_tree':research['sha'],'prefix_tree':prefix['sha'],'updated_blobs_verified':len(p['updates']),
 'current_prefix_blobs_verified':len(actual),'prefix_directory_objects_recomputed':len(dirs),
 'all_56_root_entries_exactly_match_plan':True,'restored_original_CSV_preserved':True,
 'all_other_current_main_prefix_blobs_exact':True,'new_scientific_calls':0,
 'main_and_HIA_refs_changed':False,'publication_ref_changed_by_this_reader':False}
(D/'ROOT_MERGE_OBJECT_REVIEW.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result))
