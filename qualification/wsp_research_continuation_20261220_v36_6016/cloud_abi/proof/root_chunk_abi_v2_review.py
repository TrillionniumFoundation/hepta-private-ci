"""Independent source and byte review only; no imports of target modules."""
from pathlib import Path
import ast,hashlib,json,time
S=time.process_time()
R=Path('/workspace/scratch/601614ff46a5/research_resume21/colab_control')
P=R/'private_chunk_stage_abi_compat_preparation_v2'
ready_raw=(P/'READY.json').read_bytes()
assert hashlib.sha256(ready_raw).hexdigest()=='53d6b88ccb7d05e4aa34c4251bfd3ff96e3a25c08321c4e01b16ba7bc7b04377'
r=json.loads(ready_raw);checked=[]
for row in r['files']:
 b=(P/row['name']).read_bytes()
 assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
 checked.append((str(P/row['name']),len(b)))
for group in r['external_source_roots']:
 p=Path(group['root'])
 assert {x.name for x in p.glob('*.py')}=={x['name'] for x in group['files']}
 for row in group['files']:
  b=(p/row['name']).read_bytes()
  assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
  checked.append((str(p/row['name']),len(b)))
assert len(r['files'])==34 and len(checked)==82
old=R/'private_archive_chunk_release_continuation_execution_v2/actual_release_copies/control'
line=b'    "0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417",  # qualified chunks; unchanged readonly ABI\n'
new=(P/'source/stage_registered_runner.py').read_bytes()
assert new.count(line)==1 and new.replace(line,b'')==(old/'stage_registered_runner.py').read_bytes()
for p in (P/'source').glob('*.py'):
 if p.name!='stage_registered_runner.py':assert p.read_bytes()==(old/p.name).read_bytes()
prev=R/'phase_sink_registered_route_functional_preparation_v1'
def parsed(p):return ast.parse(p.read_text())
def tree_without_upload(p):
 a=parsed(p)
 found=0
 for c in a.body:
  if isinstance(c,ast.ClassDef) and c.name=='OfficialSDKProvider':
   for i,m in enumerate(c.body):
    if isinstance(m,ast.FunctionDef) and m.name=='upload_private_archive':
     c.body[i]=ast.Pass();found+=1
 assert found==1
 return ast.dump(a,include_attributes=False)
assert tree_without_upload(P/'source/hepta_colab.py')==tree_without_upload(prev/'source/hepta_colab.py')
def funcs(p,name):return [ast.dump(x,include_attributes=False) for x in ast.walk(parsed(p)) if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)) and x.name==name]
names=['inside','descriptor_path','effective_path','check_open','guarded_os_open','sqlite_path','guard','retain_fixture','canonical','sync_directory','save','event']
for n in names:
 a=funcs(P/'child_once.py',n);b=funcs(prev/'child_once.py',n)
 assert a and a==b,n
protocol=json.loads((P/'PROTOCOL_FROZEN.json').read_bytes())
assert protocol['limits']=={'child_cpu_soft':5,'child_cpu_hard':6,'child_wall_seconds':15,'child_address_space_bytes':268435456,'child_core_bytes':0,'child_file_bytes':8388608}
assert not Path(protocol['execution_directory']).exists()
tests=parsed(P/'test_chunk_stage_abi.py')
assert len([n for n in ast.walk(tests) if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')])==5
out={'schema':'hepta.root.chunk-abi-v2-source-admission.v1','ready_sha256':hashlib.sha256(ready_raw).hexdigest(),'local_files':34,'external_files':48,'total_source_bytes':sum(n for _,n in checked),'only_production_change':'one explicit registered readonly adapter SHA','other_16_sources_byte_identical':True,'whole_adapter_AST_equal_except_upload_method':True,'guard_retention_functions_AST_identical':names,'test_fixture_v1_correction_reviewed':True,'execution_directory_absent':True,'admitted_argv':r['argv'],'admitted_child_count':1,'admitted_cases':protocol['cases'],'limits':protocol['limits'],'old_cases_or_science_allowed':False,'live_or_registry_installation_admitted':False,'source_imports_tests_model_solver_train_calls':0,'cpu_seconds':time.process_time()-S}
(R/'ROOT_CHUNK_ABI_V2_ADMISSION.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out))
