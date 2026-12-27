"""Expected conflict-free merge of79 main updates, preserving prior CSV repair."""
from pathlib import Path
import hashlib,json
from functools import lru_cache

D=Path(__file__).resolve().parent;B=D.parent;P='research/wsp_continuation_20261226_29b5'
def read(p):return json.loads(p.read_bytes())
def ident(rows):
 rows=sorted(rows,key=lambda r:(r['path']+('/' if r['type']=='tree' else '')).encode())
 raw=b''.join(r['mode'].lstrip('0').encode()+b' '+r['path'].encode()+b'\0'+bytes.fromhex(r['sha']) for r in rows)
 return hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

base=read(B/'root_latest_main_delta_454/SUBTREE.json')
new=read(D/'SUBTREE.json');ours=read(D/'merge/ours_prefix.json')
base_map={r['path']:r for r in base['tree']};ours_map={r['path']:r for r in ours['tree']}
csv='figures/Hepta_WSP_Third_Study_Pooled_20261226.csv'
assert set(base_map)==set(ours_map)
changes=[n for n in base_map if base_map[n]['type']=='blob' and base_map[n]['sha']!=ours_map[n]['sha']]
assert changes==[csv]
assert ours_map[csv]['sha']=='fe62e58c2f5604ef50b825d71a1b830d27cca138'
new_map={r['path']:dict(r) for r in new['tree']}
assert new_map[csv]['sha']==base_map[csv]['sha']
new_map[csv]['sha']=ours_map[csv]['sha'];new_map[csv]['size']=ours_map[csv]['size']
@lru_cache(None)
def tree(directory):
 rows=[]
 for path,row in new_map.items():
  parent=str(Path(path).parent)
  if ('' if parent=='.' else parent)!=directory:continue
  entry={k:row[k] for k in ('mode','type','sha')};entry['path']=Path(path).name
  if row['type']=='tree':entry['sha']=tree(path)
  rows.append(entry)
 return ident(rows)

prefix=tree('');research=read(D/'merge/ours_research.json');top=read(D/'merge/ours_root.json')
assert ident(research['tree'])==research['sha']=='501b901a18c3312a6421bff2270e954a3fa0918a'
assert ident(top['tree'])==top['sha']=='aeae1c87ca3c920f440323810202ddae13e2a5ca'
research_rows=[{k:r[k] for k in ('path','mode','type','sha')} for r in research['tree']]
for r in research_rows:
 if r['path']==P.split('/')[-1]:assert r['sha']==ours['sha'];r['sha']=prefix
research_sha=ident(research_rows)
root_rows=[{k:r[k] for k in ('path','mode','type','sha')} for r in top['tree']]
for r in root_rows:
 if r['path']=='research':r['sha']=research_sha
root_sha=ident(root_rows)
plan=read(D/'FETCH_PLAN.json')
updates=[{'path':P+'/'+r['path'],'mode':r['mode'],'type':'blob','sha':r['sha']} for r in plan]
assert len(updates)==79 and all(r['path']!=P+'/'+csv for r in updates)
result={'schema':'ndu.current-main-followup-merge.v1','verified_expected_objects':True,
 'branch_parent':'99d375bc909b2f416d0463ec96a757052e8dcf0a',
 'main_parent':'fa24ba17912cf340026b16662e2a3682af198858','merge_base':'731ae66ebe30e5b4591a149c1204d91d143eb571',
 'base_tree':top['sha'],'expected_tree':root_sha,'expected_research':research_sha,'expected_prefix':prefix,
 'expected_root_entries':root_rows,'updates':updates,'restored_CSV_preserved':True,
 'all_other55_branch_root_objects_preserved':True,'main_and_HIA_refs_changed':False,'conflicts':[]}
(D/'EXPECTED_MERGE.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('expected_root_entries','updates')}))
