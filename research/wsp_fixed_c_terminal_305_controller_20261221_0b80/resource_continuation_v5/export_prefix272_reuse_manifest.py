"""Only hash already verified 272-world prefix; no model, candidate JSON, or law decode."""
import hashlib,io,json,os,resource,stat,time,zipfile
from pathlib import Path
OLD=Path('/home/qian-qi/wsp0b80-fixedc305-official-dispatch-v3-20261221')
V4=Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v4-20261221')
OUT=Path('/home/qian-qi/wsp0b80-fixedc305-reuse-manifest-v5')
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def read(p,cap):
 s=p.lstat()
 if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>cap:raise ValueError('file')
 b=p.read_bytes();t=p.lstat();fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_nlink')
 if len(b)!=s.st_size or any(getattr(s,k)!=getattr(t,k) for k in fields):raise ValueError('changed file')
 return b
def main():
 start,cpu=time.monotonic(),time.process_time();os.umask(0o077)
 for k,v in [(resource.RLIMIT_CPU,(30,31)),(resource.RLIMIT_AS,(256<<20,256<<20)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_CORE,(0,0))]:resource.setrlimit(k,v)
 os.nice(15);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});OUT.mkdir(mode=0o700)
 retirement=read(V4/'control/construct_17/INSPECT_003.stdout',65536)
 if pin(retirement)['sha256']!='148f58a1e3266c9f50e824a4992fda338df28d4b5b6b6f614b7ef92207aec49f':raise ValueError('exact c17 retirement')
 record=json.loads(retirement)['result'];obs=record['receipts']['provision_observation']
 if record['state']!='REJECTED' or record['request_id']!='wsp0b80-fixedc-305-r4-c17' or obs['phase']!='allocation_absent' or obs['runtime_submit_attempts']!=1 or obs['kernel_submit_attempts']!=0 or not obs['allocation_reconciliation']['original_request_must_not_be_replayed']:raise ValueError('original retired allocation')
 if (V4/'global_seal').exists() or any((V4/'control'/f'construct_{i:02d}').exists() for i in (18,19)):raise ValueError('sequence boundary')
 rows=[]
 for i in range(17):
  if time.monotonic()-start>35:raise ValueError('time cap')
  root=OLD if i<10 else V4;d=root/'control'/f'construct_{i:02d}'
  vr=read(d/'VERIFIED.json',65536);v=json.loads(vr);expected=f'wsp0b80-fixedc-305-'+('v2' if i<10 else 'r4')+f'-c{i:02d}'
  if v['batch_index']!=i or v['cases']!=16 or v['request_id']!=expected or v['all_required_original_seal_checks_passed'] is not True or v['own_runtime_released'] is not True:raise ValueError('original prefix axis')
  ir=read(d/'formal_receipts/ITEM.json',65536);item=json.loads(ir)
  if item['batch_index']!=i or item['request_id']!=expected or len(item['files'])!=9:raise ValueError('nine-role identity')
  raw_roles={}
  for k,r in item['files'].items():
   b=read(Path(r['path']),7<<19)
   if pin(b)!={j:r[j] for j in ('bytes','sha256')}:raise ValueError('actual receipt byte identity')
   raw_roles[k]=b
  if {k:pin(b) for k,b in raw_roles.items()}!=v['binding']['raw_receipt_pins']:raise ValueError('verified nine-role pins')
  raw=raw_roles['result'];r=item['files']['result']
  if pin(raw)!=v['artifact']:raise ValueError('result identity')
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   infos=z.infolist()
   if len(infos)>64 or len(infos)!=len(set(z.namelist())):raise ValueError('member cap')
   members=[]
   for f in infos:
    if f.compress_type!=zipfile.ZIP_STORED or f.file_size>7<<19 or f.is_dir() or f.flag_bits&1:raise ValueError('stored member')
    members.append(dict(name=f.filename,**pin(z.read(f))))
  rows.append(dict(batch_index=i,verified=pin(vr),verified_path=str(d/'VERIFIED.json'),receipt_item=pin(ir),receipt_item_path=str(d/'formal_receipts/ITEM.json'),artifact=pin(raw),artifact_path=r['path'],members=members,raw_formal_receipts=v['binding']['raw_receipt_pins'],request_id=expected,job_id=v['binding']['job_id'],cases=v['cases'],original_counts=v['original_counts']))
 result=dict(schema='fixed-c-prefix-reuse-manifest-v1',batches=rows,worlds=272,no_inner_candidate_decoding=True,Actor=0,LP=0,DP=0,c17_retirement=pin(retirement),cpu_seconds_before_write=time.process_time()-cpu,wall_seconds_before_write=time.monotonic()-start)
 b=jb(result);p=OUT/'PREFIX272_REUSE_MANIFEST.json'
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 print(json.dumps(dict(path=str(p),**pin(b))))
if __name__=='__main__':main()
