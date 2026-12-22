"""Read exact completed evidence; create one private evidence ZIP, no model calls."""
from pathlib import Path
import hashlib,json,os,stat,zipfile,io
ROOT=Path('/tmp/wsp0b80-runtime-admission-20261221-v1/rank4_subset1024_wsp601614_v75')
STATE=ROOT.parent/'controller-state/weight-artifacts-v1'
RESULT_SHA='b348904260c7894857568dcf1803d92b441cbc925d1b7a94f5e08a32f6eeedcf'
NAMES=['run_subset_once.py','PROTOCOL.json','EXPECTED_TOOL_CONTRACTS.json','PATCH_REQUEST.json',
 'inputs/BASELINE_RANK4.safetensors','inputs/FULL_CANDIDATE_REFERENCE.safetensors','inputs/EXPECTED_SUBSET1024.safetensors',
 'RUN_ONCE_CLAIM.json','INITIALIZE_RESPONSE.json','ACTUAL_TOOL_CONTRACTS.json','INSPECT_REQUEST.json','INSPECT_RECEIPT.json',
 'PATCH_INTENT.json','PATCH_RECEIPT.json','PATCH_MANIFEST.raw.json','NATIVE_PARTIAL.safetensors','PATCH_COMPLETION.json',
 'DECISION.json','RESTORE_INTENT.json','RESTORE_RECEIPT.json','RESTORE_MANIFEST.raw.json','NATIVE_RESTORED.safetensors',
 'RESTORE_COMPLETION.json','MCP_TRANSCRIPT.jsonl','MCP_STDOUT.jsonl','MCP_STDERR.log','RESULT.json']
def need(v,c):
 if not v:raise ValueError(c)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,cap):
 for q in (p,*p.parents):need(not q.is_symlink(),'NO_SYMLINK')
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,'rb') as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,'BOUNDED_REGULAR')
  b=f.read(cap+1);z=os.fstat(f.fileno())
 fields=('st_dev','st_ino','st_size','st_mode','st_mtime_ns','st_ctime_ns','st_nlink')
 need(len(b)==a.st_size and all(getattr(a,k)==getattr(z,k)==getattr(p.lstat(),k) for k in fields),'STABLE_WHOLE_BYTES')
 return b
os.umask(0o077)
raw=read(ROOT/'RESULT.json',16384);need(sha(raw)==RESULT_SHA,'ORIGINAL_RESULT_IDENTITY');r=json.loads(raw)
need(r['status']=='COMPLETED_REJECTED_PARTIAL_AND_NATIVE_RESTORED' and r['native_patch_calls']==r['native_restore_calls']==1
 and r['quality_qualified'] is False and r['byte_exact_native_restore'] is True,'ORIGINAL_COMPLETION')
files={name:read(ROOT/name,16*1024*1024) for name in NAMES};need(sum(map(len,files.values()))<=24*1024*1024,'BUNDLE_BOUND')
for label,prefix in [('PATCH','native_patch_binding'),('RESTORE','native_restore_binding')]:
 binding=r[prefix];ident=binding['artifact_id'];need(ident.startswith('wa1_') and len(ident)==68 and all(c in '0123456789abcdef' for c in ident[4:]),'ARTIFACT_ID')
 for name,field in [('model.safetensors','model_sha256'),('manifest.json','manifest_sha256')]:
  body=read(STATE/ident/name,524288);need(sha(body)==binding[field],'ACTUAL_NATIVE_STORE_BYTES')
  files['native_store/'+label+'/'+name]=body
need(files['native_store/PATCH/model.safetensors']==files['NATIVE_PARTIAL.safetensors']==files['inputs/EXPECTED_SUBSET1024.safetensors'],'PATCH_COMPLETE_COPY')
need(files['native_store/RESTORE/model.safetensors']==files['NATIVE_RESTORED.safetensors']==files['inputs/BASELINE_RANK4.safetensors'],'RESTORE_COMPLETE_COPY')
need(files['native_store/PATCH/manifest.json']==files['PATCH_MANIFEST.raw.json'] and files['native_store/RESTORE/manifest.json']==files['RESTORE_MANIFEST.raw.json'],'MANIFEST_COMPLETE_COPY')
config=read(ROOT.parent/'runtime-config.json',65536);need(sha(config)=='ecdcd136b0f37e1163053b467cac1ab67b46543f438dc9c0e7bfef5ed62147ac','CONFIG_UNCHANGED')
index={'schema':'hepta-rank4-native-subset-private-evidence-index-v1','original_result_sha256':RESULT_SHA,
 'files':[{'path':n,'bytes':len(b),'sha256':sha(b)} for n,b in sorted(files.items())],
 'actual_native_store_files_read':4,'model_or_native_tool_calls':0,'scientific_calculations':0,
 'existing_files_modified':False,'configuration_modified':False}
files['EVIDENCE_INDEX.json']=(json.dumps(index,sort_keys=True,indent=2)+'\n').encode()
memory=io.BytesIO()
with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
 for name,body in sorted(files.items()):
  info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED
  z.writestr(info,body)
body=memory.getvalue();target=ROOT/'RETENTION_BUNDLE.private.zip';fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
try:
 view=memoryview(body)
 while view:
  n=os.write(fd,view);need(n>0,'COMPLETE_ZIP_WRITE');view=view[n:]
 os.fsync(fd)
finally:os.close(fd)
need(read(target,24*1024*1024)==body,'ZIP_READBACK');fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'schema':'hepta-rank4-native-evidence-retention-v1','path':str(target),'bytes':len(body),'sha256':sha(body),
 'original_files':len(index['files']),'index_sha256':sha(files['EVIDENCE_INDEX.json']),'native_store_readback':True,
 'source_and_config_modified':False,'native_tool_calls':0},sort_keys=True))
