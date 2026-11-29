import os, json, time, hashlib, stat, resource, signal
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
resource.setrlimit(resource.RLIMIT_AS,(64*1024*1024,64*1024*1024))
signal.alarm(5)
p='/home/alex/.config/heptatrader-laya-resident/3cc984bce6b81906810ff84bfdd33d4e8b756b7dbb750b49c5d754cf80fb2325.json'
fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
s0=os.fstat(fd)
assert stat.S_ISREG(s0.st_mode) and s0.st_size<=65536
b=os.read(fd,65537)
s1=os.fstat(fd)
os.close(fd)
assert len(b)==s0.st_size and (s0.st_ino,s0.st_size,s0.st_mtime_ns)==(s1.st_ino,s1.st_size,s1.st_mtime_ns)
j=json.loads(b)
rows=[]
paths=[]
nodes=0
def walk(v,k,d):
 global nodes
 nodes+=1
 assert nodes<=512 and d<=8
 rows.append({'key_path':k,'type':type(v).__name__})
 if isinstance(v,dict):
  for a,z in v.items(): walk(z,k+[str(a)],d+1)
 elif isinstance(v,list):
  assert len(v)<=128
  for i,z in enumerate(v): walk(z,k+[str(i)],d+1)
 elif isinstance(v,str) and v.startswith('/home/alex/') and not any(x in '.'.join(k).lower() for x in ['password','secret','credential','authorization','cookie','token']):
  if len(v)<=2048 and not any(c.isspace() for c in v) and '?' not in v: paths.append({'key_path':k,'path':v})
walk(j,[],0)
print(json.dumps({'schema':'hepta.pocket4.fixed-config-path-discovery.v1','observed_unix_ms':time.time_ns()//1000000,'path':p,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'key_schema':rows,'local_paths':paths,'other_scalar_values_returned':False,'file_writes':0,'model_calls':0,'service_mutations':0},sort_keys=True,separators=(',',':')))
