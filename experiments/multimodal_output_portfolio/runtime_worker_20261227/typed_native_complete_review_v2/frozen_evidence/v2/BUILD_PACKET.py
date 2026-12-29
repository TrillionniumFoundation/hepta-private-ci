from pathlib import Path
import json,hashlib,ast,difflib
R=Path('/workspace/scratch/29c21622cfa1');root=R/'repo_audit_runtime_v3_typed_v2';src=root/'source';old=R/'root_runtime_numeric_actual_v3';worker=R/'runtime_hia_numeric_dispatch_profile_v3/worker_v6'
def bjson(v):return (json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def create(p,data):
 if p.exists():
  if p.read_bytes()!=data:raise ValueError('Refuse differing prior publication: '+str(p))
 else:p.write_bytes(data)
inputs={}
for n in ('NORMAL_REQUEST.json','NORMAL_START.tool.json','NORMAL_STATUS.tool.json','NORMAL_LOGS.tool.json','READONLY_V2_REQUEST.tool.json','READONLY_V2_START.tool.json','READONLY_V2_STATUS.tool.json','READONLY_V2_LOGS.tool.json'):
 raw=(old/n).read_bytes();create(root/'inputs'/n,raw);inputs['inputs/'+n]=pin(raw)
for n,p in [('DISPATCH_RESULT.json',old/'originals/dispatch/DISPATCH_RESULT.json'),('ROOT_SUCCESS_V3_ARCHIVE_AND_ARRAY_READBACK.json',old/'independent_archive_array_review/ROOT_SUCCESS_V3_ARCHIVE_AND_ARRAY_READBACK.json')]:
 raw=p.read_bytes();create(root/'inputs'/n,raw);inputs['inputs/'+n]=pin(raw)
for n,oldname in [('PRIOR_STATUS.tool.json','OPERATOR_STATUS.tool.json'),('PRIOR_LOGS.tool.json','OPERATOR_LOGS.tool.json'),('PRIOR_START.tool.json','OPERATOR_START.tool.json'),('PRIOR_FAILURE.original.json','FAILURE.original.json')]:
 raw=(R/'repo_audit_runtime_v3_typed_v1'/oldname).read_bytes();create(root/'inputs'/n,raw);inputs['inputs/'+n]=pin(raw)
plan={'schema':'ndu.runtime-v3.typed-native-readonly-plan.v2','original_normal_job':'1a2b626d667-d253-3ac35','inherited_archive_audit_normal_job':'1a2b6314636-d253-3ae8e','actual_expected':{'calls':610,'request_captures':290,'snapshots':211,'captures':1111,'events':322,'frames':1433,'ACK_groups':64,'scalar_native_LINEARIZE':20,'scalar_native_VJP':20,'HELLO':1,'QUIT':1,'native_callbacks':167,'objective_C0_callbacks':40,'numerical_arrays':682,'parameter_gradient_blocks':22,'gradient_words':829263},'resources':{'work_seconds':180,'CPU_soft_hard_seconds':[190,200],'normal_timeout_seconds':240,'memory_max_bytes':2<<30,'address_space_max_bytes':2<<30,'single_file_max_bytes':64<<20,'unique_NPY_cache_bytes':256<<20,'single_NPY_bytes':16<<20,'descriptor_visits_per_capture':4000000,'descriptor_depth':256,'CPU_quota_percent':100,'nice':15},'local_exact_arithmetic_tolerance':'2^-42*(1+abs(exact_reference))','arithmetic_semantics':'Exact real two-atom raw-F64 law; fixed returned mean/z seeds; explicit Increment ABI duration bar0 only. Floating original normalized words retained separately. Source original transcendental/cubic implementation inherited, not rerun.','no_new_calls':['model','encoder','native','codec','LP','FD','target source','hard scoring'],'archive_scope':'Inherit exact root successful full archive/array audit pins. Independently stream original 229215660B journal twice and complete ACK reader once. Do not copy original archives or journal; compact results only.','type_adapter_changes':['Qualified group reader3 files are original unchanged.','Independent T inert adapter adds transparent original module descriptor, validates source pin separately; no module import.','Unique immutable original NPY cache raised128MiB to256MiB solely for229MB Runtime journal; AS remains2GiB.']}
create(src/'PLAN.json',bjson(plan))
prior=(R/'repo_audit_text_block_actual_readonly_v2/source/tba_typed.py').read_text();new=(src/'rva_typed.py').read_text()
create(root/'INERT_READER_ADAPTER.patch',''.join(difflib.unified_diff(prior.splitlines(True),new.splitlines(True),fromfile='accepted_T_v2/tba_typed.py',tofile='Runtime_readonly_v1/rva_typed.py')).encode())
registry=pin((src/'TYPED_REGISTRY.original.json').read_bytes());readers={n:pin((src/'vendor'/n).read_bytes()) for n in ('n4_return_pack.py','n4_return_reader.py','n4_fraction.py')}
binding={'schema':'ndu.runtime-v3.typed-readonly-input.v2','original_normal_job':plan['original_normal_job'],'inherited_archive_audit_normal_job':plan['inherited_archive_audit_normal_job'],'science_root':'/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v3/first_numeric_dispatch_v3/runs/b46e2efb741ffb08e423cfe9a48ee95d80241d11dcc88566f5872f79cc42b848/science','local_inputs':inputs,'registry_pin':registry,'reader_original_pins':readers}
binding['prior_readonly_failure']={'job':'1a2b645b8d7-d253-3b195','archive':{'path':'/home/qian-qi/work/ndu-runtime-v3-typed-readonly-29c21622-20261227-v1/first_readback_v1.original.zip','bytes':421954,'sha256':'a869275fc0ec9aa994c7589adc1dd9688dc7ae00ff1647e541d6301d4b8d04dc'}}
create(root/'INPUT_BINDING.json',bjson(binding));bp=pin((root/'INPUT_BINDING.json').read_bytes())
files={p.relative_to(src).as_posix():pin(p.read_bytes()) for p in sorted(src.rglob('*')) if p.is_file() and p.name!='SOURCE_MANIFEST.json'}
for name in files:
 if name.endswith('.py'):data=(src/name).read_bytes();ast.parse(data);compile(data,name,'exec')
create(src/'SOURCE_MANIFEST.json',bjson({'schema':'ndu.independent-readonly-source.v1','files':files}));mp=pin((src/'SOURCE_MANIFEST.json').read_bytes())
workspace='/home/qian-qi/work/ndu-runtime-v3-typed-readonly-29c21622-20261227-v2'
packagefiles={str(p.relative_to(root)):p.read_text() for p in [*sorted(src.rglob('*')),*(root/n for n in inputs),root/'INPUT_BINDING.json'] if p.is_file()}
packet={'schema':'ndu.runtime-readonly-packet.v1','workspace':workspace,'source_manifest':mp,'input_binding':bp,'files':packagefiles}
create(root/'SOURCE_PACKET.json',bjson(packet));pp=pin((root/'SOURCE_PACKET.json').read_bytes())
bootstrap="""import ast,hashlib,json,os,sys
from pathlib import Path
ROOT=Path(%r)
raw=sys.stdin.buffer.read((1<<20)+1)
if len(raw)>1<<20 or hashlib.sha256(raw).hexdigest()!=%r:raise ValueError('Exact fixed readonly packet')
p=json.loads(raw)
if p['workspace']!=str(ROOT):raise ValueError('Fixed owned root')
os.umask(0o077);ROOT.mkdir(exist_ok=False)
def write(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=data:raise OSError('Create-only original bytes')
write(ROOT/'SOURCE_PACKET.original.json',raw)
for name,text in p['files'].items():
 rel=Path(name)
 if rel.is_absolute() or '..' in rel.parts or rel.as_posix()!=name:raise ValueError('Exact relative member')
 write(ROOT/rel,text.encode())
source=ROOT/'source';mf=(source/'SOURCE_MANIFEST.json').read_bytes()
if hashlib.sha256(mf).hexdigest()!=p['source_manifest']['sha256']:raise ValueError('Source MF')
files=json.loads(mf)['files']
if {x.relative_to(source).as_posix() for x in source.rglob('*') if x.is_file()}!=set(files)|{'SOURCE_MANIFEST.json'}:raise ValueError('Exact source members')
n=0
for name,pin in files.items():
 data=(source/name).read_bytes()
 if {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}!=pin:raise ValueError('Source original pin')
 if name.endswith('.py'):ast.parse(data);compile(data,str(source/name),'exec');n+=1
write(ROOT/'PREPARATION.json',(json.dumps({'source':p['source_manifest'],'input':p['input_binding'],'AST_compile_only':n,'then_independent_readonly':True,'no_scientific_candidate_imports':True},sort_keys=True)+'\\n').encode())
os.execv('/usr/bin/python3.14',['/usr/bin/python3.14','-I','-B',str(source/'run_runtime_readonly.py'),'--source-manifest',p['source_manifest']['sha256'],'--input-sha256',p['input_binding']['sha256']])
"""%(workspace,pp['sha256'])
req={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-S','-B','-c',bootstrap],'stdin':(root/'SOURCE_PACKET.json').read_text(),'cwd':'/home/qian-qi/work','timeout_seconds':240,'memory_max_bytes':2<<30,'cpu_quota_percent':100,'nice':15,'idempotency_key':'ndu-runtime-v3-full-typed-native-readonly-29c21622-20261227-v2','env':{'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}}
create(root/'OPERATOR_REQUEST.original.json',bjson(req))
ready={'schema':'ndu.runtime-readonly-source-ready.v1','workspace':workspace,'packet':pp,'source_manifest':mp,'input_binding':bp,'source_members':len(files)+1,'AST_compile_only':sum(x.endswith('.py') for x in files),'normal_request':pin((root/'OPERATOR_REQUEST.original.json').read_bytes()),'scientific_calls':0,'pending':'One parent-authorized bounded readonly audit of original Runtime V3 only.'}
create(root/'SOURCE_READY.json',bjson(ready));print(json.dumps(ready,indent=2))
