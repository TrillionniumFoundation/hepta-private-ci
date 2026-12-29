"""Read-only independent verification of the original failed V2 archive."""
from pathlib import Path
import hashlib
import json
import os
import resource
import stat
import time
import zipfile

ROOT=Path('/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v2')
OUT=ROOT/'first_numeric_dispatch_v2'
ARCHIVE=OUT/'COMPLETE_DISPATCH_EVIDENCE.zip'
EXPECTED={'bytes':29041236,'sha256':'6aec07b2c7d3c6aec95d02c7c38410c7acf21413fd90d24d3475cbd0184bcb44'}
WORKER='runs/475c6e52baa296499514cd4c7d8971faab8994039577dc1f5eb61f33dbc9d3c2'

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def main():
 resource.setrlimit(resource.RLIMIT_CPU,(40,45))
 resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 started=time.monotonic();before=ARCHIVE.stat()
 if ARCHIVE.is_symlink() or not stat.S_ISREG(before.st_mode) or before.st_size!=EXPECTED['bytes']:
  raise ValueError('Fixed regular archive')
 digest=hashlib.sha256()
 with ARCHIVE.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):digest.update(b)
 if digest.hexdigest()!=EXPECTED['sha256']:raise ValueError('Whole original archive hash')
 raw_manifest=(OUT/'FILE_MANIFEST.json').read_bytes()
 if pin(raw_manifest)!={'bytes':25027,'sha256':'fac4a40b8bdb7e1bfa50ac9227ac18141235433973da9152fc06123000d17e59'}:
  raise ValueError('Original inventory hash')
 manifest=json.loads(raw_manifest)
 if manifest['inventory_errors']:raise ValueError('Original archive inventory errors')
 expected=dict(manifest['files']);expected['FILE_MANIFEST.json']=pin(raw_manifest)
 rows=[]
 with zipfile.ZipFile(ARCHIVE) as z:
  if len(z.namelist())!=len(set(z.namelist())) or set(z.namelist())!=set(expected) or len(expected)!=141:
   raise ValueError('Exact141-member archive')
  for name,ref in expected.items():
   if ref['bytes']>64<<20:raise ValueError('Member read bound')
   h=hashlib.sha256();n=0
   with z.open(name) as f:
    for b in iter(lambda:f.read(1<<20),b''):n+=len(b);h.update(b)
   if {'bytes':n,'sha256':h.hexdigest()}!=ref:raise ValueError('Member SHA/CRC/EOF '+name)
   rows.append({'name':name,**ref})
  process=json.loads(z.read(WORKER+'/science/PROCESS.json'))
  result=json.loads(z.read(WORKER+'/science/RESULT.json'))
  parent=json.loads(z.read(WORKER+'/science/RUNTIME_PARENT.original.json'))
  environment=json.loads(z.read(WORKER+'/science/ENVIRONMENT_BEFORE.json'))
  close=json.loads(z.read(WORKER+'/science/records/GROUP_CLOSE.json'))
  receipt=json.loads(z.read('dispatch/RUNTIME_RECEIPT_FIELDS.json'))
  if (process['body_returned'] is not False or process['cpu_children_seconds']!=0
      or result['passed'] is not False or result['body'] is not None
      or len(result['errors'])!=1 or result['errors'][0]['message']!='Operation not declared in this pure research profile'
      or parent['job_id']!=environment['runtime_job_id'] or parent['job_id']!='1a2b60c35d3-d253-3a66f'
      or receipt['status']!='Failed' or receipt['generation']!=2 or receipt['retryable'] is not False):
   raise ValueError('Original failed operation and corrected normal provenance')
 after=ARCHIVE.stat()
 if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
  raise ValueError('Archive changed during full read')
 report={'schema':'ndu.root-runtime-V2-failed-archive-readback.v1','passed':True,'original_status':'FAILED',
  'archive':EXPECTED,'members':rows,'all_member_SHA_CRC_EOF':True,
  'original_normal_job_id':parent['job_id'],'audit_normal_job_id':os.environ['HEPTA_RUNTIME_JOB_ID'],
  'corrected_normal_identity_observed':True,'body_returned':False,'new_native_child_cpu_seconds':0,
  'failure_stage':'worker_owner factory -> input weights hook not registered',
  'runtime_receipt':receipt,'preserved_group_close':close,'new_model_native_codec_target_calls':0,
  'wall_seconds':time.monotonic()-started}
 raw=(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n').encode()
 path=ROOT/'ROOT_FAILED_V2_ARCHIVE_READBACK.json'
 with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise ValueError('Complete report readback')
 print(json.dumps({'passed':True,'report':pin(raw),'members':len(rows),'audit_normal_job_id':report['audit_normal_job_id'],
  'new_scientific_calls':0,'original_status':'FAILED'},sort_keys=True),flush=True)
if __name__=='__main__':main()
