"""Resource-partitioned controller; two gated children, sequential science."""
from pathlib import Path
import json,os,resource,signal,subprocess,sys,time,traceback
from event_io import need,pin,read,json_read,jb
from bounded_io import Writer

def total_cpu():
 usage=resource.getrusage(resource.RUSAGE_CHILDREN)
 return time.process_time()+usage.ru_utime+usage.ru_stime

def output_bytes(root):
 lock=root/'EXECUTE_ONCE.lock'
 return (lock.stat().st_size if lock.exists() else 0)+sum(f.stat().st_size for name in ('actor','comparison','execution') for f in (root/name).rglob('*') if f.is_file())

def child_limits():
 resource.setrlimit(resource.RLIMIT_CPU,(240,250))
 resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
 resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
 signal.signal(signal.SIGXCPU,signal.SIG_DFL)
 signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGXCPU})

def main(root,protocol_sha):
 entered=time.monotonic();root=Path(root).resolve();raw=read(root/'PROTOCOL.json');p=json.loads(raw)
 need(pin(raw)['sha256']==protocol_sha,'reviewed protocol')
 need(p['schema']=='hepta.originalast64.protocol.v2' and p['root']==str(root),'fixed root/schema')
 need(p['total_caps']==dict(CPU_seconds=600,wall_seconds=900,memory_bytes=2147483648,output_bytes=268435456),'fixed total budget')
 fd=os.open(root/'EXECUTE_ONCE.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
 os.write(fd,protocol_sha.encode());os.fsync(fd);os.close(fd)
 out=Writer(root/'execution',cap=16777216);out.bytes=len(protocol_sha.encode());children={};stages=[];logs=[]
 result=dict(schema='hepta.originalast64.event-result.v2',completed=False,source_protocol_sha256=protocol_sha,
  stages=stages,no_automatic_retry=True,teacher_maxDP=0,fit=0,new_worlds=0,parameters_created=0,adopt=0,production_NDU_qualified=False,
  hard_CPU_partition_seconds=dict(controller=32,actor=250,comparison=250,nominal_sum=532),
  output_partition_bytes=dict(actor=100663296,comparison=100663296,controller_metadata=16777216,four_process_logs=33554432,nominal_sum=251658240))
 def check():
  need(time.monotonic()-entered<890,'total wall reserve')
  need(output_bytes(root)<=251658240,'allocated output partition ceiling')
 def input_verify():
  for name,identity in p['sources'].items():read(root/name,identity)
  m=json_read(root/'INPUT_MANIFEST.json',p['input_manifest'])
  for name,identity in m['files'].items():read(root/name,identity)
  for name,identity in p['auxiliary_files'].items():read(root/name,identity)
 def wall_alarm(signum,frame):raise TimeoutError('controller wall cap')
 try:
  signal.signal(signal.SIGXCPU,signal.SIG_DFL);signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGXCPU})
  # Before both forks: default-fatal soft30, hard250 inherited by each child.
  resource.setrlimit(resource.RLIMIT_CPU,(30,250))
  resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648));resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
  signal.signal(signal.SIGALRM,wall_alarm);signal.alarm(900)
  need(os.nice(0)>=15,'nice15 or greater');affinity=sorted(os.sched_getaffinity(0));need(affinity,'available CPU')
  os.sched_setaffinity(0,{affinity[0]});input_verify()
  out.json('RUN_START.json',dict(source_protocol_sha256=protocol_sha,python=sys.version,executable=sys.executable,
   affinity=sorted(os.sched_getaffinity(0)),resource_caps=p['total_caps'],old64_reference_payloads_opened=0,
   two_children_precreated_and_stdin_gated=True,scientific_phases_strictly_sequential=True))
  for phase in ('actor','comparison'):
   argv=[sys.executable,'-B',str(root/'child_entry.py'),phase,str(root),protocol_sha]
   with (out.root/(phase+'.stdout')).open('xb') as stdout,(out.root/(phase+'.stderr')).open('xb') as stderr:
    proc=subprocess.Popen(argv,cwd=root,env=os.environ.copy(),stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,preexec_fn=child_limits)
   children[phase]=dict(process=proc,argv=argv,created=time.monotonic())
  resource.setrlimit(resource.RLIMIT_CPU,(30,32))
  need(resource.getrlimit(resource.RLIMIT_CPU)==(30,32),'controller hard32 after both gated children')
  out.json('RESOURCE_PARTITIONS_ACTIVE.json',dict(controller_CPU_limit=list(resource.getrlimit(resource.RLIMIT_CPU)),
   children={name:dict(pid=x['process'].pid,CPU_limit=[240,250],blocked_before_scientific_source=True) for name,x in children.items()},
   CPU_hard_nominal_sum=532,CPU_granularity_reserve_to_600=68,aggregate_reserved_output_bytes=251658240,
   child_log_file_limit_bytes=8388608,controller_metadata_limit_bytes=16777216,
   memory_scope='H MemoryMax 2GiB covers controller plus both child interpreters; phase computation is sequential'))
  for phase in ('actor','comparison'):
   check();entry=children[phase];proc=entry['process'];before=resource.getrusage(resource.RUSAGE_CHILDREN);started=time.monotonic()
   proc.stdin.write((phase+':'+protocol_sha+'\n').encode('ascii'));proc.stdin.flush();proc.stdin.close()
   while proc.poll() is None:
    check();need(time.monotonic()-started<450,'owned active phase wall timeout');time.sleep(.1)
   code=proc.wait();after=resource.getrusage(resource.RUSAGE_CHILDREN)
   record=dict(phase=phase,argv=entry['argv'],exit_code=code,wall_seconds_after_gate=time.monotonic()-started,
    precreated_gate_wait_wall_seconds=started-entry['created'],
    completed_child_CPU_seconds=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime),
    RUSAGE_CHILDREN_cumulative_max_RSS_KiB=after.ru_maxrss,
    RSS_scope='cumulative completed-child peak; not an independent per-stage peak')
   stages.append(record);need(code==0,'stage failed: '+phase)
   stage_result=json_read(root/phase/'RESULT.json');need(stage_result['completed'],'incomplete stage: '+phase)
   seal_name='SEALED_ORIGINAL_ACTORS.json' if phase=='actor' else 'SEALED_QUALIFIED_BASELINES.json'
   seal=json_read(root/phase/seal_name);need(seal['source_protocol_sha256']==protocol_sha,'phase seal identity')
   record['result']=pin(read(root/phase/'RESULT.json'));record['seal']=pin(read(root/phase/seal_name))
   print(json.dumps(record),flush=True)
  input_verify();check();result.update(completed=True,actor_result=stages[0]['result'],
   baseline_result=stages[1]['result'],qualified_baseline_seal=stages[1]['seal'])
 except BaseException as exc:
  result['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
 finally:
  stopped=[]
  for entry in children.values():
   proc=entry['process']
   if proc.stdin is not None and not proc.stdin.closed:proc.stdin.close()
   if proc.poll() is None:
    proc.terminate()
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
    stopped.append(proc.pid)
  result['stopped_only_owned_pids']=stopped
 for path in sorted(out.root.glob('*')):
  if path.suffix in ('.stdout','.stderr'):
   raw=read(path);need(len(raw)<=8388608,'individual child log cap');logs.append(dict(name=path.name,**pin(raw)))
 need(len(logs)<=4 and sum(x['bytes'] for x in logs)<=33554432,'four bounded process logs')
 out.json('PROCESS_LOGS.json',logs)
 result.update(total_CPU_seconds=total_cpu(),wall_seconds=time.monotonic()-entered,
  controller_max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
  completed_children_cumulative_max_RSS_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
  output_bytes_before_final_metadata=output_bytes(root),
  completion_requires_terminal_receipt_post_fsync_stdout_and_durable_exit_zero=True)
 result['resource_qualified']=result['total_CPU_seconds']<=600 and result['wall_seconds']<=900 and result['output_bytes_before_final_metadata']<=251658240
 if not result['resource_qualified']:result['completed']=False
 out.json('EVENT_RESULT.json',result);out.finish()
 before_receipt=output_bytes(root)
 final=dict(total_CPU_seconds=total_cpu(),wall_seconds=time.monotonic()-entered,
  output_bytes_before_this_receipt=before_receipt,terminal_receipt_bytes=0,output_bytes=before_receipt,
  resource_qualified=False,byte_scope='EXECUTE_ONCE.lock and all actor/comparison/execution artifacts including this receipt; H durable metadata separate')
 for _ in range(16):
  final['resource_qualified']=final['total_CPU_seconds']<=600 and final['wall_seconds']<=900 and final['output_bytes']<=251658240
  raw=jb(final);size=len(raw)
  if final['terminal_receipt_bytes']==size and final['output_bytes']==before_receipt+size:break
  final['terminal_receipt_bytes']=size;final['output_bytes']=before_receipt+size
 else:raise ArithmeticError('terminal receipt size fixed point')
 out.save('TERMINAL_RESOURCE_CHECK.json',raw)
 need(output_bytes(root)==final['output_bytes'],'complete artifact bytes including terminal receipt')
 post=dict(completed=result['completed'],resource_qualified=final['resource_qualified'],
  total_CPU_seconds=total_cpu(),wall_seconds=time.monotonic()-entered,output_bytes=output_bytes(root),
  terminal_receipt=pin(raw),scope='post artifact fsync; durable process exit and outer supervisor teardown still required')
 need(post['total_CPU_seconds']<=600 and post['wall_seconds']<=900,'post-fsync resource check')
 print(json.dumps(post),flush=True);signal.alarm(0)
 return 0 if result['completed'] and final['resource_qualified'] else 1

if __name__=='__main__':
 need(len(sys.argv)==3,'ROOT PROTOCOL_SHA required');raise SystemExit(main(sys.argv[1],sys.argv[2]))
