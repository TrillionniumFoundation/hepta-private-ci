import os,json,time,resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
resource.setrlimit(resource.RLIMIT_AS,(64*1024*1024,64*1024*1024))
signal.alarm(5)
paths=["/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286","/home/alex/.local/state/heptatrader/neuron-learning/laya-candidates/resume-real-v3","/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/evaluation/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286"]
rows=[]
for p in paths:
 es=[]
 with os.scandir(p) as it:
  for e in it:
   assert len(es)<128
   s=e.stat(follow_symlinks=False)
   es.append({'name':e.name,'directory':e.is_dir(follow_symlinks=False),'regular_file':e.is_file(follow_symlinks=False),'size':s.st_size,'mtime_ns':s.st_mtime_ns})
 rows.append({'path':p,'entries':sorted(es,key=lambda x:x['name'])})
print(json.dumps({'schema':'hepta.pocket4.current-checkpoint-file-observation.v1','observed_unix_ms':time.time_ns()//1000000,'directories':rows,'file_contents_read':0,'file_writes':0,'model_calls':0,'service_mutations':0},sort_keys=True,separators=(',',':')))
