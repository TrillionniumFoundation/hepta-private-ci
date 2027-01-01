import hashlib,json,os,re,subprocess,sys
from pathlib import Path
c=json.load(sys.stdin)
os.environ['GIT_NO_LAZY_FETCH']='1'
os.environ['GIT_TERMINAL_PROMPT']='0'
def ident(b):
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob_sha1':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def read(p,row=None):
 p=Path(p);assert p.is_file() and not p.is_symlink(),str(p)
 b=p.read_bytes()
 if row:assert len(b)==row['bytes'] and ident(b)['sha256']==row['sha256'],str(p)
 return b
def scan(x,path):
 if isinstance(x,dict):
  for k,v in x.items():
   if k.lower() in {'launch_nonce','lease_key','session_key','access_token','refresh_token','password'} and v:raise ValueError('private field '+k+' in '+path)
   scan(v,path)
 elif isinstance(x,list):
  for v in x:scan(v,path)
def textcheck(b,path):
 s=b.decode();suffix=Path(path).suffix
 assert suffix not in {'.pt','.npz','.npy','.zip','.db','.sqlite','.f32','.bin'},path
 if suffix=='.json':scan(json.loads(s),path)
 if suffix=='.jsonl':
  for line in s.splitlines():
   if line:scan(json.loads(line),path)
 return s
R=Path(c['publication_checkout']);base=c['approved_base']
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=R).decode().strip()==base
assert not subprocess.check_output(['git','status','--porcelain=v1','--untracked-files=all'],cwd=R)
known={}
for z in subprocess.check_output(['git','ls-tree','-r','-z',base],cwd=R).split(b'\0'):
 if z:
  left,name=z.split(b'\t',1);known[name.decode()]=left.decode().split()[2]
assert not any(p.startswith(c['canonical']+'/') for p in known)
inv=json.loads(read(c['inventory']['path'],c['inventory']))
assert inv['passed'] and inv['actual_public_count']==678
rows=list(inv['files'])
for row in rows:
 b=read(row['source_path'],row);textcheck(b,row['relative_path'])
 assert ident(b)['git_blob_sha1']==row['git_blob_sha1']
 for old in row['existing_identical_git_paths']:assert known[old]==row['git_blob_sha1']
root=Path(c['publication_root']);root.mkdir(exist_ok=False)
snapshot=root/'snapshot';snapshot.mkdir()
generated=root/'generated_originals';generated.mkdir()
def addfile(p,relative,category,expected=None):
 b=read(p,expected);s=textcheck(b,relative)
 rows.append({'source_path':str(p),'original_path':str(p),'relative_path':relative,**ident(b),'category':category,'physical_lines':len(s.splitlines()),'counted_handwritten_lines':0 if Path(p).suffix in {'.json','.jsonl','.log','.stdout','.stderr'} else len(s.splitlines()),'existing_identical_git_paths':[],'existing_identical_commit':None,'line_classification':'Full source/history text counted; machine metadata mechanical'})
def generate(relative,text,category):
 p=generated/relative;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(text.encode())
 addfile(p,relative,category)
for x in c['additional']:addfile(x['source_path'],x['relative_path'],x['category'],x)
generate('README_ZH.md',c['readme'],'interpretation')
generate('ORIGINAL_ALIAS_INDEX_V1.json',json.dumps({'schema':'hepta.selector-original-alias-index.v1','aliases':inv['aliases'],'private_original_projections':inv['redactions'],'no_private_original_bytes_copied':True},ensure_ascii=False,sort_keys=True,indent=2)+'\n','publication_metadata')
prep=Path(c['preparation_directory'])
addfile(prep/'INVENTORY_V2.py','publication_preparation/INVENTORY_V2.py','publication_preparation')
addfile(prep/'INPUT_CONFIG_V2.json','publication_preparation/INPUT_CONFIG_V2.json','publication_metadata')
for name in ['INVENTORY_V1.py','INPUT_CONFIG_V1.json','original.stderr','original.stdout','FAILURE_RECORD.json']:
 addfile(prep/'preparation_history_v1'/name,'publication_preparation/history_v1/'+name,'publication_preparation')
generate('publication_preparation/BUILD_SNAPSHOT_V1.py',c['builder_source'],'publication_preparation')
scope={'schema':'hepta.selector-publication-scope.v1','actual_job_id':'1a2c5eb28cc-49c7-1eeca','source_freeze_sha256':'0e74cbe13d65658fe2ba3c76950001d0a9fedf780759218fdfa6327f56303077','root_actual_gate_sha256':'98524331249e07aef4e9a166f291275b96dc8b1ebb3d5d752a00dd2e0230fca7','actual_public_members':678,'frozen_science_files':94,'functional_numerical_recovery_passed':True,'all_four_economic_advantages_negative':True,'private_payloads_published':0,'scientific_calls_during_publication':0,'original_inclusive_capacity_scope_unchanged':True,'raw_failed_metadata_remains_private':inv['redactions'],'line_accounting':'Full new/historical text counted in strict <500 line groups. Exact pre-existing Git blobs have explicit base/path evidence. JSON/JSONL/TSV/logs are immutable machine copies.'}
generate('PUBLICATION_SCOPE_V1.json',json.dumps(scope,ensure_ascii=False,sort_keys=True,indent=2)+'\n','publication_metadata')
def bucket(row):
 p=row['relative_path'];n=Path(p).name
 if row['existing_identical_git_paths'] and row['category']=='science_source':return '01_prior_dependency_snapshots'
 if row['category']=='science_source':
  rel=p[len('actual/science_repo/'):]
  if rel in c['scientific_group_map']:return '20_'+c['scientific_group_map'][rel]
  if rel in c['core_group_map']:return '10_'+c['core_group_map'][rel]
  if '/shared_capture_conditional_data_v1/' in rel:
   if n in {'__init__.py','DATA_CONTRACT_V1_ZH.md','bank_contract.py','policy_inputs.py','prepare_bank.py'}:return '02_data_contract_and_preparation'
   if n in {'bank_io.py','capture_registry.py','capture_trajectory.py'}:return '03_data_registry_and_trajectory'
   if n in {'collect_bank.py','collect_one.py','trace_files.py','trace_meter.py','PRE_RUN_PROTOCOL_V1_ZH.md'}:return '04_sealed_collection_and_meter'
   return '05_postseal_terminal_scoring'
  return '08_inherited_source_metadata'
 if row['category']=='transport_source':
  return '30_transport_execution' if n in {'RUN_SELECTOR.py','retention_io.py','TRANSPORT_PROTOCOL_V1_ZH.md'} else '31_transport_build_and_whitelist'
 if row['category']=='actual_result':
  m=re.search(r'actual/results/([0-3])_',p)
  if m:return '70_request_'+m.group(1)+'_actual_records'
  if '/recovery/' in p:return '74_fresh_process_recovery'
  return '75_numeric_seals_and_actual_gates'
 if 'source_history/' in p:return '40_history_'+p.split('source_history/',1)[1].split('/')[0]
 if row['category'] in {'owner_observation_history','fraction_empty_prefix_history'} or n in {'REVISION_V2.patch','CORE_REVISION_V2.patch','AUTHORIZATION_REVISION.patch'}:return '49_reviewed_identity_revisions'
 if row['category'] in {'actual_review','root_review','source_review'}:return '80_independent_and_root_reviews'
 if row['category']=='interpretation':return '90_readout'
 if row['category']=='publication_preparation':return '95_publication_preparation'
 return '85_source_and_run_metadata'
bins={}
for row in rows:bins.setdefault(bucket(row),[]).append(row)
groups=[]
for name,items in sorted(bins.items()):
 items.sort(key=lambda r:(Path(r['relative_path']).name.replace('.patch',''),r['relative_path']))
 current=[];lines=0;part=1
 def close(items,count,part):
  if not items:return
  group=name+'_'+str(part).zfill(2)
  for r in items:r['group']=group
  groups.append({'name':group,'message':'Archive conditional selector '+name.split('_',1)[1].replace('_',' ')+(' part '+str(part) if part>1 else ''),'file_count':len(items),'handwritten_lines':count})
 for row in items:
  n=row['counted_handwritten_lines'];assert 0<=n<500,(row['relative_path'],n)
  if current and lines+n>=500:close(current,lines,part);current=[];lines=0;part+=1
  current.append(row);lines+=n
 close(current,lines,part)
assert len(set(r['relative_path'] for r in rows))==len(rows)
evidence={}
for r in rows:
 if r['category'] in {'actual_review','root_review','source_review'}:
  evidence.setdefault(Path(r['original_path']).name,[]).append({k:r[k] for k in ['relative_path','original_path','bytes','sha256']})
generate('EVIDENCE_INDEX_V1.json',json.dumps({'schema':'hepta.selector-evidence-index.v1','files':evidence},ensure_ascii=False,indent=2)+'\n','publication_metadata')
rows[-1]['group']='99_manifest_and_evidence'
groups.append({'name':'99_manifest_and_evidence','message':'Seal conditional selector publication identities and original mapping','file_count':1,'handwritten_lines':0})
final=[];destinations=set()
for row in rows:
 rel=c['canonical']+'/'+row['relative_path']
 assert rel not in known and not (R/rel).exists() and rel not in destinations;destinations.add(rel)
 b=read(row['source_path'],row);textcheck(b,rel)
 target=snapshot/rel;target.parent.mkdir(parents=True,exist_ok=True)
 with target.open('xb') as f:f.write(b)
 assert target.read_bytes()==b
 final.append({**row,'relative_path':rel,'source_path':str(target),'original_path':row['source_path'],'publication_precondition':{'kind':'absent'}})
assert sum(r['relative_path'].startswith(c['canonical']+'/actual/') for r in final)==678
assert sum('/actual/science_repo/' in r['relative_path'] for r in final)==94
for r in final:read(r['original_path'],r)
all_paths={r['relative_path'] for r in final}
for target in re.findall(r'\]\(([^)]+)\)',c['readme']):
 if not target.startswith(('https:','http:','#')):assert c['canonical']+'/'+target in all_paths,target
manifest={'schema':'hepta.publication-manifest.v1','status':'FROZEN_PUBLICATION_SNAPSHOT','source_directory':str(snapshot),'destination_directory':'','approved_base':base,'manifest_self_group':'99_manifest_and_evidence','files':final,'groups':groups,'file_count_excluding_manifest':len(final),'total_bytes_excluding_manifest':sum(r['bytes'] for r in final),'actual_public_file_count':678,'science_source_file_count':94,'original_aliases':inv['aliases'],'private_original_redactions':inv['redactions'],'scope':scope}
name=c['canonical']+'/PUBLICATION_MANIFEST_V1.json'
m=snapshot/name;b=(json.dumps(manifest,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
with m.open('xb') as f:f.write(b)
assert len([p for p in snapshot.rglob('*') if p.is_file()])==len(final)+1
publisher={'name':c['publication_name'],'source_directory':str(snapshot),'approved_base':base,'manifest_sha256':ident(b)['sha256'],'manifest_name':name,'destination_directory':'','groups':[{'group':g['name'],'message':g['message']} for g in groups],'file_count':len(final)+1,'allow_existing_directory':True}
def save(n,obj):
 b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with (root/n).open('xb') as f:f.write(b)
 return {'path':str(root/n),**ident(b)}
pc=save('PUBLISHER_CONFIG_V1.json',publisher)
receipt={'schema':'hepta.selector-publication-preparation.v1','passed':True,'manifest':{'path':str(m),**ident(m.read_bytes())},'publisher_config':pc,'files_including_manifest':len(final)+1,'total_payload_bytes':sum(r['bytes'] for r in final),'groups':groups,'original_public_count':678,'science_count':94,'private_payload_count':0,'all_originals_unchanged':True,'all_destinations_absent_at_base':True,'no_science_or_git_operations':True,'inventory':c['inventory']}
rp=save('PREPARE_RECEIPT_V1.json',receipt)
print(json.dumps({'passed':True,'manifest':receipt['manifest'],'files':len(final)+1,'payload_bytes':receipt['total_payload_bytes'],'groups':groups,'publisher_config':pc,'prepare_receipt':rp},ensure_ascii=False))
