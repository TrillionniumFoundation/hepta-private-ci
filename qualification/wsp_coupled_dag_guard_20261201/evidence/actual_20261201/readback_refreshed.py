import time
START, CPU = time.monotonic(), time.process_time()
import base64, hashlib, io, json, os, re, resource, signal, sys, traceback, urllib.request, zipfile, shutil
from pathlib import Path
ROOT=Path('/workspace/scratch/4cbd279448f3/wsp_literature/coupled_guard_readback_20261201_v1/actual_v2')
if shutil.disk_usage(ROOT.parent).free < 64<<20: raise OSError('64-MiB independent readback free-space gate')
ROOT.mkdir(mode=0o700)
CFG=json.loads(sys.stdin.read())
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
def deadline(a,b): raise TimeoutError('independent public byte readback 45 wall seconds')
signal.signal(signal.SIGALRM,deadline);signal.alarm(45)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(name,b):
 p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:
  if f.write(b)!=len(b):raise OSError('short byte retention')
  f.flush();os.fsync(f.fileno())
 return pin(b)
def require(ok,msg):
 if not ok:raise ValueError(msg)
def admitted_zip(b,maxbytes):
 z=zipfile.ZipFile(io.BytesIO(b))
 info=z.infolist();names=[i.filename for i in info]
 require(len(names)<=330 and len(names)==len(set(names)),'unique bounded ZIP count')
 require(sum(i.file_size for i in info)<=maxbytes,'uncompressed ZIP sum')
 require(all(not i.is_dir() and not i.filename.startswith('/') and '..' not in Path(i.filename).parts and '\\' not in i.filename for i in info),'flat-safe ZIP files')
 require(z.testzip() is None,'complete ZIP CRC')
 return z,names
res={'schema':'hepta-coupled-dag-independent-artifact-readback-v1','status':'FAILED',
 'artifact_id':CFG['artifact']['id'],'original_source_commit':CFG['source_commit'],
 'scientific_reexecutions':0,'Rust_ELF_executions':0,'model_calls':0,'new_guard_calls':0}
error=None
try:
 save('JOB.log',CFG['full_job_log'].encode())
 save('OFFICIAL_JOBS.json',canonical(CFG['official_jobs']))
 save('OFFICIAL_ARTIFACTS.json',canonical(CFG['official_artifacts']))
 expected=CFG['artifact'];data=bytearray()
 with urllib.request.urlopen(CFG['download_url'],timeout=30) as response:
  require(response.status==200,'official supplied artifact HTTP200')
  res['http_content_length']=response.headers.get('Content-Length')
  with (ROOT/'ARTIFACT.zip').open('xb') as f:
   while True:
    block=response.read(min(65536,expected['bytes']+1-len(data)))
    if not block:break
    data.extend(block)
    if f.write(block)!=len(block):raise OSError('short original ZIP write')
    if len(data)>expected['bytes']:raise ValueError('whole artifact upper size')
   f.flush();os.fsync(f.fileno())
 raw=bytes(data);require(pin(raw)=={k:expected[k] for k in ('bytes','sha256')},'official whole artifact bytes/SHA')
 outer,names=admitted_zip(raw,36<<20)
 expected_outer={'OUTPUT/RESULTS.zip','OUTPUT/CI_FINAL.json','CI_OUTER/EXTERNAL_TERMINAL.json',
 'CI_OUTER/PROCESS_RESULT.json','CI_OUTER/STDOUT.log','CI_OUTER/STDERR.log'}
 require(set(names)==expected_outer,'complete six original declared artifact files')
 outer_pins={n:pin(outer.read(n)) for n in names}
 for n in names:save('outer/'+n,outer.read(n))
 final=json.loads(outer.read('OUTPUT/CI_FINAL.json'))
 terminal=json.loads(outer.read('CI_OUTER/EXTERNAL_TERMINAL.json'))
 process=json.loads(outer.read('CI_OUTER/PROCESS_RESULT.json'))
 require(final['qualified'] and final['scientific_status']=='COMPLETE' and final['cleanup_certain'],'inner complete cleaned owner')
 require(terminal['qualified'] and terminal['process']==process,'whole original outer terminal')
 require(process['cleanup_certain'] and process['scientific_cost_complete'] and not process['unexpected_descendants']
     and process['child_exit_code']==0 and not process['timed_out'],'waited external ownership')
 inner_raw=outer.read('OUTPUT/RESULTS.zip');require(pin(inner_raw)==final['archive'],'inner owner archive pin')
 inner,inner_names=admitted_zip(inner_raw,32<<20)
 manifest=json.loads(inner.read('ARTIFACT_MEMBERS.json'))
 require(set(inner_names)==set(manifest)|{'ARTIFACT_MEMBERS.json'},'complete inner manifest coverage')
 for n,p in manifest.items():
  b=inner.read(n);require(pin(b)==p,'whole inner member '+n);save('inner/'+n,b)
 save('inner/ARTIFACT_MEMBERS.json',inner.read('ARTIFACT_MEMBERS.json'))
 require(pin(inner.read('SOURCE/PROTOCOL.json'))==CFG['protocol'],'original frozen protocol')
 for n,p in CFG['sources'].items():require(pin(inner.read('SOURCE/'+n))==p,'eight original operational sources '+n)
 result=json.loads(inner.read('RESULT.json'))
 require(result['status']=='COMPLETE' and result['cleanup_certain'] and result['source_authenticated'],'original CI result')
 require(result['protocol_sha256']==CFG['protocol']['sha256'],'CI protocol identity')
 require([s['name'] for s in result['stages']]==['COMPILER_VERSION','COMPILE','CONTROLS'],'exact one chain')
 for s in result['stages']:
  p=s['process'];require(p['cleanup_certain'] and p['scientific_cost_complete'] and
   p['child_exit_code']==0 and not p['timed_out'] and not p['unexpected_descendants'],'stage terminal '+s['name'])
 require(pin(inner.read('controls'))==result['compiled_binary'],'original compiled test executable pin')
 stdout=inner.read('CONTROLS/STDOUT.log');stderr=inner.read('CONTROLS/STDERR.log')
 require(pin(stdout)==result['control_stdout'] and pin(stderr)==result['control_stderr'],'complete original control streams')
 require(b'test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;' in stdout,'original test harness')
 records=[json.loads(line[len(b'HEPTA_COUPLED_CONTROL '):]) for line in stderr.splitlines() if line.startswith(b'HEPTA_COUPLED_CONTROL ')]
 require(records==result['returned_public_control_records'] and len(records)==3 and all(r['status']=='PASS' for r in records),'all three original control records')
 require(sum(r['coupled_api_attempts'] for r in records)==9 and sum(r['original_guard_calls'] for r in records)==8,'original completed API/guard work counts')
 prefixes=[json.loads(line[len(b'HEPTA_COUPLED_PREFIX '):]) for line in stderr.splitlines() if line.startswith(b'HEPTA_COUPLED_PREFIX ')]
 expected_cases={'strict_cancellation','strictly_negative_child','child_crosses_zero','different_action_no_false_cancellation','missing_physical_shared_transition','budget_after_first_new_row','used_progress_refusal','new_upper_overflow_after_first_new_row','final_return_budget_stop'}
 require(len(prefixes)==9 and {x['case'] for x in prefixes}==expected_cases,'all nine original complete prefix records')
 require(sum(bool(x['progress']['returned_coupled_certificate']) for x in prefixes)==4,'four new completed certificates; other five diagnostic refusals')
 require(all(x['progress']['original_completed'] for x in prefixes),'old completion separately preserved')
 # Bind raw artifact logs to independently returned official job-console transport.
 closed={}
 for line in CFG['full_job_log'].splitlines():
  m=re.match(r'^\d{4}-\d{2}-\d{2}T\S+Z HEPTA_OUTER_CLOSED_LOG (.*)$',line)
  if m:
   x=json.loads(m.group(1));b=base64.b64decode(x['base64'],validate=True)
   require(pin(b)=={k:x[k] for k in ('bytes','sha256')},'whole official console log framing')
   require(x['file'] not in closed,'unique outer console object')
   closed[x['file']]=b
 require(set(closed)=={'STDOUT.log','STDERR.log'},'two complete console-owned streams')
 for n,b in closed.items():require(b==outer.read('CI_OUTER/'+n),'independent official/artifact equality')
 res.update(status='COMPLETE',outer_archive=pin(raw),inner_archive=pin(inner_raw),
  outer_files=outer_pins,inner_files=manifest,outer_member_count=len(names),inner_member_count=len(inner_names),
  all_CRC_SHA_and_declared_source_pins_verified=True,official_console_matches_artifact=True,
  controls=records,original_prefixes=prefixes,all_nine_prefixes_retained=True,original_result=pin(inner.read('RESULT.json')),
  original_costs={'external_terminal':terminal,'inner_final':final,'stages':result['stages']},
  original_test_execution_count=1,original_compile_count=1)
except BaseException as exc:
 error=exc;res['error']={'type':type(exc).__name__,'message':str(exc)}
 # This private failure may contain a temporary transport URL; not public evidence.
 save('PRIVATE_READBACK_TRACEBACK.txt',traceback.format_exc().encode())
finally:
 res['readback_self_cpu_seconds_before_final']=time.process_time()-CPU
 res['readback_wall_seconds_before_final']=time.monotonic()-START
 res['readback_cost_scope']='Download plus independent byte/JSON/CRC/SHA readback; self-only; final receipt and interpreter tail unmeasured; no original mathematical computation repeated.'
 save('READBACK.json',canonical(res))
 signal.alarm(0)
 print(json.dumps({'status':res['status'],'outer':res.get('outer_archive'),'inner':res.get('inner_archive'),
  'members':[res.get('outer_member_count'),res.get('inner_member_count')],
  'readback_cpu':res['readback_self_cpu_seconds_before_final'],'readback_wall':res['readback_wall_seconds_before_final'],
  'error':res.get('error'),'controls':res.get('controls'),
  'external_cost':res.get('original_costs',{}).get('external_terminal'),
  'inner_cost':res.get('original_costs',{}).get('inner_final')},sort_keys=True))
if error is not None:raise SystemExit(1)
