"""Create-only operator preparation; scientific TargetGate is a separate phase."""
from pathlib import Path
import base64
import hashlib
import json
import os
import stat

BASE=Path('/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v2/input')
PACKET_BYTES=215636
PACKET_SHA='8c62e690e43e3baa480c1e15b1f5f9c6c971e2a75926016d90050f067d3b677b'
ALLOWED={f'target_rows/{i:02d}/private/targets/{m}.raw' for i in range(2) for m in range(4)} | {
 'target_rows/00/private/TARGET_RETURN.original.json','target_rows/01/private/TARGET_RETURN.json'}
def digest(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def put(path,raw):
 if path.exists() or path.is_symlink():
  if path.is_symlink() or not stat.S_ISREG(path.lstat().st_mode) or path.read_bytes()!=raw:
   raise ValueError('Existing original differs: '+str(path))
  return 'existing_identical'
 with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise ValueError('Full target readback differs: '+str(path))
 return 'created'
def main():
 receipt={'schema':'ndu.target-input.operator-preparation-receipt.v1','packet_sha256':PACKET_SHA,
  'upstream_operator_source_descriptor_reads':2,'upstream_operator_source_payload_reads':8,
  'local_operator_file_validation_reads':0,'scientific_target_gate_reads':0,
  'model_calls':0,'encoder_calls':0,'files':[],'complete':False}
 try:
  raw=(BASE/'TARGET_INPUT_PACKET.json').read_bytes()
  if len(raw)!=PACKET_BYTES or digest(raw)!=PACKET_SHA:raise ValueError('Fixed target packet identity')
  p=json.loads(raw)
  if set(p['files'])!=ALLOWED or p['scientific_target_gate_reads']!=0:raise ValueError('Exact target-only inventory')
  decoded={}
  for name,ref in sorted(p['files'].items()):
   b=base64.b64decode(ref['base64'],validate=True)
   if len(b)!=ref['bytes'] or digest(b)!=ref['sha256']:raise ValueError('Target original identity '+name)
   decoded[name]=b
  if sum(map(len,decoded.values()))!=158616:raise ValueError('Original target aggregate bytes')
  for name,b in sorted(decoded.items()):
   path=BASE/name;path.parent.mkdir(parents=True,exist_ok=True)
   if any(x.is_symlink() for x in (path.parent,*path.parent.parents)):
    raise ValueError('Target directory is a symlink')
   result=put(path,b);receipt['local_operator_file_validation_reads']+=1
   receipt['files'].append({'path':name,'bytes':len(b),'sha256':digest(b),'outcome':result,'full_readback_equal':True})
  receipt['normal_job_id']=os.environ.get('HEPTA_RUNTIME_JOB_ID')
  if not receipt['normal_job_id']:raise ValueError('Actual normal parent identity')
  receipt['complete']=True;receipt['original_bytes']=158616
  put(BASE/'TARGET_INPUT_INSTALL_RECEIPT.json',canonical(receipt))
  print(json.dumps(receipt,sort_keys=True),flush=True)
 except BaseException as e:
  receipt['failure']={'type':type(e).__name__,'message':str(e)}
  if not (BASE/'TARGET_INPUT_INSTALL_FAILURE.json').exists():put(BASE/'TARGET_INPUT_INSTALL_FAILURE.json',canonical(receipt))
  print(json.dumps(receipt,sort_keys=True),flush=True);raise
if __name__=='__main__':main()
