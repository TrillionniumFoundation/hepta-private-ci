"""One metadata completion for an already collected job; no provider/science calls."""
import hashlib,json,os,resource,subprocess,time
from pathlib import Path
ROOT=Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v4-20261221')
C=ROOT/'control/construct_10'
ROUTER=Path('/home/qian-qi/.local/state/hepta-compute/jobs/245cb2f534667457728139a5109e4afa9c0365f612787ddde2c52bb716ee52e5/outputs/router-receipt.json')
os.umask(0o077)
for k,v in [(resource.RLIMIT_CPU,(60,61)),(resource.RLIMIT_AS,(1<<30,1<<30)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_CORE,(0,0))]:resource.setrlimit(k,v)
os.nice(15);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def create(p,b):
 fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_WRONLY,0o600)
 with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def call(name,args):
 create(C/(name+'_START.json'),jb(dict(argv=args,timeout_seconds=30,scientific_or_provider_calls=0)))
 start,cpu=time.monotonic(),time.process_time()
 try:
  r=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30);out,err,rc,returned=r.stdout,r.stderr,r.returncode,True
 except subprocess.TimeoutExpired as e:out,err,rc,returned=e.stdout or b'',e.stderr or b'',None,False
 op=create(C/(name+'.stdout'),out);ep=create(C/(name+'.stderr'),err)
 create(C/(name+'_END.json'),jb(dict(process_returned=returned,exit_code=rc,stdout=op,stderr=ep,complete_stdout_stderr=returned,prefix_only=not returned,wall_seconds=time.monotonic()-start,wrapper_cpu_excluding_subprocess=time.process_time()-cpu,no_retry=True)))
 if not returned or rc!=0:raise RuntimeError(name+' failed or unknown; stop')
for name,expected in [('export_formal_receipts_registered_runner_v1.py','0a7b91580f63f17246211abbf8640c6ed71bf95caf61a0b3e7f1df7ea6255ab4'),('verify_construct_batch.py','9b0cee9062ef1083ce13f23889a5fd850750f443abee47d958d1ac01be95a001'),('RECEIPT_SOURCE_AMENDMENT_V1.json','620d965db8f6d35d4cf8d1bd2322180a339a54aa14b9814f180005026a4f05f5')]:assert pin((ROOT/name).read_bytes())['sha256']==expected
assert not (C/'formal_receipts').exists() and not (C/'VERIFIED.json').exists()
record=json.loads(ROUTER.read_bytes());assert record['request_id']=='wsp0b80-fixedc-305-r4-c10' and record['adapter_job_id']=='71f6ea32-1446-42be-bf11-d8f7c61c02a2' and record['state']=='COLLECTED'
assert record['receipts']['release']['phase']=='released'
call('EXPORT_ADMITTED_V1',['/usr/bin/python3','-I','-S',str(ROOT/'export_formal_receipts_registered_runner_v1.py'),'--task-root',str(ROOT),'--router-receipt',str(ROUTER),'--phase','construct','--index','10'])
call('VERIFY_ADMITTED_V1',['/usr/bin/python3','-I','-S',str(ROOT/'verify_construct_batch.py'),'--task-root',str(ROOT),'--index','10'])
b=(C/'VERIFIED.json').read_bytes();v=json.loads(b);assert v['all_required_original_seal_checks_passed'] and v['own_runtime_released']
result=dict(verified=pin(b),request_id=record['request_id'],adapter_job_id=record['adapter_job_id'],scientific_or_provider_calls=0,original_scientific_job_reused=True,original_failed_export_retained=True,cases=v['cases'],outcomes=v['outcomes'],original_counts=v['original_counts'])
create(C/'RECEIPT_SOURCE_AMENDMENT_COMPLETED.json',jb(result));print(json.dumps(result,sort_keys=True))
