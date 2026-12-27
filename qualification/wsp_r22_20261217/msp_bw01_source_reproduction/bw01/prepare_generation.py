"""Prepare source-only worker requests. Does not deserialize data or run models."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
UP = ROOT.parent / 'upstream'
REMOTE = '/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/generation'
PYTHON = '/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python'
SOURCES = [
 ('model.py','tasks/track_b/wave0/msp_b1_tensor_model.py','f24b7f48acde36b24d832a29f009cf6955bee34b'),
 ('adapter.py','tasks/track_b/adapters/B-W01_adapter.py','5bd1b9805d8edbd0745c57e9616d9953760eb475'),
 ('apply_patch.py','baselines/fwsp/bound/B-W01/apply_patch.py','376848aa5a8bffdbffc8d348dd1e0ce1973ac834'),
 ('nullspace_solver.py','msp_bench/check/nullspace_solver.py','afb5806f8eb1c6d2cde2a1de1b604b64f65ebf2a'),
 ('solver_writes.py','msp_bench/check/solver_writes.py','d4024611f526b9906b1272b5955317386a478fbf'),
 ('lora_core.py','baselines/lora/track_b/training/core.py','6a6c4bac767404f9b14580edfdc6bf485495e667'),
 ('audit_zero_grad.py','msp_bench/check/audit_zero_grad.py','a86a4b97a15a844d6163dee2f5993c2c1944de78'),
 ('phase_a_state_audit.py','msp_bench/check/phase_a_state_audit.py','fef4a3ea99f295edc78c2ef5f2c35639e5251416'),
 ('phase_a_scoring.py','msp_bench/scoring/phase_a_scoring.py','25607b9444bbaaa329c5e55e9fb0c4c89be0aa8b'),
 ('legacy_cold.py','tasks/track_b/builders/legacy_cold.py','9314ef5674e9ad673465b0adf1ad4aed945cb3ac'),
 ('msp_b1_source.py','tasks/track_b/wave0/msp_b1_source.py','4a21c385b86f064503969641d4767f3222a4ac31'),
]

def sha(b): return hashlib.sha256(b).hexdigest()
def encode(x): return (json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def new(path,b):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as f:f.write(b)

folder=ROOT/'generation';folder.mkdir()
files={};provenance=[]
for name,path,blob in SOURCES:
 b=(UP/path).read_bytes()
 if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=blob:raise RuntimeError('Git source differs '+path)
 ast.parse(b,filename=path)
 files['vendor/'+name]=b
 provenance.append({'path':'vendor/'+name,'upstream_path':path,'git_blob_sha1':blob,'source_commit':'9ed2aebf8a03c66efb418c1c19b5c4c096947ce6','unmodified':True})
for name,path,blob in [
 ('registry.json',Path('/workspace/scratch/ef7f2d66edc9/wsp-r22-msp/upstream/tasks/track_b/specs/registry.json'),'0bde52012bfdafc332b58008188edd9ae17f9fbb'),
 ('LICENSE',Path('/workspace/scratch/ef7f2d66edc9/wsp-r22-msp/vendor/LICENSE'),'cc6cf86501630db13fa01cad9a2b97925471c81c')]:
 b=path.read_bytes()
 if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=blob:raise RuntimeError('Git source differs '+name)
 files['vendor/'+name]=b
 provenance.append({'path':'vendor/'+name,'git_blob_sha1':blob,'source_commit':'9ed2aebf8a03c66efb418c1c19b5c4c096947ce6','unmodified':True})
tree=ast.parse(files['vendor/msp_b1_source.py'])
control=next(ast.literal_eval(node.value) for node in tree.body if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='CONTROL' for t in node.targets))
for name,key in [('original_control.py','original'),('identity_control.py','architecture_only')]:
 b=control[key].encode();ast.parse(b)
 files['vendor/'+name]=b
 provenance.append({'path':'vendor/'+name,'derivation':'Exact string literal CONTROL['+repr(key)+'] from unmodified msp_b1_source.py; no source execution','origin_git_blob_sha1':'4a21c385b86f064503969641d4767f3222a4ac31','literal_unmodified':True})
for name in ['EXPERIMENT_PROTOCOL.json','run_generation.py']:
 b=(ROOT/name).read_bytes()
 if name.endswith('.py'):ast.parse(b)
 files[name]=b
files['PROVENANCE.json']=encode(provenance)
lock={'schema':'msp-bw01-source-lock-v1','status_at_freeze':'PREPARED_BEFORE_GENERATION_AND_EVALUATION','dataset_revision':'469f8c659c5e67ebb6b9e70118fbad80e5a056ea','source_commit':'9ed2aebf8a03c66efb418c1c19b5c4c096947ce6','files':{n:{'bytes':len(b),'sha256':sha(b)} for n,b in files.items()}}
files['SOURCE_LOCK.json']=encode(lock)
for name,b in files.items():new(folder/name,b)
payload=encode({'files':{n:b.decode() for n,b in files.items()}})
new(ROOT/'generation_payload.json',payload)
bootstrap='''from pathlib import Path
import hashlib,json,os,sys
ROOT=Path(__ROOT__)
body=sys.stdin.buffer.read()
if hashlib.sha256(body).hexdigest()!=__PAYLOAD__:raise RuntimeError('payload identity')
files=json.loads(body)['files']
lock_bytes=files['SOURCE_LOCK.json'].encode()
if hashlib.sha256(lock_bytes).hexdigest()!=__LOCK__:raise RuntimeError('lock identity')
lock=json.loads(lock_bytes)
if set(files)!=set(lock['files'])|{'SOURCE_LOCK.json'}:raise RuntimeError('file set')
for name,meta in lock['files'].items():
 p=Path(name);b=files[name].encode()
 if p.is_absolute() or '..' in p.parts or len(b)!=meta['bytes'] or hashlib.sha256(b).hexdigest()!=meta['sha256']:raise RuntimeError('payload file '+name)
ROOT.mkdir(mode=0o700)
(ROOT/'vendor').mkdir(mode=0o700)
for name,value in files.items():
 with (ROOT/name).open('xb') as f:f.write(value.encode());f.flush();os.fsync(f.fileno())
 (ROOT/name).chmod(0o444)
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'status':'SOURCE_PREPARED_NO_MODEL_EXECUTION','root':str(ROOT),'files':len(files),'lock_sha256':hashlib.sha256(lock_bytes).hexdigest(),'payload_sha256':hashlib.sha256(body).hexdigest()},sort_keys=True),flush=True)
'''.replace('__ROOT__',repr(REMOTE)).replace('__PAYLOAD__',repr(sha(payload))).replace('__LOCK__',repr(sha(files['SOURCE_LOCK.json'])))
ast.parse(bootstrap)
prep={'host':'pocket4','executable':PYTHON,'args':['-I','-B','-c',bootstrap],'stdin':payload.decode(),'cwd':'/home/alex/work','idempotency_key':'wsp-r22-msp-bw01-source-prepare-ef7f2d66edc9-v1','memory_max_bytes':536870912,'cpu_quota_percent':50,'nice':19,'timeout_seconds':60}
new(ROOT/'prepare_source_request.json',encode(prep));new(ROOT/'prepare_source_bootstrap.py',bootstrap.encode())
execute='''from pathlib import Path
import hashlib,sys
root=Path(__ROOT__)
source=(root/'run_generation.py').read_bytes()
if hashlib.sha256(source).hexdigest()!=__SOURCE__:raise RuntimeError('generation source identity')
if hashlib.sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest()!=__LOCK__:raise RuntimeError('source lock identity')
sys.argv=[str(root/'run_generation.py'),__LOCK__]
exec(compile(source,str(root/'run_generation.py'),'exec'),{'__name__':'__main__','__file__':str(root/'run_generation.py')})
'''.replace('__ROOT__',repr(REMOTE)).replace('__SOURCE__',repr(sha(files['run_generation.py']))).replace('__LOCK__',repr(sha(files['SOURCE_LOCK.json'])))
ast.parse(execute)
request={'host':'pocket4','executable':PYTHON,'args':['-I','-B','-c',execute],'cwd':REMOTE,'idempotency_key':'wsp-r22-msp-bw01-generate-ef7f2d66edc9-v1','env':{'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','CUDA_VISIBLE_DEVICES':'','HIP_VISIBLE_DEVICES':'','ROCR_VISIBLE_DEVICES':''},'memory_max_bytes':2147483648,'cpu_quota_percent':50,'nice':19,'timeout_seconds':180}
new(ROOT/'generation_request.json',encode(request));new(ROOT/'generation_bootstrap.py',execute.encode())
manifest={'schema':'msp-bw01-generation-request-manifest-v1','status_at_freeze':'PREPARED_NOT_SUBMITTED','source_lock_sha256':sha(files['SOURCE_LOCK.json']),'protocol_sha256':sha(files['EXPERIMENT_PROTOCOL.json']),'runner_sha256':sha(files['run_generation.py']),'source_preparation_request_sha256':sha(encode(prep)),'generation_request_sha256':sha(encode(request)),'payload_sha256':sha(payload),'payload_bytes':len(payload),'model_generation_key':request['idempotency_key'],'files':len(files),'main_arms':4,'serialization_diagnostics':2,'training_steps':1000,'all_candidates_retained':True}
new(ROOT/'GENERATION_MANIFEST.json',encode(manifest))
print(json.dumps(manifest,indent=2,sort_keys=True))
