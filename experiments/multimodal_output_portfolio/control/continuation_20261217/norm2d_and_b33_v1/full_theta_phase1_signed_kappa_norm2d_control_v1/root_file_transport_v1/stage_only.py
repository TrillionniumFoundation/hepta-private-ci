import hashlib,json,os,pathlib,stat,subprocess,sys,time
start=time.monotonic();cpu0=time.process_time();stdin_raw=sys.stdin.buffer.read((1<<20)+1)
assert len(stdin_raw)<=(1<<20)
v=json.loads(stdin_raw)
assert v['schema']=='root-phase1-signed-kappa-norm2d-observed-source-stage-v1'
root=pathlib.Path(v['task_root'])
assert str(root)=='/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-signed-kappa-norm2d-observed-v1'
assert root.parent.resolve()==root.parent and root.parent.is_dir() and not root.exists() and not root.is_symlink()
checks=0;reads=[]
def need(ok):
 global checks
 checks+=1
 assert ok
def pin(raw,row):
 need(len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'])
def read_pin(row,resolve=False):
 p=pathlib.Path(row['path']);p=p.resolve() if resolve else p
 need(p.is_absolute() and p.resolve()==p and row['bytes']<=8388608)
 with p.open('rb') as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_size==row['bytes'])
  raw=f.read(row['bytes']+1);b=os.fstat(f.fileno())
 stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 need(stamp(a)==stamp(b)==stamp(os.lstat(p)));pin(raw,row)
 reads.append({k:row[k] for k in ('path','bytes','sha256')})
 return raw
prepared={}
for row in v['rows']:
 p=pathlib.Path(row['path']);need(p.is_relative_to(root) and p.resolve()==p)
 raw=row['content'].encode('utf-8');pin(raw,row)
 need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==row['git_blob'])
 need(str(p) not in prepared);prepared[str(p)]=(raw,{k:row[k] for k in ('path','bytes','sha256','git_blob')})
need(v['input_pin']['path']==str(root/'INPUT.json') and v['process_pin']['path']==str(root/'PROCESS.json'))
need(v['input_pin']['sha256']=='15c2cb9cd1ad25784e2b53ca6d16bb8e62e8bd77a21b3e9f022d08796985821c' and v['input_pin']['bytes']==21421)
input_raw=prepared[v['input_pin']['path']][0];pin(input_raw,v['input_pin']);spec=json.loads(input_raw)
need(v['process_pin']['sha256']=='653baf56ef9ef52d31aa1634344127dde280f163b6a5d86348c6b43c29342b29' and v['process_pin']['bytes']==13645)
process_raw=prepared[v['process_pin']['path']][0];pin(process_raw,v['process_pin']);process=json.loads(process_raw)
need(process['task_root']==str(root) and process['input']['sha256']==v['input_pin']['sha256'] and process['unit']==v['unit'])
need(v['old_source_root']=='/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-signed-kappa-restoration-v1/source')
need(spec['schema']=='neural-media-full-theta-phase1-signed-kappa-norm2d-observed.v1' and spec['task_root']==str(root) and len(spec['sources'])==12)
need(spec['budget']['work_cpu_seconds']==180 and spec['budget']['service_runtime_max_seconds']==255 and spec['budget']['source_file_cap_bytes']==131072)
need(spec['menu']['local_rows']==195 and spec['menu']['hildreth_row_visits']==49920 and spec['menu']['reused_quality_VJP_rows']==48)
need(spec['selection']['target']=='original_kappa' and spec['selection']['baseline_nonregression_all96'] is False)
need(process['implementation']==spec['implementation'] and spec['implementation']['norm_primitive_calls_per_norm']==1 and spec['implementation']['fixed_total_norm_calls']==56)
need(spec['budget']['cpu_affinity']==[0] and spec['budget']['work_wall_seconds']==240 and spec['implementation']['complete_boundary_events']==428)
need(v['cloud_protocol_decision']['selection']=='authorized desktop fallback subject to final frozen source/input/process review')
need(spec['cloud_priority_status']['colab']['current_private_contract']['protocol_source_sha256']==v['cloud_protocol_decision']['protocol_sha256'])
for name,row in spec['sources'].items():
 need(row['path']==str(root/'source'/name))
 if row['path'] not in prepared:
  old={**row,'path':str(pathlib.Path(v['old_source_root'])/name)}
  prepared[row['path']]=(read_pin(old),row)
 for_check,for_row=prepared[row['path']];pin(for_check,row)
need(set(prepared)==set(row['path'] for row in spec['sources'].values())|{str(root/'INPUT.json'),str(root/'PROCESS.json'),spec['native_reuse_binding']['path']})
binding_raw=prepared[spec['native_reuse_binding']['path']][0];pin(binding_raw,spec['native_reuse_binding']);binding=json.loads(binding_raw)
negative=read_pin(binding['negative_result'])
need(len(prepared)==15 and len(v['rows'])==5)
need(json.loads(negative)['normal'] is True)
root_normal=json.loads(read_pin(binding['root_normal']))
need(root_normal['normal'] is True and root_normal['complete_result_sha256']==hashlib.sha256(negative).hexdigest())
need(root_normal['original_receiver_job']=='1a295956bfb-d253-1076' and root_normal['exit_code']==0)
for row in [spec[k] for k in ('bank_manifest','bank_root_normal','checkpoint','original_bundle','baseline_assessment')]+spec['baseline_trees']+list(spec['anchor_provenance'].values()):
 read_pin(row)
bank=json.loads(read_pin(spec['bank_root_normal']));bankroot=pathlib.Path(spec['bank_root'])
need(bank['normal'] is True and bank['metadata_only'] is True and bank['root']==str(bankroot))
need(bank['file_count']==len(bank['files'])==145 and sum(x['bytes'] for x in bank['files'])==bank['total_bytes']==1789527)
declared={'BANK_MANIFEST.json'};manifest=json.loads(read_pin(spec['bank_manifest']))
need(len(manifest['packets'])==16)
for packet in manifest['packets']:
 for item in packet['inputs']+packet['targets']+[packet['embedding']]:declared.add(item['name'])
need(declared=={r['path'] for r in bank['files']})
for row in bank['files']:
 rel=pathlib.PurePosixPath(row['path']);need(not rel.is_absolute() and '..' not in rel.parts)
 read_pin({**row,'path':str(bankroot/str(rel))})
old_manifest=json.loads(read_pin(binding['original_manifest']))
read_pin(binding['original_input']);native=json.loads(read_pin(binding['native_metadata']))
need(old_manifest['publication_complete'] is True and len(native['records'])==48)
old_files={r['name']:r for r in old_manifest['files']}
for k,row in enumerate(native['records']):
 name='gradients/'+str(k).zfill(2)+'.f32le'
 need(row['file']==old_files[name] and row['file']['bytes']==3308492)
 read_pin({**row['file'],'path':binding['original_gradient_root']+'/'+name})
read_pin(spec['runtime']['python_executable'],resolve=True)
unit=subprocess.run(['/usr/bin/systemctl','--user','--no-ask-password','--no-pager','show','--property=Id,LoadState,ActiveState,SubState,MainPID',v['unit']],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=8,check=False)
properties=dict(line.split('=',1) for line in unit.stdout.decode().splitlines() if '=' in line)
need(unit.returncode in (0,4) and properties.get('LoadState')=='not-found' and properties.get('MainPID')=='0')
root.mkdir(mode=0o700)
for name in ('source','inputs','tmp'):(root/name).mkdir(mode=0o700)
staged=[]
for path,(raw,row) in prepared.items():
 p=pathlib.Path(path);need(p.is_relative_to(root) and p.resolve()==p)
 with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 os.chmod(p,0o600);need(read_pin(row)==raw)
 staged.append({'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()})
need(not (root/'actual_one').exists())
result={'schema':'root-phase1-signed-kappa-norm2d-observed-stage-receipt-v1','normal':True,'scientific_execution':False,'stage_input_sha256':hashlib.sha256(stdin_raw).hexdigest(),'input_sha256':v['input_pin']['sha256'],'process_sha256':v['process_pin']['sha256'],'checks':checks,'root':str(root),'staged_files':staged,'full_read_pins':reads,'bank_model_input_closure_verified':145,'bank_physical_inventory_claimed_complete':False,'bank_extra_files_not_consumed_by_model':True,'native_gradient_files_full_hash_verified':48,'native_stage_read_bytes':158807616,'native_scientific_four_pass_budget_is_separate':True,'originals_modified':False,'unit_before':{'exit_code':unit.returncode,'stdout':unit.stdout.decode(),'stderr':unit.stderr.decode()},'cloud_protocol_decision':v['cloud_protocol_decision'],'actual_one_created':False,'cpu_seconds':time.process_time()-cpu0,'wall_seconds':time.monotonic()-start}
raw=(json.dumps(result,indent=2)+'\n').encode()
with (root/'ROOT_STAGE.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({'normal':True,'stage_receipt':str(root/'ROOT_STAGE.json'),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'staged_files':len(prepared),'checks':checks,'scientific_execution':False,'native_files':48,'cpu_seconds':result['cpu_seconds'],'wall_seconds':result['wall_seconds']}))
