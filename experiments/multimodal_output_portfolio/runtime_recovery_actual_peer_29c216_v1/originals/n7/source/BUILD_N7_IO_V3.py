"""Versioned N7 I/O successor. No numerical, data-selection or target access."""
from pathlib import Path
import ast,hashlib,json,os,sys,zipfile
OLD=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v2')
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3')
OLD_SOURCE='6b4130608a60b98897ba20aa9a3610536df1128097ef0f099fe626cd7302a28c'
OLD_EXECUTOR='1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505'
SCHEMA='ndu.modal4.n7.source.cpu.runtime-io-recovery.v3'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def raw(p,cap=4<<20,want=None):
 p=Path(p);assert p.is_absolute() and not any(x.is_symlink() for x in (p,*p.parents))
 a=p.stat();assert p.is_file() and a.st_nlink==1 and a.st_size<=cap
 b=p.read_bytes();c=p.stat()
 assert all(getattr(a,k)==getattr(c,k) for k in ('st_dev','st_ino','st_size','st_nlink','st_mtime_ns','st_ctime_ns'))
 if want is not None:assert pin(b)=={k:want[k] for k in ('bytes','sha256')}
 return b
def write(p,b):
 p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert raw(p,max(len(b),1))==b
 d=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 return {'path':str(p),**pin(b)}
def unwrap(r):return r.get('structuredContent') or json.loads(next(x['text'] for x in r['content'] if x['type']=='text'))
def replace_once(b,a,c):
 t=b.decode();assert t.count(a)==1,(a,t.count(a))
 return t.replace(a,c).encode()
spec=json.load(sys.stdin)
oldmfraw=raw(OLD/'frozen_source/SOURCE_MANIFEST.json');assert pin(oldmfraw)['sha256']==OLD_SOURCE
oldmf=json.loads(oldmfraw);files={n:raw(OLD/'frozen_source'/n,want=p) for n,p in oldmf['files'].items()}
oldexraw=raw(OLD/'execution/EXECUTOR_MANIFEST.json');assert pin(oldexraw)['sha256']==OLD_EXECUTOR
oldex=json.loads(oldexraw);exe={n:raw(OLD/'execution'/n,want=p) for n,p in oldex['files'].items()}
status=unwrap(spec['failed_normal']['STATUS']);logs=unwrap(spec['failed_normal']['LOGS'])
request=spec['failed_normal']['REQUEST'];start=unwrap(spec['failed_normal']['START'])
assert status['job_id']==start['job']['id']=='1a2b8ba87fa-49c7-8be'
assert request['idempotency_key']=='ndu-prospective-n7-generation-runtime-recovery-93254713-v2'
assert status['state']=='failed' and status['exit_code']==1 and status['output_complete'] and status['output_durable']
assert not status['automatic_retry'] and not status['timed_out']
for name in ('stdout','stderr'):
 q=logs[name];assert q['offset']==0 and q['eof'] and q['size']==q['next_offset']==status['log_bytes'][name]['seen']==status['log_bytes'][name]['stored']
 assert len(bytes.fromhex(q['bytes_hex']))==q['size']
failed=OLD/'first_generation_r2'
execution=json.loads(raw(failed/'control/EXECUTION.json'))
receipt=json.loads(raw(failed/'OUTER_RECEIPT.json'))
assert execution['actual_child'] is None and execution['passed_before_archive'] is False
assert receipt['passed'] is False and receipt['science_archive'] is None and receipt['failed_science_prefix'] is None
assert not (failed/'science').exists()
ROOT.mkdir(mode=0o700,exist_ok=False)
snap=ROOT/'prior_runtime_v2_failed_G_v1';snap.mkdir(mode=0o700)
oldfiles={}
for p in sorted(failed.rglob('*')):
 assert not p.is_symlink()
 if p.is_file():
  n=p.relative_to(failed).as_posix();b=raw(p,16<<20);oldfiles[n]=pin(b);write(snap/'original_output'/n,b)
assert oldfiles['control.original.zip']=={'bytes':22,'sha256':'8739c76e681f900923b900c9df0ef75cf421d39cabb54650c4b9ad19b6a76d85'}
normals={}
for name,value in spec['failed_normal'].items():normals[name]=write(snap/(name+'.original.json'),canonical(value))
snapshot={'schema':'ndu.n7.failed-runtime-v2-original-retention.v1','passed_as_science':False,
 'normal_job_id':status['job_id'],'normal_originals':normals,'original_files':oldfiles,
 'actual_scientific_child':None,'scientific_forward_calls':0,'old_archive_incomplete_bytes':22,
 'complete_expanded_files_copied_without_alteration':True,'later_evidence_preservation_is_not_old_stage_success':True,
 'old_source_manifest_sha256':OLD_SOURCE,'old_executor_manifest_sha256':OLD_EXECUTOR}
snaprecord=write(snap/'FAILED_G_SNAPSHOT.json',canonical(snapshot))
snapzip=snap/'FAILED_G_ORIGINALS.later-preserved.zip'
with zipfile.ZipFile(snapzip,'x',compression=zipfile.ZIP_STORED) as z:
 for p in sorted(snap.rglob('*')):
  if p.is_file() and p!=snapzip:z.write(p,p.relative_to(snap).as_posix())
with zipfile.ZipFile(snapzip) as z:
 for n in z.namelist():assert z.read(n)==raw(snap/n,16<<20)
snappin={'path':str(snapzip),**pin(raw(snapzip,16<<20))}
plan=json.loads(files['PLAN.json']);assert plan['root']==str(OLD)
plan['root']=str(ROOT)
for row in plan['stages'].values():
 row['output']=row['output'].replace('_r2','_r3')
 row['normal_key']=row['normal_key'].replace('runtime-recovery-93254713-v2','runtime-io-recovery-93254713-v3')
files['PLAN.json']=canonical(plan)
s=files['source/n7_contract.py'].decode()
assert str(OLD) in s
s=s.replace(str(OLD),str(ROOT)).replace('cpu.runtime-recovery.v2','cpu.runtime-io-recovery.v3')
s=s.replace('runtime-recovery-93254713-v2','runtime-io-recovery-93254713-v3')
for a,b in [('first_generation_r2','first_generation_r3'),('first_generation_readback_r2','first_generation_readback_r3'),
 ('first_target_install_r2','first_target_install_r3'),('first_scoring_r2','first_scoring_r3')]:s=s.replace(a,b)
files['source/n7_contract.py']=s.encode()
files['source/run_n7.py']=replace_once(files['source/run_n7.py'],'from actor72_io import read,save,write,manifest,identity,error_row','from actor72_io import read,save,write,identity,error_row')
files['source/run_n7.py']=replace_once(files['source/run_n7.py'],'from mm4_archive import preserve','from n7_runtime_io import preserve,manifest')
files['source/n7_artifacts.py']=replace_once(files['source/n7_artifacts.py'],'from actor72_io import read,record,manifest,identity','from actor72_io import read,record,identity\nfrom n7_runtime_io import manifest')
exe['execute_n7.py']=replace_once(exe['execute_n7.py'],'from actor72_io import read,write,save,record,manifest,copy_members,identity,error_row,write_all','from actor72_io import read,write,save,record,copy_members,identity,error_row,write_all')
exe['execute_n7.py']=replace_once(exe['execute_n7.py'],'from mm4_archive import preserve','from n7_runtime_io import preserve,manifest')
files['source/n7_runtime_io.py']=spec['adapter_source'].encode()
profile={'schema':'ndu.n7.runtime-io-recovery.v3','original_source_manifest_sha256':OLD_SOURCE,
 'original_executor_manifest_sha256':OLD_EXECUTOR,'prior_failed_G':snaprecord,'prior_failed_G_complete_later_archive':snappin,
 'original_source_member_limit':192,'new_source_member_limit':256,'new_source_members':len(files)+1,
 'source_extension_only_for_new_schema_and_exact_owned_locations':True,
 'source_and_archive_interfaces_changed':True,'numerical_method_source_changed':False,
 'all_vendored_B2_and_dependency_bytes_unchanged':True,
 'single_link_ordinary_inputs_outputs_unchanged':True,'unchanged_archive_physical_caps':True,
 'old_archive_strategy':'64 MiB unconditional reserve before every next member',
 'new_archive_strategy':'1024 plus sum(512 plus twice UTF8 name bytes), with independent physical cap on every write',
 'archive_ZIP_STORED_inventory_and_complete_SHA_EOF_CRC_verifier_unchanged':True,
 'source_copy_manifest_locations':['frozen_source','interface_qualification_v1/source_copy','each declared stage/control/source'],
 'normal_keys_and_output_roots_new':True,'private_target_source_reads':0,
 'target_release_barrier':'joint and Direct exact frozen checkpoints, inference and scoring protocol, seven-row target-free payloads and independent readback required before original T',
 'selection_plan_identity':'fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8',
 'fixed_inputs_selection_model_numerics_fees_stage_order_unchanged':True,
 'previous_failed_once_key_and_failed_controls_not_modified':True}
files['RUNTIME_IO_RECOVERY.json']=canonical(profile)
assert len(files)==profile['new_source_members']<=256
changed=sorted(n for n in oldmf['files'] if files[n]!=raw(OLD/'frozen_source'/n))
assert changed==['PLAN.json','source/n7_artifacts.py','source/n7_contract.py','source/run_n7.py']
assert all(files[n]==raw(OLD/'frozen_source'/n) for n in oldmf['files'] if n.startswith(('vendor_b2/','dependencies/')))
exchanged=sorted(n for n in oldex['files'] if exe[n]!=raw(OLD/'execution'/n))
assert exchanged==['execute_n7.py']
for n,b in files.items():
 if n.endswith('.py'):ast.parse(b,filename=n)
 write(ROOT/'frozen_source'/n,b)
newmf=write(ROOT/'frozen_source/SOURCE_MANIFEST.json',canonical({**oldmf,'schema':SCHEMA,'files':{n:pin(b) for n,b in sorted(files.items())}}))
for n,b in exe.items():
 if n.endswith('.py'):ast.parse(b,filename=n)
 write(ROOT/'execution'/n,b)
newex=write(ROOT/'execution/EXECUTOR_MANIFEST.json',canonical({**oldex,'files':{n:pin(b) for n,b in sorted(exe.items())}}))
archive=ROOT/'SOURCE.original.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
 for folder in ('frozen_source','execution'):
  for p in sorted((ROOT/folder).rglob('*')):
   if p.is_file():z.write(p,p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(archive) as z:
 for n in z.namelist():assert z.read(n)==raw(ROOT/n)
assert raw(OLD/'frozen_source/SOURCE_MANIFEST.json')==oldmfraw and raw(OLD/'execution/EXECUTOR_MANIFEST.json')==oldexraw
assert {p.relative_to(failed).as_posix():pin(raw(p,16<<20)) for p in sorted(failed.rglob('*')) if p.is_file()}==oldfiles
result={'schema':'ndu.n7.runtime-io-v3-source-install.v1','passed':True,'source_manifest':newmf,
 'executor_manifest':newex,'source_members':len(files),'changed_source_members':changed,
 'added_source_members':sorted(set(files)-set(oldmf['files'])),'changed_executor_members':exchanged,
 'all_old_numerical_and_vendor_sources_byte_identical':True,'old_failed_job':snapshot,
 'failure_later_archive':snappin,'source_archive':{'path':str(archive),**pin(raw(archive,8<<20))},
 'scientific_calls':0,'private_target_body_reads':0,'source_interface_changed':True,'archive_strategy_changed':True}
rr=write(ROOT/'SOURCE_INSTALL_RESULT.json',canonical(result))
print(json.dumps({'passed':True,'result':rr,'source_manifest':newmf,'executor_manifest':newex,
 'source_members':len(files),'changed_source_members':changed,'changed_executor_members':exchanged,
 'source_archive':result['source_archive'],'scientific_calls':0},sort_keys=True,separators=(',',':')))
