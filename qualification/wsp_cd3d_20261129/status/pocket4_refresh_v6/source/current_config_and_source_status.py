import os,json,time,hashlib,stat,signal,resource
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
resource.setrlimit(resource.RLIMIT_AS,(64*1024*1024,64*1024*1024))
signal.alarm(5)
files=[('original_config','/home/alex/.config/heptatrader-laya-resident/3c84d73798023a82dd5957730d17ca1c62757581de9411bd0e777dfc3bb694fa.json'),('source_readiness','/home/alex/.local/state/heptatrader/neuron-learning/source-readiness/61995fcedc2993d7ac33d2ed86c9613068c5a3ecd0d1c377e612639cd5a0958f/status.json')]
root='/home/alex/.local/state/heptatrader/neuron-learning/resident-resource-guard-20261008'
allowed={'status','schema','reason','reason_code','decision','action','role','profile','model_type','state','phase','symbol','name','source','source_id','candidate','candidate_id','stage','gate','hold_reason','code'}
rows=[]
for role,p in files:
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 s0=os.fstat(fd)
 assert stat.S_ISREG(s0.st_mode) and s0.st_size<=1048576
 b=b''
 while len(b)<s0.st_size:
  z=os.read(fd,min(65536,s0.st_size-len(b)))
  assert z
  b+=z
 s1=os.fstat(fd);os.close(fd)
 assert len(b)==s0.st_size and (s0.st_ino,s0.st_size,s0.st_mtime_ns)==(s1.st_ino,s1.st_size,s1.st_mtime_ns)
 v=json.loads(b);keys=[];vals=[];nodes=[0]
 def walk(x,k,d):
  nodes[0]+=1
  assert nodes[0]<=2048 and d<=12
  joined='.'.join(k).lower()
  if any(q in joined for q in ('password','secret','credential','authorization','cookie','token','api_key','private_key')): return
  if isinstance(x,dict):
   for a,z in x.items():walk(z,k+[str(a)],d+1)
  elif isinstance(x,list):
   assert len(x)<=512
   for i,z in enumerate(x):walk(z,k+[str(i)],d+1)
  else:
   keys.append({'key_path':k,'type':type(x).__name__})
   last=k[-1] if k else ''
   ok=x is None or isinstance(x,(bool,int,float))
   if isinstance(x,str):
    ok=(x.startswith('/home/alex/') and len(x)<=2048 and not any(c.isspace() for c in x) and '?' not in x) or (last.endswith('sha256') and len(x)==64 and all(c in '0123456789abcdef' for c in x)) or (last in allowed and len(x)<=200 and '://' not in x)
   if ok:vals.append({'key_path':k,'value':x})
 walk(v,[],0)
 rows.append({'role':role,'path':p,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'mtime_ns':s1.st_mtime_ns,'key_schema':keys,'selected_values':vals})
entries=[]
with os.scandir(root) as it:
 for e in it:
  assert len(entries)<128
  entries.append({'name':e.name,'directory':e.is_dir(follow_symlinks=False),'regular_file':e.is_file(follow_symlinks=False)})
print(json.dumps({'schema':'hepta.pocket4.fixed-current-metadata-observation.v1','observed_unix_ms':time.time_ns()//1000000,'files':rows,'state_root':root,'directory_entries':sorted(entries,key=lambda x:x['name']),'directory_listing_atomic':False,'file_writes':0,'model_calls':0,'service_mutations':0},sort_keys=True,separators=(',',':')))
