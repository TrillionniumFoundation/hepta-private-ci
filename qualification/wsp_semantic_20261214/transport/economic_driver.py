"""Bind private output probabilities to an isolated frozen native-law replay."""
import os,sys,json,hashlib,subprocess,time,io,copy,base64,zlib
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2')
import numpy as np
SHA=lambda b:hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def pinned(p,s):
 b=Path(p).read_bytes();assert SHA(b)==s,str(p);return b

def main():
 cfg=json.load(sys.stdin);start=time.monotonic();root=Path(cfg['output']);root.mkdir(parents=True,exist_ok=False,mode=0o700)
 build=json.loads(pinned(cfg['build'],cfg['build_sha256']))
 binary=Path(cfg['binary']);pinned(binary,build['binary_sha256'])
 crate=Path(cfg['crate']);pinned(crate/'src/bin/transport-economics.rs',build['additional_source_sha256'])
 for name,sha in build['pinned_source'].items():pinned(crate/name,sha)
 result=json.loads(pinned(cfg['classification'],cfg['classification_sha256']))
 raw=pinned(cfg['private_outputs'],result['private_outputs_sha256'])
 a=np.load(io.BytesIO(raw),allow_pickle=False)
 doc=dict(schema='hepta.wsp.transport-probabilities.private.v1',result_sha256=cfg['classification_sha256'],
  private_outputs_sha256=result['private_outputs_sha256'],ix=a['ix'].astype(int).tolist(),
  models={k:a[k].astype(float).tolist()for k in sorted(a.files)if k!='ix'})
 assert len(doc['models'])==14 and len(doc['ix'])==935
 frozen=canonical(doc);probfile=root/'inputs.private.json';probfile.write_bytes(frozen)
 request=dict(packet=cfg['packet'],packet_sha256=cfg['packet_sha256'],probabilities=str(probfile),
  probabilities_sha256=SHA(frozen),result_sha256=cfg['classification_sha256'],output=str(root/'full_result.json'))
 (root/'request.private.json').write_bytes(canonical(request))
 print('FROZEN_NATIVE_REQUEST',json.dumps(dict(input_sha256=SHA(frozen),classification_sha256=cfg['classification_sha256'],
  fixed_operators=14,old31_plus_2_menu_modified=False,new_selection=False)),flush=True)
 refusals=[]
 for case in ['file_hash','row_order','negative_probability','missing_arm','result_binding']:
  bad=copy.deepcopy(doc);req=request.copy();dest=root/(case+'.result.json')
  if case=='row_order':bad['ix'][0],bad['ix'][1]=bad['ix'][1],bad['ix'][0]
  if case=='negative_probability':bad['models']['B_Laplace1_prior'][0][0]=-1.
  if case=='missing_arm':bad['models'].pop('original_transport')
  if case=='result_binding':bad['result_sha256']='0'*64
  payload=canonical(bad);path=root/(case+'.private.json');path.write_bytes(payload)
  req.update(probabilities=str(path),probabilities_sha256='0'*64 if case=='file_hash'else SHA(payload),output=str(dest))
  p=subprocess.run([str(binary)],input=json.dumps(req),text=True,capture_output=True,timeout=20)
  assert p.returncode!=0 and not dest.exists(),case
  refusals.append(dict(case=case,exit_code=p.returncode,output_absent=True,stderr=p.stderr[-600:]))
 p=subprocess.run([str(binary)],input=json.dumps(request),text=True,capture_output=True,timeout=180)
 (root/'run.log').write_text(p.stdout+p.stderr)
 if p.returncode:print('NATIVE_FAILURE',p.returncode,p.stderr[-2000:],flush=True);raise SystemExit(p.returncode)
 full=(root/'full_result.json').read_bytes();report=json.loads(full)
 assert report['complete']and len(report['results'])==32
 assert report['source_classification_result_sha256']==cfg['classification_sha256']
 assert report['probabilities_sha256']==SHA(frozen)
 assert report['private_outputs_sha256']==result['private_outputs_sha256']
 # Keep every scenario summary. Repeated non-nominal daily tables stay in the
 # complete source-host artifact and are committed by exact canonical hashes.
 public=copy.deepcopy(report)
 for arm in public['results']:
  for phase,summary in arm['evaluations'].items():
   for scenario in summary['scenarios']:
    daily=scenario.pop('daily');scenario['daily_sha256']=SHA(canonical(daily));scenario['daily_rows']=len(daily)
    if scenario['lag_ms']==250 and scenario['fee']==.1:scenario['daily']=daily
 public.update(schema='hepta.wsp.transport-native-replay.public.v1',full_result_sha256=SHA(full),
  full_result_bytes=len(full),five_refusals=refusals,build_binary_sha256=build['binary_sha256'],
  driver_seconds=time.monotonic()-start,source_files_unchanged=True,
  projection_rule='Every stress summary retained; daily tables retained for fixed250ms/.1bp scenario, others exact hash on source host.')
 assert all(SHA((crate/name).read_bytes())==sha for name,sha in build['pinned_source'].items())
 assert SHA(probfile.read_bytes())==SHA(frozen)
 for name in result['adapter_sha256']:pinned(cfg['adapters'][name],result['adapter_sha256'][name])
 published=(json.dumps(public,indent=2,allow_nan=False)+'\n').encode();(root/'public_result.json').write_bytes(published)
 print('RESULT',SHA(published),base64.b64encode(zlib.compress(published,9)).decode(),flush=True)

if __name__=='__main__':main()
