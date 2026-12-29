"""Compute the intended non-destructive three-way merge solely from Git objects."""
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import hashlib
import json

P=Path(__file__).resolve().parent
def read(n):return json.loads((P/n).read_bytes())
def tsha(rows):
 rows=sorted(rows,key=lambda r:(r['path']+('/' if r['type']=='tree' else '')).encode())
 raw=b''.join(r['mode'].lstrip('0').encode()+b' '+r['path'].encode()+b'\0'+bytes.fromhex(r['sha']) for r in rows)
 return hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def entries(name):
 x=read(name);assert not x['truncated'] and tsha(x['tree'])==x['sha'];return {r['path']:dict(r) for r in x['tree']}

def main():
 plan=read('THREE_WAY_MERGE_PLAN.json');resolution=read('conflict/RESOLUTION.json');csv=read('CSV_ORIGINAL_RESTORATION.json')
 root=entries('merge/OURS_ROOT_TREE.json');research=entries('merge/OURS_RESEARCH_TREE.json');wsp25=entries('merge/OURS_WSP25_TREE.json')
 prefix='research/wsp_continuation_20261225_3b67/'
 updates=[dict(path=r['path'],mode=r['mode'],type=r['type'],sha=r['sha']) for r in plan['updates']]
 for r in updates:
  if not r['path'].startswith(prefix):continue
  name=r['path'][len(prefix):];assert '/' not in name
  assert r['sha'] is not None
  wsp25[name]={**r,'path':name}
 name='Hepta_WSP_Research_20261225_ZH.md'
 wsp25[name]={'path':name,'mode':'100644','type':'blob','sha':resolution['merged']['git_blob_sha'],'size':resolution['merged']['bytes']}
 updates.append({**wsp25[name],'path':prefix+name});updates[-1].pop('size')
 wsp25_sha=tsha(list(wsp25.values()))
 research['wsp_continuation_20261225_3b67']['sha']=wsp25_sha
 for r in updates:
  if r['path'].count('/')==1:research[r['path'].split('/')[-1]]={**r,'path':r['path'].split('/')[-1]}
 research_before=tsha(list(research.values()));root['research']['sha']=research_before;root_before=tsha(list(root.values()))
 sub=read('SUBTREE.json');rows={r['path']:dict(r) for r in sub['tree']}
 cpath='figures/Hepta_WSP_Third_Study_Pooled_20261226.csv'
 assert rows[cpath]['sha']=='0d67bd3c9e0bb600842b5968ae7ac2cbfd7dc1a3'
 rows[cpath]['sha']=csv['restored_git_blob_sha'];rows[cpath]['size']=csv['restored_bytes']
 children=defaultdict(list)
 for r in rows.values():
  parent=str(Path(r['path']).parent);children['' if parent=='.' else parent].append(r)
 @lru_cache(None)
 def rebuild(d):
  group=[]
  for r in children[d]:
   group.append({**r,'path':Path(r['path']).name,'sha':rebuild(r['path']) if r['type']=='tree' else r['sha']})
  return tsha(group)
 wsp29_after=rebuild('');research['wsp_continuation_20261226_29b5']['sha']=wsp29_after
 research_after=tsha(list(research.values()));root['research']['sha']=research_after;root_after=tsha(list(root.values()))
 expected={'schema':'ndu.complete-three-way-merge-expected-trees.v1','current_branch_parent':plan['ours'],'additional_main_parent':plan['main'],
  'merge_base':plan['base'],'three_way_only_updates':updates,'resolved_document':resolution['merged'],
  'restored_CSV':csv,'wsp25_merged_tree':wsp25_sha,'research_before_CSV':research_before,'root_before_CSV':root_before,
  'wsp29_after_CSV':wsp29_after,'research_after_CSV':research_after,'root_after_CSV':root_after,
  'expected_root_entries':[{k:r[k] for k in ['path','mode','type','sha']} for r in sorted(root.values(),key=lambda r:r['path'])],
  'preserves_all_other_55_our_root_objects':True,'resolves_one_document_by_retaining_both_sides':True,'main_ref_not_changed':True}
 (P/'EXPECTED_MERGE_TREES.json').write_text(json.dumps(expected,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
 print(json.dumps({k:expected[k] for k in ['wsp25_merged_tree','wsp29_after_CSV','root_before_CSV','root_after_CSV']}))

if __name__=='__main__':main()
