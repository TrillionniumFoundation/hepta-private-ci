"""Read only pre-existing source/manifest metadata; never open scientific payloads."""
from pathlib import Path
import hashlib,json,os,resource,time
root=Path('/home/qian-qi/wsp0b80-ownc-head196-continuation-v3')
spec=[('INPUT_MANIFEST.json',2220166,'9befdfc51df8ad9ddd74362041a842a6cb052589bd3742e742c4511d29da1368'),('EVALUATION_DECLARED_INPUTS.json',1443187,'d91124774eaf4749953d270de64bc32171d7d82c523bfc05d8ff39ebf2f4192a'),('fit/OUTPUT_MANIFEST.json',126598,'e1bf1cbdc7c7bab65d96dca98624d711ffad0d3d7ca1f7be088d110064a6797e')]
resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
t=time.monotonic();c=time.process_time();objects=[]
for name,size,sha in spec:
 b=(root/name).read_bytes();assert len(b)==size and hashlib.sha256(b).hexdigest()==sha
 objects.append(json.loads(b))
m,e,f=objects
result={'scope':'metadata only; no payload reads','pins':spec,'manifest_keys':list(m),'case0':m.get('cases',[None])[0],'manifest_noncase_types':{k:type(v).__name__ for k,v in m.items() if k!='cases'},'evaluation_case0':e['cases'][0],'fit_manifest_type':type(f).__name__,'fit_manifest_first':f[0] if isinstance(f,list) else list(f.items())[:1],'fit_selected_entries':[v for v in f if any(x in v['name'] for x in ('THETA0','THETA.f64le','SEALED_PARAMETERS','EFFECTIVE_DELTA','PARENT_HEAD196'))][:25],'CPU_seconds':time.process_time()-c,'wall_seconds':time.monotonic()-t,'Actor':0,'DP':0,'numeric_payloads':0}
b=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode();assert len(b)<=16384
print(b.decode(),end='',flush=True)
