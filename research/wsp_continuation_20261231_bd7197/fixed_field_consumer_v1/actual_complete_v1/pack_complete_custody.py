"""Byte-only custody of a completed run; no model or consumer imports."""
import hashlib,json,os,resource,signal,stat,zipfile
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,)*2)
signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.alarm(20)
R=Path('/workspace/scratch/bd719729a748/fixed_field_consumer_actual_v1')
C=Path('/workspace/scratch/bd719729a748/fixed_field_consumer_admission_v1')
OUT=Path('/dev/shm/bd719729_wsp/fixed_field_consumer_complete_custody_v2')
def sha(b):return hashlib.sha256(b).hexdigest()
def js(b):return json.loads(b)
def encode(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def stable(p):
 a=p.stat(follow_symlinks=False);assert stat.S_ISREG(a.st_mode)
 b=p.read_bytes();z=p.stat(follow_symlinks=False)
 names=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
 assert all(getattr(a,k)==getattr(z,k) for k in names) and len(b)==a.st_size
 return b
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  v=memoryview(b)
  while v:n=os.write(fd,v);assert n>0;v=v[n:]
  os.fsync(fd)
 finally:os.close(fd)
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
items={};sources=[]
def add(member,p,role,expected=None):
 b=stable(p)
 if expected:assert len(b)==expected['bytes'] and sha(b)==expected['sha256']
 assert member not in items;items[member]=b
 sources.append({'member':member,'source_path':str(p),'role':role,'bytes':len(b),'sha256':sha(b)})
m=js(stable(R/'actual_once/EVIDENCE_MANIFEST.json'));assert len(m['files'])==22
for d in m['files']:add('original_output/'+d['path'],R/'actual_once'/d['path'],'original_completed_output',d)
for n in ('EVIDENCE_MANIFEST.json','OWNER_TERMINAL.json'):add('original_output/'+n,R/'actual_once'/n,'original_completed_output')
actual=[d for d in sources if d['role']=='original_completed_output']
assert len(actual)==24 and sum(d['bytes'] for d in actual)==2032198
for n in ('ROOT_EXTERNAL_AND_CONTROL_OBSERVATIONS.json','SCIENCE_INTENT.json'):add('original_root/'+n,R/n,'original_root_observation')
for n in ('CONTROL_MANIFEST.json','FINAL_SOURCE_REVIEW.json','EXECUTION_CONFIG.json','RUNTIME_ADMISSION.json','SCIENCE_REQUEST.root-only.json'):add('original_control/'+n,C/n,'original_control')
env=Path(__file__).parent/'ENVIRONMENT.original.json'
add('original_environment/ENVIRONMENT.json',env,'original_environment',{'bytes':774192,'sha256':'3068326edcd278d733e3dbe65245553f52542f6ac25d96afda5f19b66364478a'})
for p in sorted((R/'transport').rglob('*')):
 if p.is_file():add('transport/'+p.relative_to(R/'transport').as_posix(),p,'new_byte_transport_evidence')
add('transport/RESULT.first_read_65536.part',R/'actual_once/science/RESULT.first_read_65536.part','original_root_result_prefix')
add('custody_source/receive_chunk.py',R/'receive_chunk.py','new_byte_receiver_source')
add('custody_source/pack_truncated_ENOSPC_UNEXECUTED.py',R/'pack_complete_custody.py','unexecuted_truncated_draft')
add('custody_source/pack_complete_custody.py',Path(__file__),'new_byte_custody_source')
result=js(items['original_output/science/RESULT.json']);owner=js(items['original_output/OWNER_TERMINAL.json'])
obs=js(items['original_root/ROOT_EXTERNAL_AND_CONTROL_OBSERVATIONS.json']);s=obs['status']
assert result['completed'] is True and result['status']=='completed_fixed_consumer_diagnostic'
assert s['job_id']=='1a2d42a323e-5600-372d' and s['exit_code']==0 and s['state']=='succeeded'
assert all(s[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
assert s['timed_out'] is False and owner['physical']['returncode']==0 and owner['physical']['direct_child_reaped'] is True
rb=items['original_output/science/RESULT.json'];assert owner['physical']['result']=={'bytes':len(rb),'sha256':sha(rb)}
assert items['original_output/science/RUNTIME_BEFORE.json']==items['original_output/science/RUNTIME_AFTER.json']
for key,n in [('config','EXECUTION_CONFIG.json'),('final_review','FINAL_SOURCE_REVIEW.json'),('runtime_admission','RUNTIME_ADMISSION.json')]:
 b=items['original_control/'+n];assert result['bindings'][key]=={'bytes':len(b),'sha256':sha(b)}
def rows(n):return [js(x) for x in items['original_output/science/'+n].splitlines()]
tp,te=rows('TRAIN_PREDICTIONS.jsonl'),rows('TRAIN_EVALUATION.jsonl')
xp,xe=rows('EXPOSED_PREDICTIONS.jsonl'),rows('EXPOSED_EVALUATION.jsonl')
assert len(tp)==len(te)==384 and len(xp)==len(xe)==64
payoff_checks=0;train_correct={};exposed_correct={};pairs={}
for i,(p,e) in enumerate(zip(tp,te)):
 assert p['index']==e['index']==i and p['row_id']==e['row_id']
 assert len(p['scores'])==len(e['payoffs'])==8 and e['terminal_label'] in (-1,1)
 for f,v in p['scores'].items():
  good=int(v['action']==e['terminal_label']);assert e['payoffs'][f]==good;payoff_checks+=1
  train_correct[f]=train_correct.get(f,0)+good
for i,(p,e) in enumerate(zip(xp,xe)):
 assert p['index']==e['index']==i and p['flow']==e['flow'] and e['terminal_label'] in (-1,1)
 meta=e['evaluation_metadata'];family=meta['family'];pairs.setdefault((family,meta['pair']),[]).append(meta['mirror'])
 for f,designs in p['scores'].items():
  assert len(designs)==5
  for d,v in designs.items():
   key=f+'::'+d;good=int(v['action']==e['terminal_label']);assert e['payoffs'][key]==good;payoff_checks+=1
   k=(family,key);exposed_correct[k]=exposed_correct.get(k,0)+good
assert payoff_checks==5632 and len(pairs)==32 and all(sorted(x)==[-1,1] for x in pairs.values())
ev=result['evaluation']
for rep,r in ev['train'].items():
 for method,v in r['groups']['all_train']['methods'].items():assert train_correct[rep+'_'+method]==v['correct']
for family,r in ev['exposed64'].items():
 for key,v in r['methods'].items():assert exposed_correct[(family,key)]==v['correct']
primary={family:{key:value for (fam,key),value in exposed_correct.items() if fam==family and key.endswith('::ORIGINAL_JOINT')} for family in ev['exposed64']}
public={'schema':'hepta.fixed-field-consumer.byte-custody-summary.v1','byte_custody_pass':True,
 'original_job':s['job_id'],'original_result':owner['physical']['result'],'original_output_files':24,'original_output_bytes':2032198,
 'external_observation':{k:s[k] for k in ('state','exit_code','output_complete','output_durable','terminal_publication_confirmed','timed_out','automatic_retry')},
 'owner_observation':{'direct_child_reaped':True,'worker_submissions':owner['physical']['worker_submissions'],'worker_returncode':0,'elapsed_before_terminal_write':owner['elapsed_before_terminal_write']},
 'source_tree':'6b858c1481cd27520bc3060c6df3aa58f72cc387','source_freeze':result['bindings']['source_freeze'],
 'producer_reported_counts':result['counters'],'saved_integer_checks':{'payoffs':payoff_checks,'train_method_totals':len(train_correct),'exposed_method_family_totals':len(exposed_correct),'seed_pairs':len(pairs),'dependent_flows':64},
 'checked_primary_correct':primary,'checked_train_correct':train_correct,
 'scope':{'new_C_score_calls':0,'new_model_calls':0,'new_RNG_calls':0,'new_H_processes':0,'new_scientific_runs':0,'score_recalculation':False,'fresh_holdout':False,'production_adoption':False},
 'interpretation':'Saved terminal-Z classifications only. Scores are not calibrated probabilities; no Brier/NLL, ACT, financial-payoff or NDU claim.',
 'custody_limits':'Includes original ENV metadata, not runtime binaries. The frozen science sources remain in cited Git tree. Prior standalone admission Library save remains uncertain and was not retried.',
 'history':'Workspace ENOSPC produced one unexecuted truncated packer; reconnect lost only temporary copies. Complete outputs persisted; ENV recovered from the existing local original admission archive. No remote blocks or science repeated.'}
put(OUT/'PUBLIC_SUMMARY.json',encode(public));items['custody/PUBLIC_SUMMARY.json']=encode(public)
index={'schema':'hepta.fixed-field-consumer.complete-custody-index.v1','source_originals':sources,'original_output_count':24,'original_output_bytes':2032198,'new_scientific_calls':0,'all_members':[{'path':k,'bytes':len(b),'sha256':sha(b)} for k,b in sorted(items.items())]}
ib=encode(index);put(OUT/'CUSTODY_INDEX.private.json',ib);items['custody/CUSTODY_INDEX.private.json']=ib
for member,b in items.items():put(OUT/'snapshot'/member,b)
archive=OUT/'Fixed_Field_Consumer_Complete_Actual_v1.private.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for member,b in sorted(items.items()):
  zi=zipfile.ZipInfo(member,(1980,1,1,0,0,0));zi.create_system=3;zi.external_attr=(stat.S_IFREG|0o600)<<16;zi.compress_type=zipfile.ZIP_DEFLATED;z.writestr(zi,b)
fd=os.open(archive,os.O_RDONLY);os.fsync(fd);os.close(fd)
with zipfile.ZipFile(archive,'r') as z:
 assert z.testzip() is None and set(z.namelist())==set(items)
 for member,b in items.items():assert z.read(member)==b
for d in sources:
 b=stable(Path(d['source_path']));assert len(b)==d['bytes'] and sha(b)==d['sha256']
ab=stable(archive);receipt={'schema':'hepta.fixed-field-consumer.complete-custody-terminal.v1','status':'completed','archive':{'path':str(archive),'bytes':len(ab),'sha256':sha(ab)},'zip_members':len(items),'source_files':len(sources),'original_output_files':24,'original_output_bytes':2032198,'all_source_bytes_after_equal':True,'all_zip_crc_and_bytes_equal':True,'custody_index':{'bytes':len(ib),'sha256':sha(ib)},'new_scientific_calls':0,'library_save_still_required':True}
put(OUT/'CUSTODY_TERMINAL.json',encode(receipt));print(json.dumps(receipt,sort_keys=True))
