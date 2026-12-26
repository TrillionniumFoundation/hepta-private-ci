"""Bind a successful A result to one fixed original-profile B source stage."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

HERE=Path(__file__).resolve().parent
DEST=HERE/'producer_frozen_v1'
DEST.mkdir(mode=0o700)
STAGED=DEST/'staged';STAGED.mkdir(mode=0o700)
REMOTE='/home/qian-qi/.local/share/hepta-research/wsp601614-b49-exact-ray-producer-v94-v1'
OLD='/home/qian-qi/wsp0b80-b49-shared-head-feasibility-v1'


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def wire(d):return (json.dumps(d,sort_keys=True,indent=2)+'\n').encode()
def store(name,raw):
 p=STAGED/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(raw)
 return pin(raw)


archive=HERE/'recovered_archive/Hepta_B49_Shared_Head_Realization_Attempt_20261222_0b80.private.zip'
assert pin(archive.read_bytes())=={'bytes':2304519,'sha256':'75766784f77978dbc604bb7697548d8aba79bfec43156ff572a570f3785507b0'}
inputs,sources={},{}
with zipfile.ZipFile(archive) as z:
 for name,member,remote in [
  ('hidden','real_once/prepare/SUPPORTED_H48.f64le','real_once/prepare/SUPPORTED_H48.f64le'),
  ('scores','real_once/prepare/SUPPORTED_PARENT_Q6.f64le','real_once/prepare/SUPPORTED_PARENT_Q6.f64le'),
  ('axis','real_once/prepare/SUPPORT_AXIS.private.json','real_once/prepare/SUPPORT_AXIS.private.json'),
  ('parent','real_once/prepare/PARENT_BODY196.f64le','real_once/prepare/PARENT_BODY196.f64le'),
  ('profile','metadata/ORIGINAL_NUMERIC_PROFILE.json','metadata/ORIGINAL_NUMERIC_PROFILE.json'),
  ('producer_source','joint_deploy.original.py','joint_deploy.original.py')]:
  raw=z.read('remote_event/'+member);inputs[name]={'path':OLD+'/'+remote,**pin(raw)}
 for name in ('cached_program.py','numeric_profile.py','export_inputs.py'):
  raw=z.read('remote_event/'+name);ast.parse(raw);sources[name]=store(name,raw)
 original_result=json.loads(z.read('remote_event/real_once/RESULT.json'))
for name,local in [('candidate','actual_ray_v1/CANDIDATE_BODY196.f64le'),
                   ('A_RESULT.json','actual_ray_v1/RESULT.json'),('A_ACCEPTANCE.json','ACTUAL_ACCEPTANCE.json')]:
 raw=(HERE/local).read_bytes();info=store('inputs/'+name,raw);inputs[name]={'path':REMOTE+'/inputs/'+name,**info}
assert inputs['candidate']['sha256']=='f00327feb67700f1e622edec8669a3c83f2e61447f80358788212c07e89b67bd'
assert inputs['A_RESULT.json']['sha256']=='43561b51ce97a8a8fbbd0ab04ca0771b3efbdc8fc33984a2cea0894f05458915'
name='validate_original_producer_once_v1.py';raw=(HERE/name).read_bytes();ast.parse(raw);sources[name]=store(name,raw)
protocol={'schema':'root-b49-exact-ray-producer-frozen-v1','remote_root':REMOTE,'inputs':inputs,'sources':sources,
          'producer_identities':original_result['phases']['actual']['producer'],
          'thread_variables':['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'],
          'A_result_sha256':inputs['A_RESULT.json']['sha256'],'parent_calls':1236,'candidate_calls':1236,
          'CPU_soft_hard':[15,16],'AS_bytes':768*1024**2,'wall_alarm_seconds':30,'external_timeout_seconds':35,
          'single_CPU':True,'nice':15,'input_byte_budget':4*1024**2,'output_file_cap':4*1024**2,'output_total_cap':8*1024**2,
          'runtime_hash_cap_separate':256*1024**2,'runtime_import_IO_not_in_hash_counter':True,
          'must_have_actual_exit_zero_final_stdout_and_matching_RESULT':True,
          'no_encoder_or_new_world_or_PMF_or_gradient_or_production_writes':True,
          'resource_choice':'Original ROG NumPy/BLAS binary profile is required for stored Q6 exact reproduction; current Colab gates failed before science. Other GPU replication uses normal Colab.'}
protocol_ref=store('PRODUCER_PROTOCOL.json',wire(protocol))
index={p.relative_to(STAGED).as_posix():pin(p.read_bytes()) for p in STAGED.rglob('*') if p.is_file()}
store('STAGE_INDEX.json',wire({'files':index}))
stream=io.BytesIO()
with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in sorted(STAGED.rglob('*')):
  if p.is_file():
   info=zipfile.ZipInfo(p.relative_to(STAGED).as_posix());info.external_attr=0o100600<<16;info.compress_type=zipfile.ZIP_DEFLATED
   z.writestr(info,p.read_bytes())
bundle=stream.getvalue()
(DEST/'SOURCE_BUNDLE.private.zip').write_bytes(bundle)
protected=[x for x in inputs.values() if x['path'].startswith(OLD+'/')]
stage_template='''import base64,hashlib,io,json,os,stat,zipfile
from pathlib import Path
ROOT=__ROOT__
B64=__B64__
SHA=__SHA__
PROTECTED=__PROTECTED__
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def checked(r):
 p=Path(r['path']);s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==r['bytes']
 with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:b=f.read(r['bytes']+1);e=os.fstat(f.fileno())
 assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(e.st_dev,e.st_ino,e.st_size,e.st_mtime_ns,e.st_ctime_ns)
 assert pin(b)=={k:r[k] for k in ('bytes','sha256')}
for r in PROTECTED:checked(r)
raw=base64.b64decode(B64,validate=True);assert len(raw)<131072 and hashlib.sha256(raw).hexdigest()==SHA
p=Path(ROOT);assert not p.exists();p.mkdir(mode=0o700)
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 names=z.namelist();assert len(names)==9 and len(set(names))==9
 data={n:z.read(n) for n in names};idx=json.loads(data['STAGE_INDEX.json'])['files'];assert set(idx)==set(data)-{'STAGE_INDEX.json'}
 for n,b in data.items():
  q=Path(n);assert not q.is_absolute() and '..' not in q.parts
  if n!='STAGE_INDEX.json':assert pin(b)==idx[n]
  target=p/q;target.parent.mkdir(parents=True,exist_ok=True)
  with target.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 for n,b in data.items():assert (p/n).read_bytes()==b
for r in PROTECTED:checked(r)
print(json.dumps({'completed':True,'source_only':True,'root':ROOT,'bundle':pin(raw),'readback':{n:pin(b) for n,b in data.items()},'protected_inputs_unchanged':True,'model_calls':0},sort_keys=True),flush=True)
'''
stage=stage_template.replace('__ROOT__',repr(REMOTE)).replace('__B64__',repr(base64.b64encode(bundle).decode())).replace('__SHA__',repr(pin(bundle)['sha256'])).replace('__PROTECTED__',repr(protected)).encode()
ast.parse(stage);(DEST/'source_stage.private.py').write_bytes(stage)
stage_request={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B','-'],'stdin':stage.decode(),
               'cwd':'/home/qian-qi','cpu_quota_percent':100,'memory_max_bytes':256*1024**2,'nice':15,
               'timeout_seconds':30,'idempotency_key':'wsp601614-b49-exact-ray-v94-v1-source-stage'}
execute={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B',REMOTE+'/'+name,protocol_ref['sha256']],
         'cwd':REMOTE,'cpu_quota_percent':100,'memory_max_bytes':768*1024**2,'nice':15,'timeout_seconds':35,
         'idempotency_key':'wsp601614-b49-exact-ray-v94-v1-original-producer-once'}
for n,d in [('SOURCE_STAGE_REQUEST.private.json',stage_request),('EXECUTE_REQUEST.json',execute)]:
 (DEST/n).write_bytes(wire(d))
ready={'schema':'root-b49-exact-ray-producer-ready-v1','source_only':True,'source_bundle':pin(bundle),'protocol':protocol_ref,
       'files':[{'path':str(p),'relative_path':p.relative_to(DEST).as_posix(),**pin(p.read_bytes())} for p in sorted(DEST.rglob('*')) if p.is_file()],
       'stage_members':9,'model_calls':0,'main_source':sources[name],'actual_A_candidate':inputs['candidate'],
       'same_original_profile_required':True,'single_B_execution':True,'count_parent_plus_candidate':2472}
(DEST/'READY.json').write_bytes(wire(ready));print(json.dumps({'ready':pin((DEST/'READY.json').read_bytes()),'source_bundle':pin(bundle),'protocol':protocol_ref,'files':len(ready['files'])}))
