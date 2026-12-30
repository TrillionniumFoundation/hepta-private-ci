import ast,base64,hashlib,json,os,sys,zlib
from pathlib import Path
p=json.load(sys.stdin);os.umask(0o077)
C=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
S=C/'ndu_implicit_autograd_qualification_source_v3'
T=C/'ndu_implicit_autograd_transport_source_v3';B=C/'execution/implicit_autograd_qualification_bundle_v3'
A=C/'execution/implicit_autograd_qualification_actual_rog_v3'
assert not T.exists() and not B.exists() and not A.exists()
T.mkdir(mode=0o700);B.mkdir(mode=0o700)
def ident(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def fid(path):return dict(path=str(path),**ident(path.read_bytes()))
def write(path,raw):
 with path.open('xb') as f:f.write(raw)
 return fid(path)
def js(path,value):return write(path,(json.dumps(value,sort_keys=True,indent=2)+'\n').encode())
freeze=S/'SOURCE_FREEZE_V3.json'
assert ident(freeze.read_bytes())==dict(bytes=928,sha256='05897b266551f644742b2bd8fa36ef3d8cc7d8363d1f8b6f117c04183f12b6da')
scientific=json.loads(freeze.read_bytes());assert len(scientific['files'])==6
source_map={}
for name,expected in scientific['files'].items():
 assert Path(name).name==name
 raw=(S/name).read_bytes();assert ident(raw)==expected
 if name.endswith('.py'):ast.parse(raw)
 source_map[name]=S/name
source_map['SOURCE_FREEZE_V3.json']=freeze
source_map['completion_control_supervisor_v1.py']=C/'four_modal_ndu_tail_calls4_transport_v1_source/completion_control_supervisor_v1.py'
source_map['PRIOR_ENVIRONMENT.json']=C/'execution/implicit_autograd_environment_actual_rog_v1/implicit_autograd_environment.json'
source_map['PRIOR_ENVIRONMENT_ROG_RECEIPT.json']=C/'execution/implicit_autograd_environment_actual_rog_v1/ROG_RUN_RECEIPT.json'
source_map['ROUTE_REVIEW.json']=C/'execution/implicit_autograd_environment_rog_prepare_v2/ROUTE_REVIEW.json'
source_map['KAGGLE_OBSERVATION.json']=C/'execution/implicit_autograd_environment_rog_prepare_v2/KAGGLE_OBSERVATION_V2.json'
assert ident(source_map['completion_control_supervisor_v1.py'].read_bytes())==dict(bytes=7348,sha256='ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403')
assert ident(source_map['PRIOR_ENVIRONMENT.json'].read_bytes())==dict(bytes=2409,sha256='37005a065624f750eb2c4ce1da455ff5fbee7e5324e90d9468cd6e9e75116ca9')
environment=json.loads(source_map['PRIOR_ENVIRONMENT.json'].read_text())
assert environment['torch_version']=='2.9.1+cpu' and environment['rlimit_as']==[17179869184]*2 and len(environment['affinity'])==1
assert all(environment[k]==0 for k in ['model_calls','operator_forward_calls','operator_backward_calls','training_updates','qualification_source_imports'])
driver=p['driver'].encode();entry=p['entry'].encode();ast.parse(driver);ast.parse(entry)
tfiles=[write(T/'TRANSPORT_DRIVER.py',driver),write(T/'PUBLIC_ENTRY_TEMPLATE.py',entry),write(T/'TRANSPORT_PROTOCOL_V3_ZH.md',p['protocol'].encode()),write(T/'BUILD_BUNDLE_V3.py',p['builder_source'].encode())]
cases=['nonuniform_joint','zero_risk_coefficient','small_delta_unequal_support','large_delta','zero_variance','single_atom','maximum_atom_count']
public_names=['case_'+n+'.json' for n in cases]+['shared_parameter_chain.json','dependence.json','negative_cases.json','SOURCE_BEFORE.json','SOURCE_AFTER.json','ENVIRONMENT.json','GATES.json','QUALIFICATION.json','FAILED.json']
assert len(public_names)==len(set(public_names))==16
counts=dict(algebraic_cases=7,shared_stages=3,gradient_components_compared=172,scalar_values_compared=8,torch_gradcheck_cases=7,independent_reference_roots=366,negative_cases_passed=10,model_calls=0,native_calls=0,parameter_updates=0)
run=dict(schema='hepta.implicit-autograd-run-freeze.v3',status='FROZEN_AWAITING_ROOT_EXECUTION_REVIEW',science_source_freeze=fid(freeze),science_files=scientific['files'],actual_working_directory=str(A),expected_torch_version=environment['torch_version'],prior_environment=fid(source_map['PRIOR_ENVIRONMENT.json']),prior_environment_rog_receipt=fid(source_map['PRIOR_ENVIRONMENT_ROG_RECEIPT.json']),route=fid(source_map['ROUTE_REVIEW.json']),kaggle_observation=fid(source_map['KAGGLE_OBSERVATION.json']),qualified_supervisor=fid(source_map['completion_control_supervisor_v1.py']),driver=ident(driver),entry_template=ident(entry),expected_counts=counts,public_result_names=public_names,artifacts=['implicit_ndu_public_results.zip','bundle_receipt.json'],actual_affinity_cpus=1,per_process_as_bytes=17179869184,aggregate_memory_cap_required=False,inner_acceptance_seconds=180,scientific_tree_hard_timeout_seconds=240,outer_timeout_seconds=600,artifact_max_bytes=33554432,requested_rog_memory_max_bytes=2147483648,requested_rog_cpu_quota_percent=100,no_automatic_scientific_retry=True,private_inputs=0,model_calls=0,native_calls=0,training_updates=0)
run_identity=js(B/'RUN_FREEZE_V3.json',run);source_map['RUN_FREEZE_V3.json']=B/'RUN_FREEZE_V3.json'
packet=dict(schema='hepta.implicit-autograd-transport-packet.v3',sources={},scientific_freeze_name=freeze.name,scientific_freeze_identity=ident(freeze.read_bytes()),expected_torch_version=environment['torch_version'],qualification_schema='hepta.ndu-implicit-autograd-qualification.v3',expected_counts=counts,public_result_names=public_names)
for name,original in sorted(source_map.items()):
 raw=original.read_bytes();assert len(raw)<=65536
 packet['sources'][name]=dict(identity=ident(raw),compressed_b85=base64.b85encode(zlib.compress(raw,9)).decode())
packet_raw=(json.dumps(packet,sort_keys=True,indent=2)+'\n').encode()
packet_identity=write(B/'PACKET.json',packet_raw);assert len(packet['sources'])==13 and len(packet_raw)<512*1024
source=p['entry'].replace('__DRIVER_B64__',base64.b64encode(driver).decode()).replace('__DRIVER_SHA__',ident(driver)['sha256']).replace('__PACKET_B85__',base64.b85encode(zlib.compress(packet_raw,9)).decode()).replace('__PACKET_SHA__',ident(packet_raw)['sha256']).encode()
ast.parse(source);assert len(source)<=256*1024 and b'__DRIVER_' not in source and b'__PACKET_' not in source
source_identity=write(B/'source.py',source)
inv=dict(host='rog',executable=environment['python_executable'],args=['-B',str(B/'source.py')],cwd=str(A),env=dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1'),idempotency_key='ndu-implicit-autograd-qualification-rog-ca8ebade3ce1-v3',cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=600,nice=10)
inv_identity=js(B/'ROG_INVOCATION_V3.json',inv)
sources_index={name:dict(original_path=str(path),**ident(path.read_bytes())) for name,path in source_map.items()}
frozen=js(B/'SOURCE_FREEZE.json',dict(schema='hepta.implicit-autograd-bundle-freeze.v3',source=source_identity,packet=packet_identity,run=run_identity,invocation=inv_identity,transport_files=tfiles,packet_source_files=sources_index,packet_members=len(sources_index),science_source_members=6,scientific_executions=0,qualification_imports=0,private_inputs=0))
candidate=js(T/'TRANSPORT_CANDIDATE_V3.json',dict(schema='hepta.implicit-autograd-transport-candidate.v3',status='SOURCE_ONLY_AWAITING_REVIEW',source_directory=str(T),bundle_directory=str(B),files=tfiles,bundle_source=source_identity,run=run_identity,packet=packet_identity,source_freeze=frozen,invocation=inv_identity,scientific_executions=0))
for name,row in packet['sources'].items():
 raw=zlib.decompress(base64.b85decode(row['compressed_b85']));assert ident(raw)==row['identity'] and raw==source_map[name].read_bytes()
assert not A.exists()
result=dict(all_passed=True,source=source_identity,run=run_identity,packet=packet_identity,bundle_freeze=frozen,transport_candidate=candidate,invocation=inv_identity,packet_source_count=13,scientific_source_count=6,expected_torch_version=environment['torch_version'],actual_directory_not_created=True,model_calls=0,operator_calls=0,decimal_roots=0)
js(T/'MATERIALIZATION_RECEIPT_V3.json',result);print(json.dumps(result,sort_keys=True))
