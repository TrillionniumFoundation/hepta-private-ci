"""Freeze first-case diagnostic without importing NumPy or executing heads."""
from pathlib import Path
import ast,datetime,hashlib,json,os,zipfile
ROOT=Path(__file__).resolve().parent
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(name,b):
 with (ROOT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 assert str(ROOT)=='/tmp/wsp0b80-ownc-head196-producer-diagnostic-v1'
 assert not (ROOT/'actual').exists() and not (ROOT/'PROTOCOL.json').exists()
 mraw=(ROOT/'INPUT_MANIFEST.json').read_bytes()
 assert pin(mraw)==dict(bytes=4641,sha256='1116d1681dc43a283eee24af6c503f3a81bccfaa72f1d3def09d216e706ea0af')
 m=json.loads(mraw);files={}
 for name,ident in m['inputs'].items():
  raw=(ROOT/name).read_bytes();assert pin(raw)==ident;files[name]=ident
 names=('prepare.py','diagnose.py','freeze.py','DIAGNOSTIC_PROTOCOL.zh.md','PRODUCER_PROVENANCE.zh.md','INPUT_MANIFEST.json','PREPARATION_RECEIPT.json')
 for name in names:files[name]=pin((ROOT/name).read_bytes())
 asts={}
 for name in files:
  if name.endswith('.py'):
   tree=ast.parse((ROOT/name).read_bytes(),filename=name);compile(tree,name,'exec');asts[name]=hashlib.sha256(ast.dump(tree).encode()).hexdigest()
 p=dict(schema='hepta.firstcase-two-producer-diagnostic.protocol.v1',event_root=str(ROOT),files=files,source_AST_sha256=asts,
  root_review_required=True,diagnostic_only=True,case=m['case'],implementations=['original_matmult','v1_checked_sum'],
  inputs='identical cached X85 per row; source public reconstruction only a separate comparison',
  original_AST='original out assignment retains two MatMult nodes; captures return original operands/results',
  checked_AST='same assignment transformed by original checked_replay.MM; two checked_mm calls',
  compare='little-endian F64 words; no numeric tolerance replacing identity',
  stages=['w1_dot','preactivation','hidden','w2_dot','out4','out8'],
  counts=dict(rows_each=368,head_reconstructions=736,public_feature_rows=368,original_BLAS_dots=736,
   checked_explicit_dots=736,checked_BLAS_audits=736,Actor=0,teacher=0,Gram=0,fit=0,DP=0,new_worlds=0),
  numeric_profile=m['inputs']['inputs/ORIGINAL_NUMERIC_PROFILE.json'],
  original_unrecorded_full_dispatch_FPE_contract='unknown; no claim of global kernel equivalence',
  resources=dict(CPU_seconds=30,wall_seconds=60,H_timeout_seconds=90,memory_bytes=536870912,output_bytes=16777216,nice=15,CPU_cores=1),
  stopped_v1=dict(protocol_sha256='17dea2a6e37279effef4ca690f742abf4970017b7966bb3711d1f96f715f5dad',
   fit_result_sha256='70dbe80b8e1de11d1413cdbb1480cdf36f5a5f9a358aab02d9fc4015df720761',unchanged=True),
  no_automatic_retry=True,no_backend_selection=True,no_parameter_adoption=True,production_NDU_qualified=False)
 pp=save('PROTOCOL.json',jb(p))
 env={k:'1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')}
 env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='',ROCR_VISIBLE_DEVICES='')
 request=dict(host='rog',executable='/usr/bin/python3',args=['-B',str(ROOT/'diagnose.py'),str(ROOT),pp['sha256']],cwd=str(ROOT),
  idempotency_key='wsp0b80-head196-two-producer-first368-v1-reviewed-once',nice=15,cpu_quota_percent=100,memory_max_bytes=536870912,timeout_seconds=90,env=env)
 lp=save('PREPARED_LAUNCH.json',jb(request))
 save('FREEZE_RECEIPT.json',jb(dict(protocol=pp,launch=lp,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
  files=len(files),NumPy_imports=0,hidden=0,Actor=0,teacher=0,fit=0,DP=0)))
 members=sorted(set(files)|{'PROTOCOL.json','PREPARED_LAUNCH.json','FREEZE_RECEIPT.json'})
 save('REVIEW_MANIFEST.json',jb(dict(files={n:pin((ROOT/n).read_bytes()) for n in members},numerical_execution=False)))
 members.append('REVIEW_MANIFEST.json');name='Hepta_First368_Producer_Diagnostic_Preexecution_20261221_0b80.private.zip'
 with zipfile.ZipFile(ROOT/name,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n in sorted(members):
   info=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16;z.writestr(info,(ROOT/n).read_bytes())
 record=dict(filename=name,**pin((ROOT/name).read_bytes()),members=len(members),protocol=pp,numerical_execution=False)
 save('REVIEW_ARCHIVE_RECEIPT.json',jb(record));print(json.dumps(record),flush=True)
if __name__=='__main__':main()
