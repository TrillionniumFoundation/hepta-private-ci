import os,json,time,stat,hashlib,struct,resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
resource.setrlimit(resource.RLIMIT_AS,(64*1024*1024,64*1024*1024))
signal.alarm(5)
dirs=[["current_candidate","/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact"],["configured_parent","/home/alex/.local/state/heptatrader/neuron-learning/laya-candidates/resume-real-v3"]]
rows=[]
for role,p in dirs:
 entries=[]
 with os.scandir(p) as it:
  for e in it:
   assert len(entries)<64
   entries.append({'name':e.name,'regular_file':e.is_file(follow_symlinks=False),'size':e.stat(follow_symlinks=False).st_size})
 fs=[]
 for e in entries:
  if e['regular_file'] and e['name'] in ('adapter.safetensors','candidate.json'):
   q=p+'/'+e['name'];fd=os.open(q,os.O_RDONLY|os.O_NOFOLLOW);a=os.fstat(fd)
   assert stat.S_ISREG(a.st_mode) and a.st_size<=65536
   b=b''
   while len(b)<a.st_size:
    c=os.read(fd,a.st_size-len(b));assert c;b+=c
   z=os.fstat(fd);os.close(fd)
   assert (a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_ino,z.st_size,z.st_mtime_ns)
   d={'path':q,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'mtime_ns':z.st_mtime_ns}
   if e['name'].endswith('.safetensors'):
    assert len(b)>=8
    n=struct.unpack('<Q',b[:8])[0];assert 0<n<=8192 and 8+n<=len(b)
    d['tensor_header']=json.loads(b[8:8+n]);d['numeric_values_decoded']=0
   else:
    v=json.loads(b);d['top_keys']=sorted(v);d['selected_metadata']={k:v[k] for k in v if k in ('schema','candidate_id','parent_id','created_at_ms','job_id','model_sha256','adapter_sha256','tensor_sha256','model','training_steps','optimizer_steps','parent_sha256','state','status') and not isinstance(v[k],(list,dict))}
   fs.append(d)
 rows.append({'role':role,'directory':p,'entries':sorted(entries,key=lambda x:x['name']),'files':fs})
print(json.dumps({'schema':'hepta.pocket4.current-checkpoint-identity-observation.v1','observed_unix_ms':time.time_ns()//1000000,'rows':rows,'model_forwards':0,'f32_decodes':0,'file_writes':0,'service_mutations':0},sort_keys=True,separators=(',',':')))
