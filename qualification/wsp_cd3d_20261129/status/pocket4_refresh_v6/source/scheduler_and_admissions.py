import os,json,time,stat,hashlib,resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
resource.setrlimit(resource.RLIMIT_AS,(64*1024*1024,64*1024*1024))
signal.alarm(5)
r='/home/alex/.local/state/heptatrader/neuron-learning/'
files=[('control_status',r+'laya-resident-reset-1791349390533/control/status.json'),('trainer_admission',r+'resident-resource-guard-20261008/trainer-admission.json'),('evaluator_admission',r+'resident-resource-guard-20261008/evaluator-admission.json'),('trainer_forward',r+'resident-resource-guard-20261008/trainer-forward-admission.json')]
def safe(v):
 if isinstance(v,dict):return {k:('[REDACTED]' if any(s in k.lower() for s in ('password','secret','credential','authorization','cookie','api_key','private_key')) else safe(x)) for k,x in v.items()}
 if isinstance(v,list):return [safe(x) for x in v]
 return v
rows=[]
for role,p in files:
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);s0=os.fstat(fd)
 assert stat.S_ISREG(s0.st_mode) and s0.st_size<=65536
 b=b''
 while len(b)<s0.st_size:
  q=os.read(fd,s0.st_size-len(b));assert q;b+=q
 s1=os.fstat(fd);os.close(fd)
 assert (s0.st_ino,s0.st_size,s0.st_mtime_ns)==(s1.st_ino,s1.st_size,s1.st_mtime_ns)
 rows.append({'role':role,'path':p,'observed_unix_ms':time.time_ns()//1000000,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'mtime_ns':s1.st_mtime_ns,'json':safe(json.loads(b))})
print(json.dumps({'schema':'hepta.pocket4.current-scheduler-and-admission-observation.v1','snapshots_atomic_as_group':False,'files':rows,'file_writes':0,'model_calls':0,'service_mutations':0},sort_keys=True,separators=(',',':')))
