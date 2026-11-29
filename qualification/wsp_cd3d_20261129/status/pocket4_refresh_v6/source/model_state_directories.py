import os,json,time,resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
resource.setrlimit(resource.RLIMIT_AS,(64*1024*1024,64*1024*1024))
signal.alarm(5)
root='/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533'
rows=[]
for suffix in ('','control','candidates','evaluation'):
 p=root+('/'+suffix if suffix else '')
 es=[]
 with os.scandir(p) as it:
  for e in it:
   assert len(es)<256
   es.append({'name':e.name,'dir':e.is_dir(follow_symlinks=False),'file':e.is_file(follow_symlinks=False)})
 rows.append({'path':p,'entries':sorted(es,key=lambda x:x['name'])})
print(json.dumps({'schema':'hepta.pocket4.model-state-directory-observation.v1','observed_unix_ms':time.time_ns()//1000000,'directories':rows,'directory_listing_atomic':False,'file_contents_read':0,'file_writes':0,'model_calls':0,'service_mutations':0},sort_keys=True,separators=(',',':')))
