from pathlib import Path
import hashlib,json,zipfile,os
B=Path('/workspace/scratch/bd719729a748/recovery_2243')
R=B/'moment_bank_hia_native_v1';D=B/'q29_actual_independent_review_v1'
payload={}
def add(name,path):
 assert name not in payload
 assert path.is_file() and not path.is_symlink()
 payload[name]=path.read_bytes()
f=json.loads((R/'SOURCE_FREEZE.json').read_bytes())
for x in f['files']:
 p=R/x['path'];b=p.read_bytes()
 assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256']
 add('frozen_source/'+x['path'],p)
add('frozen_source/SOURCE_FREEZE.json',R/'SOURCE_FREEZE.json')
for p in sorted((R/'actual_once').iterdir()):add('native_actual/'+p.name,p)
for p in sorted((B/'native_q29_local_execution_v2').rglob('*')):
 if p.is_file():add('local_execution_v2/'+str(p.relative_to(B/'native_q29_local_execution_v2')),p)
for n in ['run_local_bounded_once.py','LOCAL_METADATA.json']:add('local_wrapper_v1_history/'+n,B/'native_q29_local_execution_v1'/n)
add('source_review/INDEPENDENT_SOURCE_REVIEW.json',R/'qualification_review/INDEPENDENT_SOURCE_REVIEW.json')
add('source_review/READONLY_BINDING_RECEIPTS.json',D/'SOURCE_READONLY_BINDING_RECEIPTS.json')
for n in ['BOUND_SOURCE_STATIC_CHECK.json','CORE_ANALYSIS.pending_cloud.json']:add('source_review/pre_environment_static/'+n,B/'q29_independent_source_review_v1'/n)
for n in ['ACTUAL_Q29_INDEPENDENT_REVIEW.json','READ_FILE_IDENTITIES.json','READONLY_CHECK_TOOL_RETURN.json']:add('independent_review/'+n,D/n)
add('independent_review/verify_q29_actual_saved_only.py',B/'verify_q29_actual_saved_only.py')
add('README_ZH.md',D/'README_ZH.md')
manifest={'schema':'hepta.q29-native-complete-archive-manifest.v1','inventory_excludes_itself':True,'frozen_source_tree':'cb49dd74618bb570db0bd488dc0df6fb55e7da85','original_scientific_dispatches':1,'reviewer_added_native_calls':0,'production_adoption_count':0,'files':[{'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in sorted(payload.items())]}
manifest_raw=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
mp=D/'COMPLETE_ARCHIVE_MANIFEST.json'
with mp.open('xb') as g:g.write(manifest_raw);g.flush();os.fsync(g.fileno())
payload['COMPLETE_ARCHIVE_MANIFEST.json']=manifest_raw
zp=D/'Q29_NATIVE_COMPLETE_EVIDENCE.zip'
with zp.open('xb') as zf:
 with zipfile.ZipFile(zf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n,b in sorted(payload.items()):
   i=zipfile.ZipInfo(n,date_time=(2027,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100644<<16;z.writestr(i,b)
 zf.flush();os.fsync(zf.fileno())
with zipfile.ZipFile(zp) as z:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==len(payload)
 for n,b in payload.items():assert z.read(n)==b
raw=zp.read_bytes()
receipt={'schema':'hepta.q29-native-complete-archive-receipt.v1','path':str(zp),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'members':len(payload),'uncompressed_bytes':sum(map(len,payload.values())),'every_member_readback_exact':True,'manifest_bytes':len(manifest_raw),'manifest_sha256':hashlib.sha256(manifest_raw).hexdigest(),'new_scientific_calls':0}
with (D/'COMPLETE_ARCHIVE_RECEIPT.json').open('x') as g:json.dump(receipt,g,indent=2,sort_keys=True);g.write('\n');g.flush();os.fsync(g.fileno())
fd=os.open(str(D),os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps(receipt,sort_keys=True))
