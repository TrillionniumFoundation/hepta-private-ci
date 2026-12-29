"""Complete object audit of the two-commit main delta; no candidate execution."""
from pathlib import Path
from collections import Counter,defaultdict
import ast,gzip,hashlib,json,zipfile

D=Path(__file__).resolve().parent;B=D.parent;PREFIX='research/wsp_continuation_20261226_29b5'
def read(p):return json.loads(p.read_bytes())
def git(raw,kind='blob'):return hashlib.sha1(kind.encode()+b' '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob_sha':git(raw)}
def save(n,x):(D/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n')

old=json.loads(gzip.decompress((B/'root_latest_main_delta_454/FULL_TREE_INVENTORY.json.gz').read_bytes()))
top,research,sub,commit,compare=(read(D/n) for n in ('ROOT_TREE.json','RESEARCH_TREE.json','SUBTREE.json','COMMIT.json','COMPARE.json'))
assert old['summary']['commit']=='731ae66ebe30e5b4591a149c1204d91d143eb571'
assert commit['sha']=='fa24ba17912cf340026b16662e2a3682af198858' and commit['tree']['sha']==top['sha']=='0f0aa4ab0ac92380511dfbb1b7039bab84b02a99'
assert compare['status']=='ahead' and compare['ahead_by']==2 and compare['behind_by']==0
assert compare['merge_base_commit']['sha']==old['summary']['commit']
assert not any(x['truncated'] for x in (top,research,sub))
previous={r['path']:r for r in old['rows']};rows={p:dict(r) for p,r in previous.items() if p!=PREFIX and not p.startswith(PREFIX+'/')}
newtop={r['path']:r for r in top['tree']};oldtop={p:r for p,r in previous.items() if '/' not in p}
assert set(newtop)==set(oldtop) and len(newtop)==56
for name,r in newtop.items():
 if name!='research':assert all(r[k]==oldtop[name][k] for k in ('mode','type','sha'))
assert research['sha']==newtop['research']['sha']
oldresearch={p.split('/')[-1]:r for p,r in previous.items() if p.startswith('research/') and p.count('/')==1}
assert set(oldresearch)=={r['path'] for r in research['tree']}
for r in research['tree']:
 if r['path']!=PREFIX.split('/')[-1]:assert all(r[k]==oldresearch[r['path']][k] for k in ('mode','type','sha'))
 else:assert r['sha']==sub['sha']
rows['research']['sha']=research['sha'];rows[PREFIX]={'path':PREFIX,'mode':'040000','type':'tree','sha':sub['sha']}
allpins={};newpins={};python=[];jsons=[];origins={}
for r in sub['tree']:
 item={k:r[k] for k in ('path','mode','type','sha')};item['path']=PREFIX+'/'+r['path']
 if 'size'in r:item['size']=r['size']
 rows[item['path']]=item
 if r['type']!='blob':continue
 candidates=[D/'new_sources'/r['path'],B/'root_latest_main_delta_454/new_sources'/r['path'],B/'root_latest_main_delta_448/new_sources'/r['path']]
 source=next(p for p in candidates if p.exists());raw=source.read_bytes()
 assert len(raw)==r['size'] and git(raw)==r['sha'],r['path']
 allpins[r['path']]=pin(raw);origins[r['path']]=str(source)
 if source==candidates[0]:
  newpins[r['path']]=pin(raw)
  if source.suffix=='.py':ast.parse(raw,filename=r['path']);python.append(r['path'])
  if source.suffix=='.json':json.loads(raw);jsons.append(r['path'])
assert len(allpins)==263 and len(newpins)==79
children=defaultdict(list)
for r in rows.values():
 p=str(Path(r['path']).parent);children['' if p=='.' else p].append(r)
directories={'':top['sha'],**{p:r['sha'] for p,r in rows.items() if r['type']=='tree'}};verified={}
for d,want in directories.items():
 ordered=sorted(children[d],key=lambda r:(Path(r['path']).name+('/' if r['type']=='tree' else '')).encode())
 raw=b''.join(r['mode'].lstrip('0').encode()+b' '+Path(r['path']).name.encode()+b'\0'+bytes.fromhex(r['sha']) for r in ordered)
 assert git(raw,'tree')==want,d;verified[d]=want
added=[p for p in rows if p not in previous and rows[p]['type']=='blob']
modified=[p for p in rows if p in previous and rows[p]['type']=='blob' and rows[p]['sha']!=previous[p]['sha']]
deleted=[p for p in previous if p not in rows]
assert len(added)==76 and set(modified)=={PREFIX+'/'+n for n in
 ('README.zh.md','SIX_MODULE_AUDIT_20261226_ZH.md','math/E6_Weight_Editing_Findings_20261226_ZH.md')} and not deleted
assert {r['filename'] for r in compare['files']}==set(added+modified)
summary={'schema':'hepta.complete-current-main-delta.v3','commit':commit['sha'],'previous_commit':old['summary']['commit'],
 'root_tree':top['sha'],'forward_commits':2,'types':dict(Counter(r['type'] for r in rows.values())),
 'directory_objects_independently_recomputed':len(verified),'unique_flat_entries':len(rows),
 'blob_bytes_from_Git_API':sum(r.get('size',0) for r in rows.values() if r['type']=='blob'),
 'added_blobs':len(added),'modified_blobs':len(modified),'deleted_entries':len(deleted),
 'all_added_or_modified_blobs_read_and_verified':len(newpins),'all_current_prefix_blobs_read_and_verified':len(allpins),
 'added_or_modified_source_bytes':sum(r['bytes'] for r in newpins.values()),'source_only_AST_parses':len(python),
 'JSON_syntax_reads':len(jsons),'all_other_55_top_level_objects_unchanged':True,
 'all_other_research_subtrees_unchanged':True,'runtime_and_hepta_types_source_unchanged':True,
 'complete_path_inventory':True,'complete_every_line_semantic_audit':False,'new_model_executions':0}
raw=(json.dumps({'summary':summary,'rows':sorted(rows.values(),key=lambda r:r['path'])},ensure_ascii=False,separators=(',',':'))+'\n').encode()
packed=gzip.compress(raw,compresslevel=9,mtime=0);assert gzip.decompress(packed)==raw;(D/'FULL_TREE_INVENTORY.json.gz').write_bytes(packed)
save('INVENTORY_SUMMARY.json',summary);save('DIRECTORY_IDENTITIES.json',verified)
save('ALL_PREFIX_BLOB_IDENTITIES.json',allpins);save('CHANGED_BLOB_IDENTITIES.json',newpins);save('SOURCE_ORIGINS.json',origins)
save('STATIC_SOURCE_COVERAGE.json',{'AST_only':python,'JSON_syntax_only':jsons,'candidate_imports':0,'candidate_executions':0})
reviews=[]
for n in ('FIFTH_BATCH_MANIFEST.json','SIXTH_BATCH_MANIFEST.json'):
 mf=read(D/'new_sources'/n);bad=[]
 entries=mf['items'] if n=='FIFTH_BATCH_MANIFEST.json' else [dict(path=p,**r) for p,r in mf['changed_files'].items()]
 for r in entries:
  actual=allpins.get(r['path'])
  if actual is None or any(actual[k]!=r[k] for k in ('bytes','sha256')):bad.append({'declared':r,'current':actual})
 reviews.append({'manifest':n,'entries':len(entries),'mismatches':bad,
  'scope':'Historical batch declarations compared with current commit; later legitimate edits need their declared historical source, not automatic defect labeling.'})
save('PUBLIC_BATCH_MANIFEST_REVIEW.json',{'commit':commit['sha'],'reviews':reviews,'original_manifests_unmodified':True})
archive=D/'CHANGED_BLOB_ORIGINALS.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for n in sorted(newpins):
  info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
  z.writestr(info,(D/'new_sources'/n).read_bytes())
with zipfile.ZipFile(archive) as z:
 assert set(z.namelist())==set(newpins) and z.testzip() is None
 for n,r in newpins.items():assert pin(z.read(n))==r
save('DELIVERY_IDENTITIES.json',{'changed_originals':pin(archive.read_bytes()),'inventory_gzip':pin(packed),'members':79})
print(json.dumps({'summary':summary,'new_manifest_reviews':reviews},ensure_ascii=False))
