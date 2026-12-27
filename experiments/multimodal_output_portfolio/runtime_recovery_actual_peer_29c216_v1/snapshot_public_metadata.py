"""Read existing public metadata only; no candidate/H/Git/model invocation."""
from pathlib import Path
import hashlib,json,os,stat,subprocess,time
OUT=Path(__file__).resolve().parent
OTHER=Path('/workspace/scratch/93254713cb3c')
CPU=OTHER/'runtime_audit/public_cpu28_actual_v1'
N7=OTHER/'runtime_audit/public_n7_io_v3'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canonical(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
def put(n,b):
 p=OUT/n;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 return {'path':str(p),**pin(b)}
snapshots={}
def read(p):
 a=p.lstat();assert stat.S_ISREG(a.st_mode) and a.st_size<=2<<20
 b=p.read_bytes();c=p.lstat()
 assert all(getattr(a,k)==getattr(c,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),str(p)
 snapshots[str(p)]={'original':pin(b),'mtime_ns':a.st_mtime_ns,'stable_during_read':True}
 return b
def unwrap(v):
 if v.get('status')=='fulfilled':v=v['value']
 if 'content' in v:
  assert not v.get('isError')
  texts=[x['text'] for x in v['content'] if x.get('type')=='text'];assert len(texts)==1
  v=json.loads(texts[0])
 return v

began=time.time()
normal_results={}
normal_stdout={}
for group,root,labels in [('cpu',CPU,('cpu28','transfer','independent_readback')),('n7',N7,('failed_v2_G','build','qualification'))]:
 for label in labels:
  objs={}
  for kind in ('REQUEST','START','STATUS','LOGS'):
   p=root/'normal'/(label+'.'+kind+'.original.json')
   b=read(p);put('originals/'+group+'/normal/'+p.name,b)
   objs[kind]=unwrap(json.loads(b))
  request,start,status,logs=[objs[k] for k in ('REQUEST','START','STATUS','LOGS')]
  job=start['job'];jid=job['id'];expected_exit=1 if label=='failed_v2_G' else 0
  assert jid==status['job_id']==logs['job_id']
  for key in ('host','executable','args','cwd','idempotency_key'):assert request[key]==job[key],(label,key)
  assert start['launch']['ok'] is True and job['launch_state']=='launched'
  assert status['exit_code']==expected_exit and status['state']==('failed' if expected_exit else 'succeeded')
  assert all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
  assert all(status[k] is False for k in ('automatic_retry','cancelled','timed_out'))
  stream_pins={}
  for which in ('stdout','stderr'):
   row=logs[which];b=bytes.fromhex(row['bytes_hex'])
   assert row['offset']==0 and row['eof'] is True and row['next_offset']==row['size']==len(b)
   assert row['text'].encode()==b
   assert status['log_bytes'][which]=={'seen':len(b),'stored':len(b)}
   assert status['log_synced'][which] is True and status['log_truncated'][which] is False and status['log_errors'][which] is None
   stream_pins[which]=put('streams/'+group+'_'+label+'.'+which+'.original',b)
   if which=='stdout':normal_stdout[group+'_'+label]=b
  args=request['args'];inline=None
  if '-c' in args:
   inline=put('inline_sources/'+group+'_'+label+'.original.py',args[args.index('-c')+1].encode())
  normal_results[group+'_'+label]={'job_id':jid,'request_digest':job['request_digest'],
   'host':job['host'],'key':job['idempotency_key'],'exit_code':expected_exit,
   'state':status['state'],'complete_durable':True,'no_retry_timeout_cancel':True,
   'resources':{k:request.get(k) for k in ('timeout_seconds','cpu_quota_percent','memory_max_bytes','nice')},
   'stream_originals':stream_pins,'inline_source':inline}

selected={}
for group,root in [('cpu',CPU),('n7',N7)]:
 for p in sorted(root.rglob('*')):
  if not p.is_file() or 'normal' in p.relative_to(root).parts:continue
  assert p.suffix in ('.json','.py','.md'),str(p)
  rel=p.relative_to(root).as_posix();b=read(p)
  selected[group+'/'+rel]=put('originals/'+group+'/'+rel,b)
review_root=OTHER/'hepta-private-ci/experiments/multimodal_output_portfolio/n7_runtime_io_review_20261227_9325'
for name in ('ROOT_REVIEW.json','GATE_QUALIFICATION.original.json'):
 p=review_root/name;b=read(p);selected['published_review/'+name]=put('originals/published_review/'+name,b)

matches=[]
for normal_name,local_name in [('cpu_independent_readback','cpu/independent_readback/RESULT.json'),('n7_qualification','n7/interface_qualification_v1/RESULT.json')]:
 line=json.loads(normal_stdout[normal_name]);want=line['result']
 b=(OUT/'originals'/local_name).read_bytes();full=pin(b)
 candidates=[b[:-i] if i else b for i in range(5) if i==0 or b.endswith(b'\n'*i)]
 good=[v for v in candidates if pin(v)=={k:want[k] for k in ('bytes','sha256')}]
 assert len(good)==1,(normal_name,full,want)
 actual=good[0];record={'normal':normal_name,'published_file':full,'actual_result':want,
  'extra_trailing_LF':len(b)-len(actual),'json_semantics_equal':json.loads(actual)==json.loads(b)}
 record['retained_actual_bytes']=put('exact_result_originals/'+normal_name+'.RESULT.json',actual)
 matches.append(record)

own=Path('/workspace/scratch/29c21622cfa1/repo_audit_cpu_external_recovery_40af_v1/candidate')
mf_bytes=read(own/'frozen_source/SOURCE_MANIFEST.json');mf=json.loads(mf_bytes)
outer=read(own/'execution/execute_n7.py');vendor=read(own/'frozen_source/vendor_b2/vendor/actor72_io.py')
assert len(mf['files'])==252 and pin(mf_bytes)['sha256']=='43cf0369d87ffc3c31c52cc57dca95d658ebe5d73033a1a610dfa78d6f7ae290'
assert b'1 <= len(files) <= 192' in vendor and b'from actor72_io import' in outer
hold={'schema':'repo.audit.n7.outer-source-gate-hold.v1','source_manifest':pin(mf_bytes),
 'listed_source_files':252,'unchanged_vendor_manifest_upper_limit':192,
 'affected_package':str(own.parent),'status':'HOLD_SOURCE_ONLY_NOT_EXECUTED',
 'fault_location':'execution/execute_n7.py imports actor72_io.manifest; the outer source check rejects before child launch',
 'not_the_same_gate':'pp_io.source upper limit 256 does not alter actor72_io.manifest upper limit 192',
 'preserve_sealed_package':True,'CPU_28_actual_success_unchanged':True,
 'normal_reader_v2_proposal':'PAUSED: an actual complete independent CPU admission already exists; do not duplicate',
 'comparable_external_failure_job':'1a2b8ba87fa-49c7-8be',
 'future_fix_requires_separate_review':'Do not silently raise a vendor gate. Review the separately versioned external I/O adapter and its actual entry qualification.'}
put('N7_43cf_SOURCE_ONLY_HOLD.json',canonical(hold))
put('originals/own_held_source/SOURCE_MANIFEST.json',mf_bytes)
put('originals/own_held_source/execute_n7.py',outer)
put('originals/own_held_source/actor72_io.py',vendor)

listed=subprocess.run(['rg','--files',str(OTHER)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
 timeout=30,check=False)
assert listed.returncode==0 and not listed.stderr
names=[]
for s in listed.stdout.decode().splitlines():
 relative=Path(s).relative_to(OTHER).as_posix()
 public=relative.startswith('runtime_audit/public_') or relative.startswith('hepta-private-ci/experiments/multimodal_output_portfolio/')
 if public and any(term in relative.lower() for term in ('direct','n7','prospective')):names.append(relative)
put('PUBLIC_RELATED_FILENAMES_SNAPSHOT.json',canonical({'scope':str(OTHER),'public_names_only':True,
 'content_not_opened_by_inventory':True,'does_not_prove_absence_of_remote_jobs':True,'paths':sorted(names)}))
result={'schema':'repo.audit.direct-n7-existing-public-metadata.v1','passed':True,
 'scope':'Existing local public source/metadata only; no H/Git/ML/codec/target/native or candidate invocation',
 'snapshot_unix_seconds':began,'read_snapshot_pins':snapshots,'normal_chains':normal_results,
 'exact_stdout_result_matches':matches,'retained_selected_files':selected,'hold':hold,
 'scientific_or_independent_admission_replays':0,'inventory_names':len(names)}
put('SNAPSHOT_REVIEW.json',canonical(result))
print(json.dumps({'passed':True,'normal_chains':len(normal_results),'snapshotted_files':len(snapshots),
 'source_only_HOLD':True,'new_scientific_or_admission_calls':0,'result':str(OUT/'SNAPSHOT_REVIEW.json')},sort_keys=True))
