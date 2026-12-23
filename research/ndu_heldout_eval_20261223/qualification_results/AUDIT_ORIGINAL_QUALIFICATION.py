"""Post-result independent original-artifact audit; no qualifier/model import."""
from fractions import Fraction as F
import hashlib,io,json,os,stat,sys,time,traceback,zipfile
from pathlib import Path
BASE=Path('/home/qian-qi/.local/state/hepta-output-portfolio-54bd')
ARCHIVE=BASE/'heldout_eval_stdlib_qualification_first_v1.originals.zip'
OUTPUT=BASE/'heldout_eval_stdlib_independent_audit_first_v1'
OUTER=BASE/'content_pairing_source_drafts_v1/heldout_eval_once_control_v2'
PINS=dict(archive='1558fef79dce0052eef6511f1a2dd212a46c0121c5e3edc33e3492226c340f8a',
 candidate='7de56ac97dd367861ee1477b0433e10d7abd2e954b25c17333423be1d7655aab',
 runtime='8560d4259860911970862e7c71d3d2feb3fcafa49b1e290ad9d9f45e81a55bf7',
 outer='2ce6451687c8dea7a22e2c5383ce288bd7a5b80104cc88e16a9b9e96237c6547',
 controller='67e6ebea2f4b1e11f41e1cd09eb92ff98df684a19ad2623fe970a3511ddbf16e',
 environment='363983cdb8f71767404cfc86a5d59cfaf5dbe9c68dd19ee2c5e0dd01df7b7821')
INPUT_NAMES=('checkpoint-reconstruction.json','head8-head0-span.f32le','head8.layout.json',
 'initial.f32le','initial.layout.json','natural-bank.zip')
POSITIVE=['constant_exact_law','joint_min_before_expectation','empty_text_completion',
 'negative_paired_ce_interval','native_input_zip_format','complete_35_source_readback']
NEGATIVE=[
 ('reject_wrong_mass','Complete exact law mass','heldout_summary.py'),
 ('reject_boolean_count','Exact original count/depth','heldout_summary.py'),
 ('reject_wrong_q32','Original nearest-even Q32','heldout_summary.py'),
 ('reject_wrong_modality_order','Terminal modality order','heldout_summary.py'),
 ('reject_old_training_mode','Exact explicitly versioned fixed-pair eval configuration required','cloud_contract.py'),
 ('reject_extra_configuration','Exact explicitly versioned fixed-pair eval configuration required','cloud_contract.py'),
 ('reject_private_total_over_8MiB','Declared private input namespace/real byte total differs','cloud_contract.py'),
 ('reject_unsorted_private_names','Declared private input namespace/real byte total differs','cloud_contract.py'),
 ('reject_boolean_file_bytes','Exact unique private file descriptors required','cloud_contract.py'),
 ('reject_nonmatching_original_checkpoint','Exact initial/span byte extent','heldout_checkpoints.py'),
 ('reject_preexisting_ML_module','Complete checkpoint reconstruction must precede all ML/dependency imports','heldout_checkpoints.py'),
 ('reject_boolean_native_exit','Bounded terminal identity and stopped group required','artifact_gate.py'),
 ('reject_failed_zero_native_exit','Bounded terminal identity and stopped group required','artifact_gate.py'),
 ('reject_mutated_source_original','Assembled source byte identity differs','source_assembly.py')]
FIELDS=('G','fee','reward','depth','completion','failure','text_invalid','text_empty','text_bytes')
def need(ok,message):
 if not ok:raise ValueError(message)
def ident(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def git(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+bytes([0])+raw).hexdigest()
def dump(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def parse(raw):
 def unique(pairs):
  result={}
  for k,v in pairs:
   need(k not in result,'Duplicate JSON key');result[k]=v
  return result
 return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
def read(path,cap=8<<20):
 path=Path(path);need(path.is_absolute() and path.resolve()==path,'Canonical input')
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,'rb') as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,'Bounded original')
  raw=f.read(cap+1);b=os.fstat(f.fileno())
 fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
 need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k)==getattr(path.lstat(),k) for k in fields),'Changed input')
 return raw
def put(path,raw):
 path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 need(read(path)==raw,'Output readback');return ident(raw)
def rational(v):
 need(type(v) is list and len(v)==2 and all(type(x) is str for x in v),'Rational encoding')
 p,q=map(int,v);need(q>0,'Positive denominator');return F(p,q)
def ef(v):
 need(type(v) is dict and set(v)=={'fraction'},'Fixture Fraction encoding');return rational(v['fraction'])
def eb(v):
 need(type(v) is dict and set(v)=={'bytes','sha256','bytes_hex'},'Fixture bytes encoding')
 raw=bytes.fromhex(v['bytes_hex']);need(ident(raw)=={k:v[k] for k in ('bytes','sha256')},'Fixture byte identity');return raw
def pair(v):return [str(v.numerator),str(v.denominator)]
def rne(v):
 q,r=divmod(v.numerator,v.denominator);return q+int(2*r>v.denominator or (2*r==v.denominator and q%2!=0))
def complete_zip(raw):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  entries=z.infolist();names=[i.filename for i in entries]
  need(len(names)==200 and len(set(names))==200 and z.testzip() is None,'200 original members/CRC')
  need(names==sorted(names),'Original order')
  for i in entries:
   p=Path(i.filename);need(not p.is_absolute() and all(x not in ('','.','..') for x in p.parts),'Safe name')
   need(not i.is_dir() and stat.S_ISREG(i.external_attr>>16) and i.file_size<=16<<20,'Regular bounded member')
  need(sum(i.file_size for i in entries)==1657465,'Exact raw total')
  return {i.filename:z.read(i.filename) for i in entries}
def check_manifest(data,name,prefix=''):
 value=parse(data[name])
 if type(value['files']) is list:
  rows={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in value['files']}
  need(len(rows)==len(value['files']),'Unique child manifest rows')
 else:rows=value['files']
 actual={n[len(prefix):]:ident(b) for n,b in data.items() if n.startswith(prefix) and n!=name}
 need(rows==actual,'Every manifest byte identity/namespace '+name);return len(rows)


def law_check(inp,out,kind):
 payloads=inp['payloads'];leaves=inp['leaves']
 need(len(payloads)==76 and len(leaves)==73,'All fixture emissions/leaves')
 for i,p in enumerate(payloads):
  m=i%4;need(type(p['mode']) is int and p['mode']==m,'Fixture modality')
  qs=([F(0),F(1),F(1),F(1)] if i<4 else [F(1),F(0),F(1),F(1)]) if kind=='min' else [F(1,4),F(1,2),F(3,4),F(1)]
  q=F(0) if kind=='empty' and m==0 else qs[m]
  need(ef(p['quality'])==q and p['decoded']==[True,[],None],'Fixed hand qualities')
  need(eb(p['raw'])==(b'' if kind=='empty' and m==0 else b'x' if m==0 else b'synthetic-opaque'),'Fixed payload bytes')
 sums={k:F(0) for k in FIELDS};modal=[F(0)]*4;completion=[F(0)]*4;depths=[F(0)]*3;atoms=[]
 counts=[8]*64+[56]*8+[64] if kind=='min' else [1]*72+[952]
 for i,(leaf,count) in enumerate(zip(leaves,counts)):
  need(type(leaf['count']) is int and leaf['count']==count and type(leaf['depth']) is int and leaf['depth']==0,'Hand count/depth')
  ids=list(range(4,8)) if kind=='min' and i>=64 else list(range(4))
  need(leaf['payload_ids']==ids,'Fixed terminal indices')
  ps=[payloads[j] for j in ids];qs=[ef(p['quality']) for p in ps];g=sum(qs,F(0))/8+min(qs)/2
  fee=F(5,32);reward=g-fee;quant=rne(reward*(1<<32))
  need(ef(leaf['quality'])==g and ef(leaf['fee'])==fee and ef(leaf['reward'])==reward,'Saved leaf arithmetic')
  need(type(leaf['reward_q32_raw']) is int and leaf['reward_q32_raw']==quant,'Nearest-even Q32')
  done=[bool(eb(p['raw'])) if m==0 else True for m,p in enumerate(ps)]
  vals=dict(G=g,fee=fee,reward=reward,depth=F(0),completion=F(int(all(done))),failure=F(int(not all(done))),
   text_invalid=F(0),text_empty=F(int(not eb(ps[0]['raw']))),text_bytes=F(len(eb(ps[0]['raw']))))
  w=F(count,1024)
  for k in FIELDS:sums[k]+=w*vals[k]
  for m in range(4):modal[m]+=w*qs[m];completion[m]+=w*int(done[m])
  depths[0]+=w;atoms.append(dict(count=count,reward_q32_raw=quant,continuation_f64_bits='0000000000000000'))
 need(sum(counts)==1024,'Exact mass')
 expected=dict(summary=dict(exact_expectations={k:pair(v) for k,v in sums.items()},
  exact_modal_quality=[pair(v) for v in modal],exact_modal_completion=[pair(v) for v in completion],
  exact_depth_mass=[pair(v) for v in depths]),atoms=atoms)
 need(out==expected,'Complete summary and 73 atoms')
 hand={'constant':F(7,16),'min':F(3,8),'empty':F(9,32)}[kind];need(sums['G']==hand,'Independent hand G')
 if kind=='min':need(F(5,8)-hand==F(1,4),'min-before-mean counterexample')
 if kind=='constant':need(sums['reward']==F(9,32),'Independent hand reward')
 return dict(G=pair(hand),reward=pair(sums['reward']),mass=1024,leaves=73,all_summary_fields_equal=True)

def sources(data,control,qualification):
 cm=parse(data['stage/candidate/CANDIDATE_SOURCE_MANIFEST.json'])
 rm=parse(data['stage/runtime/heldout/HELDOUT_SOURCE_MANIFEST.json'])
 need(ident(data['stage/candidate/CANDIDATE_SOURCE_MANIFEST.json'])['sha256']==PINS['candidate'],'Candidate pin')
 need(ident(data['stage/runtime/heldout/HELDOUT_SOURCE_MANIFEST.json'])['sha256']==PINS['runtime'],'Runtime pin')
 need(len(cm['files'])==19 and len(rm['files'])==34,'Source counts')
 groups={'candidate':dict(cm['files']),'runtime':dict(rm['files'])}
 for group,name in (('candidate','CANDIDATE_SOURCE_MANIFEST.json'),('runtime','heldout/HELDOUT_SOURCE_MANIFEST.json')):
  groups[group][name]=ident(data['stage/'+group+'/'+name])
 before=control['source_before'];need(before==control['source_after']==parse(data['INPUT_BEFORE.json']),'56 before/after')
 expected={}
 for group,items in groups.items():
  for n,item in items.items():
   raw=data['stage/'+group+'/'+n];need(ident(raw)==item,'Source '+n)
   need(raw==data['child/evidence/'+group+'_source/'+n],'Complete source duplicate '+n)
   expected[group+'/'+n]=item
 need(data['environment.original.json']==data['child/evidence/environment.original.json'],'Environment duplicate')
 need(ident(data['environment.original.json'])==dict(bytes=732,sha256=PINS['environment']),'Prior metadata identity')
 expected['environment']=ident(data['environment.original.json'])
 need(set(before)==set(expected) and len(expected)==56 and sum(r['bytes'] for r in expected.values())==480583,'56/480583B')
 for n,item in expected.items():need({k:before[n][k] for k in ('bytes','sha256')}==item and type(before[n]['path']) is str,'Input binding')
 need(qualification['source_before']==qualification['source_after']==groups['candidate'],'Child20 before/after')
 return groups,expected

def negatives(data,records,groups):
 baseline=parse(data['child/cases/reject_boolean_native_exit/INPUT.json'])['config']
 original_law=parse(data['child/cases/constant_exact_law/INPUT.json'])
 evidence=[]
 for name,message,module in NEGATIVE:
  r=records[name];e=r['exception'];trace=e['traceback']
  need(r['passed'] is True and e['type']=='ValueError' and e['message']==message,'Exact expected rejection '+name)
  need(type(trace) is str and trace.startswith('Traceback') and trace.strip().splitlines()[-1]=='ValueError: '+message
    and 'qualify_stdlib.py' in trace and module in trace,'Full original traceback '+name)
  prefix='child/cases/'+name+'/'
  if name=='reject_mutated_source_original':
   for n in groups['runtime']:
    changed=data[prefix+'source/'+n];original=data['stage/runtime/'+n]
    need(changed==original+(b'# synthetic source alteration\n' if n=='heldout/heldout_worker.py' else b''),'Only one copied source mutation')
   a=parse(data[prefix+'ALTERATION.json'])
   need(a['member']=='heldout/heldout_worker.py' and a['after']==ident(data[prefix+'source/'+a['member']]) and a['original_runtime_root_untouched'] is True,'Mutation identity')
  else:
   v=parse(data[prefix+'INPUT.json'])
   if name in ('reject_wrong_mass','reject_boolean_count','reject_wrong_q32','reject_wrong_modality_order'):
    expected=json.loads(json.dumps(original_law))
    if name=='reject_wrong_mass':expected['leaves'][-1]['count']-=1
    elif name=='reject_boolean_count':expected['leaves'][0]['count']=True
    elif name=='reject_wrong_q32':expected['leaves'][0]['reward_q32_raw']+=1
    else:expected['payloads'][0]['mode']=1
    need(v==expected,'Only prescribed law mutation '+name)
   if name=='reject_wrong_mass':need(sum(l['count'] for l in v['leaves'])==1023,'Wrong mass fixture')
   elif name=='reject_boolean_count':need(type(v['leaves'][0]['count']) is bool,'Boolean count fixture')
   elif name=='reject_wrong_q32':need(v['leaves'][0]['reward_q32_raw']==rne(ef(v['leaves'][0]['reward'])*(1<<32))+1,'Wrong Q32 fixture')
   elif name=='reject_wrong_modality_order':need(v['payloads'][0]['mode']==1,'Wrong mode fixture')
   elif name=='reject_nonmatching_original_checkpoint':
    need(eb(v['initial'])==b'synthetic-wrong' and eb(v['span'])==b'wrong' and v['real_weights_read'] is False and [eb(x) for x in v['layouts']]==[b'{}',b'{}'],'Synthetic wrong checkpoint')
   elif name=='reject_preexisting_ML_module':
    need(v==dict(synthetic_sys_modules_entry='torch',real_module_imported=False),'Synthetic import guard')
   elif name in ('reject_boolean_native_exit','reject_failed_zero_native_exit'):
    need(v['config']==baseline and v['manifest']=={},'Terminal baseline')
    t=v['terminal'];need(t['cloud_execution_stopped'] is True and t['cloud_process_group_alive'] is False,'Stopped fixture')
    need((type(t['exit_code']) is bool and t['state']=='succeeded') if name=='reject_boolean_native_exit'
      else (type(t['exit_code']) is int and t['exit_code']==0 and t['state']=='failed'),'Exact invalid terminal')
   else:
    expected=json.loads(json.dumps(baseline))
    if name=='reject_old_training_mode':expected['mode']='capability-train'
    elif name=='reject_extra_configuration':expected['training_requested']=True
    elif name=='reject_private_total_over_8MiB':
     for row in expected['private_input_files']:
      if row['name'] in ('initial.f32le','head8-head0-span.f32le'):row['bytes']=4194304
     need(sum(row['bytes'] for row in expected['private_input_files'])>8388608,'Actual fixture exceeds8MiB')
    elif name=='reject_unsorted_private_names':expected['private_input_files'].reverse()
    elif name=='reject_boolean_file_bytes':expected['private_input_files'][0]['bytes']=True
    else:raise ValueError('Unknown negative fixture')
    need(v==expected,'Only prescribed config mutation '+name)
  evidence.append(dict(id=name,message=message,traceback_identity=ident(trace.encode()),original_record=ident(data[prefix+'RESULT.json']),input_originals_retained=True))
 return evidence


def exact_namespace(data,groups):
 expected={'CONTROLLER.original.py','CONTROL_EXECUTION.json','CONTROL_MANIFEST.json','INPUT_BEFORE.json',
 'LAUNCH_INTENT.json','LAUNCH_RETURNED.json','child.stderr.original.txt','child.stdout.original.txt','environment.original.json',
 'child/QUALIFICATION.json','child/ARTIFACT_MANIFEST.json','child/evidence/environment.original.json'}
 for group,rows in groups.items():
  for n in rows:expected.update(('stage/'+group+'/'+n,'child/evidence/'+group+'_source/'+n))
 for name in POSITIVE+ [r[0] for r in NEGATIVE]:
  prefix='child/cases/'+name+'/'
  expected.add(prefix+'RESULT.json')
  if name in POSITIVE[:4]:expected.update((prefix+'INPUT.json',prefix+'OUTPUT.json'))
  elif name=='native_input_zip_format':expected.add(prefix+'NATIVE_FORMAT_FIXTURE.zip')
  elif name=='reject_mutated_source_original':
   expected.add(prefix+'ALTERATION.json');expected.update(prefix+'source/'+n for n in groups['runtime'])
  elif name.startswith('reject_'):expected.add(prefix+'INPUT.json')
 need(len(expected)==200 and expected==set(data),'Independently constructed full 200-file namespace')
 return dict(members=len(expected),child_members=sum(n.startswith('child/') for n in expected),no_extra_files=True)

def positive_checks(data,records,groups):
 result={}
 for name,kind in zip(POSITIVE[:3],('constant','min','empty')):
  prefix='child/cases/'+name+'/'
  result[name]=law_check(parse(data[prefix+'INPUT.json']),parse(data[prefix+'OUTPUT.json']),kind)
  need(records[name]['observation']==dict(G={'fraction':result[name]['G']}),'Recorded positive observation')
 prefix='child/cases/negative_paired_ce_interval/'
 v=parse(data[prefix+'INPUT.json']);o=parse(data[prefix+'OUTPUT.json'])
 def endpoint(s):return F(int(s['numerator']),int(s['denominator']))
 first=[endpoint(v['initial']['ce_interval'][k]) for k in ('lower','upper')]
 second=[endpoint(v['head8']['ce_interval'][k]) for k in ('lower','upper')]
 need(first==[F(1,4),F(1,3)] and second==[F(-1,2),F(-2,5)],'Fixed CE endpoints')
 lo,hi=second[0]-first[1],second[1]-first[0];eps=F(1,1<<32)
 expected=dict(quantization_expansion_each_side='1/4294967296',quantized_interval=[pair(lo),pair(hi)],
  statistical_confidence_interval=False,unquantized_interval=[pair(lo-eps),pair(hi+eps)])
 need(o==expected==records['negative_paired_ce_interval']['observation'],'All exact negative CE fields')
 result['negative_paired_ce_interval']=expected
 raw=data['child/cases/native_input_zip_format/NATIVE_FORMAT_FIXTURE.zip']
 need(ident(raw)==dict(bytes=998,sha256='490526b179abb0ced0307e999c37c59e8167e478d937fab298f00a4e953bb2d3'),'Fixture ZIP pin')
 contents={'manifest.json':b'{"synthetic":true}\n',**{n:(n+' fixture').encode() for n in INPUT_NAMES}}
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  need(z.namelist()==list(contents) and z.testzip() is None,'Seven synthetic native ZIP members/CRC')
  for n,b in contents.items():need(z.read(n)==b and z.getinfo(n).compress_type==zipfile.ZIP_STORED,'Native fixture byte identity')
 need(len(raw)-sum(map(len,contents.values()))==sum(76+2*len(n.encode()) for n in contents)+22,'Stored ZIP overhead')
 need(records['native_input_zip_format']['observation']==dict(format_only=True,actual_native_plan_exercised=False,zip_identity=ident(raw)),'Format scope')
 need(records['complete_35_source_readback']['observation']==dict(files=35,sources=groups['runtime']),'All35 source-readback originals')
 result['native_input_zip_format']=dict(**ident(raw),members=7,format_only=True)
 result['complete_35_source_readback']=dict(files=35,all_bytes_hash_checked=True)
 return result

def controller_check(data,c,q,observation,outer_sources,archive_receipt):
 need(c['schema']=='fixed-eval-qualification-once-control-v1' and c['passed'] is True and c['failures']==[],'Original controller completion')
 for name in ('launch_intent','launch_confirmed','child_writers_confirmed_stopped'):need(c[name] is True,'Controller '+name)
 for name in ('ML_or_eval_executed','actual_eval_CLI_qualified','automatic_retry'):need(c[name] is False,'Controller scope')
 need(type(c['child_exit']) is int and c['child_exit']==0 and c['cleanup']=={},'One child original exit/cleanup')
 need(c['requested_child_seconds']==120 and c['cleanup_seconds']==10,'Frozen time budget')
 need(0<c['child_seconds']<=120 and c['control_before_pack_seconds']>=c['child_seconds'],'Observed timing')
 need(c['child_qualification']==dict(case_count=20,completed=True,expected_rejections=14,passed=True),'Original child gate')
 launch=parse(data['LAUNCH_INTENT.json']);returned=parse(data['LAUNCH_RETURNED.json'])
 need(launch['argv']==c['argv'] and launch['single_execution'] is True and launch['timeout_seconds']==120 and launch['automatic_retry'] is False,'Original launch intent')
 need(returned['pid']==c['child_pid'] and returned['created_session'] is True,'Original launch returned')
 root=str(BASE/'heldout_eval_stdlib_qualification_first_v1')
 expected=[c['argv'][0],'-I','-B',root+'/stage/candidate/qualify_stdlib.py',
 '--candidate-manifest',root+'/stage/candidate/CANDIDATE_SOURCE_MANIFEST.json','--candidate-manifest-sha256',PINS['candidate'],
 '--runtime-root',root+'/stage/runtime','--environment',root+'/environment.original.json','--output',root+'/child']
 need(c['argv']==expected and Path(expected[0]).is_absolute(),'Frozen isolated child argv')
 child_stdout=parse(data['child.stdout.original.txt'])
 need(child_stdout==dict(passed=True,case_count=20,expected_rejections=14,ML_imported=False,actual_eval_CLI_qualified=False)
  and data['child.stderr.original.txt']==b'','Complete original child stdout/stderr')
 status=parse(observation['native_status_text']);logs=parse(observation['native_read_text'])
 need(status['job_id']==logs['job_id']=='1a2a47c1054-d253-15699' and status['state']=='succeeded'
  and type(status['exit_code']) is int and status['exit_code']==0,'Actual native original terminal')
 for name in ('output_complete','output_durable','terminal_publication_confirmed'):need(status[name] is True,'Original native '+name)
 for name in ('automatic_retry','cancelled','timed_out'):need(status[name] is False,'Original native '+name)
 for stream,size in (('stdout',503),('stderr',0)):
  need(status['log_bytes'][stream]==dict(seen=size,stored=size) and status['log_synced'][stream] is True
    and status['log_truncated'][stream] is False and status['log_errors'][stream] is None,'Original native log completeness')
  r=logs[stream];raw=bytes.fromhex(r['bytes_hex'])
  need(len(raw)==size and r['offset']==0 and r['next_offset']==size and r['size']==size
    and r['eof'] is True and r['text'].encode()==raw,'Full exact native stream')
  put(OUTPUT/('original_native/'+stream+'.original.txt'),raw)
 outer=parse(bytes.fromhex(logs['stdout']['bytes_hex']))
 need(outer['archive']==archive_receipt and outer['passed'] is True and outer['archive_receipt_completed'] is True
   and outer['child_exit']==0 and outer['child_writers_confirmed_stopped'] is True
   and outer['failure_count']==0 and outer['actual_eval_CLI_qualified'] is False and outer['automatic_retry'] is False,'Native stdout/receipt final gate')
 need(archive_receipt['child_exit']==0 and archive_receipt['control_passed'] is True
  and archive_receipt['every_member_SHA_CRC_namespace_checked'] is True and archive_receipt['original_directory_retained'] is True
  and archive_receipt['members']==200 and archive_receipt['raw_bytes']==1657465,'External archive receipt')
 need({k:archive_receipt[k] for k in ('bytes','sha256')}==dict(bytes=514238,sha256=PINS['archive']),'Receipt original byte identity')
 return dict(native_job_id=status['job_id'],actual_native_exit=0,child_exit=0,
  original_request_key_from_parent_and_operator='54bd-heldout-eval-stdlib-qualification-first-v1',
  status_API_does_not_independently_echo_request_key=True,child_seconds=c['child_seconds'],
  control_before_pack_seconds=c['control_before_pack_seconds'],pack_seconds=archive_receipt['packing_seconds'],
  requested_child_seconds=120,cleanup_seconds=10,original_controller_python=c['python'],
  actual_eval_CLI_qualified=False,ML_or_model_executed=False,prior_environment_metadata_imported_or_requalified=False)


def pack_originals():
 files={}
 for path in sorted(OUTPUT.rglob('*')):
  if path.is_dir():continue
  raw=read(path);files[path.relative_to(OUTPUT).as_posix()]={**ident(raw),'git_blob_sha1':git(raw)}
 need(len(files)<256 and sum(r['bytes'] for r in files.values())<16<<20,'Audit package bounded')
 put(OUTPUT/'ARTIFACT_MANIFEST.json',dump(dict(schema='independent-original-audit-files-v1',files=files,
  exact_namespace_excludes_only_this_manifest=True)))
 final={p.relative_to(OUTPUT).as_posix():read(p) for p in sorted(OUTPUT.rglob('*')) if p.is_file()}
 target=OUTPUT.with_name(OUTPUT.name+'.originals.zip')
 fd=os.open(target,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'w+b') as f:
  with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   for n,b in final.items():
    info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.create_system=3
    info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
  f.flush();os.fsync(f.fileno())
 with zipfile.ZipFile(target) as z:
  need(z.namelist()==list(final) and z.testzip() is None,'Audit archive exact namespace/CRC')
  for n,b in final.items():need(z.read(n)==b==read(OUTPUT/n),'Audit archive full original readback')
 raw=read(target)
 receipt=dict(schema='independent-original-audit-package-v1',**ident(raw),git_blob_sha1=git(raw),
  members=len(final),raw_bytes=sum(map(len,final.values())),all_member_CRC_SHA_namespace_checked=True,
  files={n:{**ident(b),'git_blob_sha1':git(b)} for n,b in final.items()})
 put(target.with_name(target.name+'.receipt.json'),dump(receipt))
 return receipt

def main():
 os.umask(0o077);started=time.monotonic()
 need(not OUTPUT.exists() and not OUTPUT.is_symlink(),'Create-only first independent audit')
 OUTPUT.mkdir(mode=0o700)
 report=dict(schema='heldout-stdlib-qualification-independent-original-audit-v1',passed=False,
  posthoc_checker_authored_after_original_result=True,qualifier_or_model_or_candidate_executed=False,
  frozen_scientific_sources_imported=False,actual_eval_CLI_integration_qualified=False,
  failures=[],pins=PINS)
 before={};originals={}
 def save_input(path,destination):
  raw=read(path);before[str(path)]=ident(raw);originals[str(path)]=raw;put(OUTPUT/destination,raw);return raw
 try:
  observation_raw=sys.stdin.buffer.read(1<<20)
  observation=parse(observation_raw)
  put(OUTPUT/'OPERATOR_OBSERVATION_INPUT.private.json',observation_raw)
  for i,row in enumerate(observation['raw_tool_responses']):
   put(OUTPUT/f'original_tools/{i:02d}.envelope_rendering.json',row['rendering'].encode())
   for j,s in enumerate(row['text_blocks']):put(OUTPUT/f'original_tools/{i:02d}.{j:02d}.tool_text.original.txt',s.encode())
  script=save_input(Path(__file__).resolve(),'AUDITOR_SOURCE.original.py')
  need(ident(script)==observation['audit_source'],'Externally readback source binding')
  import ast
  ast.parse(script)
  raw=save_input(ARCHIVE,'ORIGINAL_QUALIFICATION.zip')
  need(ident(raw)==dict(bytes=514238,sha256=PINS['archive']),'Pinned complete original archive')
  receipt_raw=save_input(ARCHIVE.with_name(ARCHIVE.name+'.receipt.json'),'ORIGINAL_ARCHIVE_RECEIPT.json')
  need(ident(receipt_raw)['sha256']=='149a6dccc098ae95b734ebb4e5047a04d69f4e236a7065eedaef6b5be772c65f','Original receipt external pin')
  receipt=parse(receipt_raw)
  outer={}
  for n in ('SOURCE_MANIFEST.json','run_stdlib_qualification_once.py','CONTROL_PROTOCOL.json','OPERATOR_ARGV.private.json'):
   outer[n]=save_input(OUTER/n,'outer_source_originals/'+n)
  need(ident(outer['SOURCE_MANIFEST.json'])['sha256']==PINS['outer'],'Frozen controller manifest')
  om=parse(outer['SOURCE_MANIFEST.json']);need(set(om['files'])==set(outer)-{'SOURCE_MANIFEST.json'},'Complete three-source controller')
  for n,v in om['files'].items():need(ident(outer[n])==v,'Controller source '+n)
  need(ident(outer['run_stdlib_qualification_once.py'])['sha256']==PINS['controller'],'Frozen controller source')
  protocol=parse(outer['CONTROL_PROTOCOL.json']);operator=parse(outer['OPERATOR_ARGV.private.json'])
  need(protocol['candidate_source_manifest_sha256']==PINS['candidate'] and protocol['runtime_source_manifest_sha256']==PINS['runtime']
   and protocol['case_count']==20 and protocol['expected_rejections']==14,'Controller prospective source/count bindings')
  need(operator['idempotency_key']=='54bd-heldout-eval-stdlib-qualification-first-v1'
   and operator['args'][:3]==['-I','-B',str(OUTER/'run_stdlib_qualification_once.py')]
   and operator['timeout_seconds']==180 and operator['cpu_quota_percent']==100
   and operator['memory_max_bytes']==536870912 and operator['nice']==15,'Exact prospective native contract')
  data=complete_zip(raw)
  need(data['CONTROLLER.original.py']==outer['run_stdlib_qualification_once.py'],'Original executed controller byte identity')
  for n,b in data.items():
   if n.endswith('.py'):ast.parse(b,filename=n)
  report['manifest_rows']=dict(outer=check_manifest(data,'CONTROL_MANIFEST.json'),
   child=check_manifest(data,'child/ARTIFACT_MANIFEST.json','child/'))
  put(OUTPUT/'EVERY_ORIGINAL_MEMBER.json',dump({n:{**ident(b),'git_blob_sha1':git(b)} for n,b in data.items()}))
  c=parse(data['CONTROL_EXECUTION.json']);q=parse(data['child/QUALIFICATION.json'])
  need(q['schema']=='fixed-pair-eval-stdlib-qualification-v1' and q['completed'] is True and q['passed'] is True
   and q['completed_case_count']==20 and q['expected_rejections']==14 and q['failures']==[],'Original20 completion')
  for n in ('ML_imported','actual_eval_CLI_qualified','actual_native_profile_exercised',
   'actual_successful_collection_gate_qualified','real_checkpoint_or_media_read','real_checkpoint_reconstruction_qualified'):
   need(q[n] is False,'Original explicit scope '+n)
  need(q['model_forward_calls']==0 and q['candidate_source_manifest_sha256']==PINS['candidate']
   and q['runtime_source_manifest_sha256']==PINS['runtime'],'Source and no-model binding')
  groups,expected_sources=sources(data,c,q)
  report['namespace']=exact_namespace(data,groups)
  source_paths={}
  for key,item in c['source_before'].items():
   path=Path(item['path'])
   base=BASE/'content_pairing_source_drafts_v1'
   if key=='environment':expected_path=base/'heldout_environment_metadata_v1/QUALIFIED_ENVIRONMENT_FROM_ENTRY.private.json'
   else:
    group,name=key.split('/',1)
    folder='heldout_fixed_pair_candidate_v2' if group=='candidate' else 'heldout_fixed_pair_runtime_sources_v2/source'
    expected_path=base/folder/name
   need(path==expected_path,'Canonical fixed source input location')
   source_raw=read(path);need(ident(source_raw)==expected_sources[key],'Current original source readback')
   before[str(path)]=ident(source_raw);source_paths[key]=dict(path=str(path),**ident(source_raw))
  put(OUTPUT/'56_SOURCE_ORIGINALS_READBACK.private.json',dump(source_paths))
  fixed=POSITIVE+[r[0] for r in NEGATIVE]
  synthetic=parse(data['stage/candidate/SYNTHETIC_PROTOCOL.json'])
  need(synthetic['ordered_case_ids']==fixed and synthetic['expected_rejection_ids']==fixed[6:],'Frozen case and rejection order')
  need([r['id'] for r in q['cases']]==fixed,'All original twenty records')
  records={r['id']:r for r in q['cases']}
  for name,r in records.items():
   need(r==parse(data['child/cases/'+name+'/RESULT.json']) and r['passed'] is True,'Complete recorded case '+name)
   need((r['expected_rejection'] is None)==(name in POSITIVE),'Case rejection classification')
  report['positive_cases']=positive_checks(data,records,groups)
  report['expected_rejections']=negatives(data,records,groups)
  report['termination']=controller_check(data,c,q,observation,outer,receipt)
  report['source_identity']=dict(files=56,raw_bytes=480583,original_before_after_identical=True,
   current_all_original_source_bytes_match=True,candidate_files=20,runtime_files=35,environment_metadata_files=1)
  report['case_count']=20;report['expected_rejection_count']=14
  report['original_namespace']=dict(**ident(raw),members=200,raw_bytes=1657465)
  report['passed']=True
 except BaseException as exc:
  rendered=''.join(traceback.TracebackException.from_exception(exc,capture_locals=False).format(chain=True))
  report['failures'].append(dict(type=type(exc).__name__,message=str(exc),traceback=rendered))
  sys.stderr.write(rendered);sys.stderr.flush()
 finally:
  after={}
  for name,item in before.items():
   try:after[name]=ident(read(Path(name)));need(after[name]==item,'Input changed during independent audit '+name)
   except BaseException as exc:
    report['failures'].append(dict(stage='input-after',path=name,type=type(exc).__name__,message=str(exc),
     traceback=''.join(traceback.TracebackException.from_exception(exc,capture_locals=False).format(chain=True))))
  report['passed']=report['passed'] and not report['failures']
  report['input_before']=before;report['input_after']=after
  report['wall_seconds']=time.monotonic()-started
  put(OUTPUT/'AUDIT_RESULT.private.json',dump(report))
  public={k:report[k] for k in ('schema','passed','posthoc_checker_authored_after_original_result',
   'qualifier_or_model_or_candidate_executed','frozen_scientific_sources_imported','actual_eval_CLI_integration_qualified','pins','wall_seconds')}
  for k in ('manifest_rows','namespace','positive_cases','source_identity','case_count','expected_rejection_count','original_namespace'):
   if k in report:public[k]=report[k]
  public['rejection_ids']=[r['id'] for r in report.get('expected_rejections',[])]
  public['input_identity_unchanged']=report['input_before']==report['input_after']
  public['failure_count']=len(report['failures'])
  if 'termination' in report:
   public['termination']={k:v for k,v in report['termination'].items() if k not in ('native_job_id','original_request_key_from_parent_and_operator')}
  put(OUTPUT/'PUBLIC_SUMMARY_CANDIDATE.json',dump(public))
 try:
  packed=pack_originals()
 except BaseException as exc:
  text=''.join(traceback.TracebackException.from_exception(exc,capture_locals=False).format(chain=True))
  sys.stderr.write(text);sys.stderr.flush()
  put(OUTPUT/'PACK_FAILURE.original.txt',text.encode())
  print(json.dumps(dict(passed=False,archive_completed=False,original_prefix_retained=True),sort_keys=True));return 1
 print(json.dumps(dict(passed=report['passed'],archive={k:v for k,v in packed.items() if k!='files'},original_prefix_retained=True,
  no_qualification_or_model_rerun=True),sort_keys=True));return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
