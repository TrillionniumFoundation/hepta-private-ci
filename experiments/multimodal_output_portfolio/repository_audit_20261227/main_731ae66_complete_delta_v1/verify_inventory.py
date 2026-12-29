"""Extend the complete pinned repository inventory through its single-child delta."""
from pathlib import Path
from collections import Counter,defaultdict
import ast
import gzip
import hashlib
import json
import zipfile

P=Path(__file__).resolve().parent
B=P.parent
PREFIX='research/wsp_continuation_20261226_29b5'

def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob_sha':blob(raw)}
def save(name,value):
 (P/name).write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n')

def main():
 old=json.loads(gzip.decompress((B/'root_latest_main_delta_448/FULL_TREE_INVENTORY.json.gz').read_bytes()))
 top=json.loads((P/'ROOT_TREE.json').read_bytes());research=json.loads((P/'RESEARCH_TREE.json').read_bytes())
 sub=json.loads((P/'SUBTREE.json').read_bytes());commit=json.loads((P/'COMMIT.json').read_bytes())
 assert old['summary']['commit']=='0767cb0774c4ef2829f6b432d2f503ae95d9851e'
 assert commit['sha']=='731ae66ebe30e5b4591a149c1204d91d143eb571' and len(commit['parents'])==1
 assert commit['parents'][0]['sha']==old['summary']['commit']
 assert commit['tree']['sha']==top['sha']=='38c2da4efde2bceed3e6cf005ce86c65c1546116'
 assert not any(x['truncated'] for x in (top,research,sub))
 old_rows={r['path']:r for r in old['rows']};rows={p:dict(r) for p,r in old_rows.items() if p!=PREFIX and not p.startswith(PREFIX+'/')}
 old_top={p:r for p,r in old_rows.items() if '/' not in p};new_top={r['path']:r for r in top['tree']}
 assert set(old_top)==set(new_top) and len(old_top)==56
 for name,row in new_top.items():
  if name!='research':assert all(old_top[name][k]==row[k] for k in ('mode','type','sha'))
 assert research['sha']==new_top['research']['sha']
 old_research={p.split('/')[-1]:r for p,r in old_rows.items() if p.startswith('research/') and p.count('/')==1}
 assert set(old_research)=={r['path'] for r in research['tree']}
 for row in research['tree']:
  if row['path']!=PREFIX.split('/')[-1]:assert all(old_research[row['path']][k]==row[k] for k in ('mode','type','sha'))
  else:assert row['sha']==sub['sha']
 rows['research']['sha']=research['sha']
 rows[PREFIX]={'path':PREFIX,'mode':'040000','type':'tree','sha':sub['sha']}
 all_pins={};new_pins={};ast_sources=[];json_sources=[]
 for row in sub['tree']:
  name=row['path'];item={k:v for k,v in row.items() if k in ('path','mode','type','sha','size')};item['path']=PREFIX+'/'+name;rows[item['path']]=item
  if row['type']!='blob':continue
  source=P/'new_sources'/name
  changed=source.exists()
  if not changed:source=B/'root_latest_main_delta_448/new_sources'/name
  raw=source.read_bytes();assert len(raw)==row['size'] and blob(raw)==row['sha'],name
  all_pins[name]=pin(raw)
  if changed:
   new_pins[name]=pin(raw)
   if name.endswith('.py'):ast.parse(raw,filename=name);ast_sources.append(name)
   if name.endswith('.json'):json.loads(raw);json_sources.append(name)
 assert len(all_pins)==187 and len(new_pins)==120
 children=defaultdict(list)
 for row in rows.values():
  parent=str(Path(row['path']).parent);children['' if parent=='.' else parent].append(row)
 directories={'':top['sha'],**{p:r['sha'] for p,r in rows.items() if r['type']=='tree'}};verified={}
 for directory,expected in directories.items():
  ordered=sorted(children[directory],key=lambda r:(Path(r['path']).name+('/' if r['type']=='tree' else '')).encode())
  raw=b''.join(r['mode'].lstrip('0').encode()+b' '+Path(r['path']).name.encode()+b'\0'+bytes.fromhex(r['sha']) for r in ordered)
  got=hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest();assert got==expected,directory;verified[directory]=got
 added=[p for p in rows if p not in old_rows and rows[p]['type']=='blob']
 modified=[p for p in rows if p in old_rows and rows[p]['type']=='blob' and rows[p]['sha']!=old_rows[p]['sha']]
 deleted=[p for p in old_rows if p not in rows]
 assert len(added)==119 and modified==[PREFIX+'/README.zh.md'] and not deleted
 types=Counter(r['type'] for r in rows.values())
 summary={'schema':'hepta.complete-current-main-delta.v2','commit':commit['sha'],'root_tree':top['sha'],
  'previous_commit':old['summary']['commit'],'single_parent_delta':True,'changed_prefix':PREFIX,
  'added_blobs':len(added),'modified_blobs':len(modified),'deleted_entries':len(deleted),
  'types':dict(types),'unique_flat_entries':len(rows),'directory_objects_independently_recomputed':len(verified),
  'blob_bytes_from_Git_API':sum(r.get('size',0) for r in rows.values() if r['type']=='blob'),
  'all_current_prefix_blobs_read_and_verified':187,'all_added_or_modified_blobs_read_and_verified':120,
  'added_or_modified_source_bytes':sum(v['bytes'] for v in new_pins.values()),
  'source_only_AST_parses':len(ast_sources),'JSON_syntax_reads':len(json_sources),
  'all_other_55_top_level_objects_unchanged':True,'all_other_research_subtrees_unchanged':True,
  'complete_path_inventory':True,'complete_every_line_semantic_audit':False,
  'runtime_and_hepta_types_source_unchanged_from_prior_complete_inventory':True,'new_model_executions':0}
 encoded=(json.dumps({'summary':summary,'rows':sorted(rows.values(),key=lambda r:r['path'])},ensure_ascii=False,separators=(',',':'))+'\n').encode()
 archive=gzip.compress(encoded,compresslevel=9,mtime=0);assert gzip.decompress(archive)==encoded
 (P/'FULL_TREE_INVENTORY.json.gz').write_bytes(archive)
 save('INVENTORY_SUMMARY.json',summary);save('DIRECTORY_IDENTITIES.json',verified)
 save('ALL_PREFIX_BLOB_IDENTITIES.json',all_pins);save('CHANGED_BLOB_IDENTITIES.json',new_pins)
 save('STATIC_SOURCE_COVERAGE.json',{'AST_only':ast_sources,'JSON_syntax_only':json_sources,'candidate_imports':0,'candidate_executions':0})
 mf=json.loads((P/'new_sources/FOURTH_BATCH_MANIFEST.json').read_bytes());mismatches=[]
 for row in mf['files']:
  actual=all_pins.get(row['path'])
  if actual is None or any(actual[k]!=row[k] for k in ('bytes','sha256')):mismatches.append({'path':row['path'],'declared':row,'current':actual})
 save('PUBLIC_BATCH_MANIFEST_REVIEW.json',{'manifest':'FOURTH_BATCH_MANIFEST.json','entries':len(mf['files']),'mismatches':mismatches,
  'compared_to_commit':commit['sha'],'all_current_source_blobs_independently_git_verified':True,'original_manifest_not_modified':True})
 zpath=P/'CHANGED_BLOB_ORIGINALS.zip'
 with zipfile.ZipFile(zpath,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name in sorted(new_pins):
   entry=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o100644<<16
   z.writestr(entry,(P/'new_sources'/name).read_bytes())
 with zipfile.ZipFile(zpath) as z:
  assert z.testzip() is None and set(z.namelist())==set(new_pins)
  for name,expected in new_pins.items():assert pin(z.read(name))==expected
 save('DELIVERY_IDENTITIES.json',{'changed_originals':pin(zpath.read_bytes()),'inventory_gzip':pin(archive),'members':120})
 print(json.dumps({'summary':summary,'manifest_mismatches':mismatches,'delivery_bytes':zpath.stat().st_size},ensure_ascii=False))

if __name__=='__main__':main()
