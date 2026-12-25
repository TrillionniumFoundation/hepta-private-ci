"""Archive existing files only; no scientific imports, forwards or value calculations."""
from pathlib import Path
import hashlib,json,os,resource,signal,time,zipfile
resource.setrlimit(resource.RLIMIT_CPU,(10,10));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304));signal.alarm(30)
start=time.monotonic();cpu=time.process_time()
ROOT=Path('/tmp/wsp601614-closed16-hcapture-merge-20261218-v1')
DELIVERY=Path('/tmp/wsp601614-closed16-capture-delivery-20261218-v1')
OUT=Path('/tmp/wsp601614-closed16-capture-archive-20261218-v1');OUT.mkdir(mode=0o700,exist_ok=False)
def sha(b):return hashlib.sha256(b).hexdigest()
contents={};records=[]
def add(name,path,pin=None):
 assert name not in contents and path.is_file() and not path.is_symlink()
 a=path.stat();b=path.read_bytes();c=path.stat()
 assert (a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(c.st_ino,c.st_size,c.st_mtime_ns,c.st_ctime_ns)
 assert len(b)<=2097152
 if pin:assert len(b)==pin['bytes'] and sha(b)==pin['sha256']
 contents[name]=b;records.append({'path':name,'bytes':len(b),'sha256':sha(b),'original_path':str(path)})
 return b
manifest_raw=add('output/OUTPUT_MANIFEST.json',ROOT/'output/OUTPUT_MANIFEST.json',{'bytes':2057,'sha256':'a23d75e6514d79c3ef64f933e742e1305e1e02f950adbacd449e95d7ff4d33e2'})
op=json.loads(manifest_raw)['files'];assert len(op)==len({x['path'] for x in op})==16
for p in op:
 rel=Path(p['path']);assert not rel.is_absolute() and '..' not in rel.parts
 add('output/'+p['path'],ROOT/'output'/p['path'],p)
sp=json.loads(add('source_payload/SOURCE_BUNDLE_MANIFEST.json',ROOT/'source_payload/SOURCE_BUNDLE_MANIFEST.json'))['files']
assert len(sp)==len({x['path'] for x in sp})==24
for p in sp:
 rel=Path(p['path']);assert not rel.is_absolute() and '..' not in rel.parts
 add('source_payload/'+p['path'],ROOT/'source_payload'/p['path'],p)
assert sha(contents['source_payload/PROTOCOL_FROZEN.json'])=='813be7607419b27353545f71c8224ef4f93107cd7033f96dff51cd017aae88fa'
add('EXECUTION_RECEIPT.json',ROOT/'EXECUTION_RECEIPT.json',{'bytes':2465,'sha256':'089d9cc20d8c5fb29577c370cfb5deb67f620e435c1dc6ef883b6e778a3a9b65'})
add('LAUNCH_CLAIM.json',ROOT/'LAUNCH_CLAIM.json')
for name in ['ROOT_EXECUTION_REVIEW.json','WSP_STATIC_REVIEW.json','DELIVERY_RECEIPT.json']:
 add('delivery/'+name,DELIVERY/name)
assert json.loads(contents['EXECUTION_RECEIPT.json'])['exit_code']==0
assert sha(contents['output/RESULT.json'])=='93eed023d65bf9284f0d6c6f55bf3160b0bcf4e25fd0fe833c179c29fdcca86a'
assert len(contents)==47 and sum(map(len,contents.values()))<4194304
manifest={'schema':'hepta.closed16-complete-original-evidence.v1','files':records,'all16_output_pins_verified':True,
 'all24_source_content_pins_verified':True,'previous_old_inputs_referenced_not_regenerated':True,
 'new_Actor_or_solver_or_DP_in_archive':0}
contents['ALL_EVIDENCE_MANIFEST.json']=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
archive=OUT/'Hepta_Complete_CK16_HCapture_Merge2288_Original_Complete_Evidence_20261218.private.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for name,b in contents.items():z.writestr(name,b)
with zipfile.ZipFile(archive) as z:
 assert len(z.namelist())==48
 for p in records:
  b=z.read(p['path']);assert len(b)==p['bytes'] and sha(b)==p['sha256']
receipt={'path':str(archive),'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes()),
 'content_pins_verified':len(records),'original_capture_Actor_completed_before_this_archive':16,
 'new_Actor':0,'new_solver':0,'new_DP':0,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start}
with (OUT/'ARCHIVE_RECEIPT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(receipt,sort_keys=True),flush=True)
