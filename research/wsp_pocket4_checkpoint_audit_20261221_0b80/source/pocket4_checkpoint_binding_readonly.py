import datetime,hashlib,json,os,stat,time
from pathlib import Path
base=Path('/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67')
candidate=Path('/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact/candidate.json')
def ident(s):return {k:str(v) for k,v in {'device':s.st_dev,'inode':s.st_ino,'size':s.st_size,'mtime_ns':s.st_mtime_ns,'ctime_ns':s.st_ctime_ns}.items()}
start=time.monotonic();cpu=time.process_time()
out={'schema':'hepta.wsp.current_checkpoint_binding.v1','observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'atomic_across_files':False}
try:
 with candidate.open('rb') as f:
  pre=os.fstat(f.fileno()); assert stat.S_ISREG(pre.st_mode) and pre.st_size<=8388608
  raw=f.read();post=os.fstat(f.fileno())
 c=json.loads(raw)
 out['candidate']={'path':str(candidate),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'identity':ident(pre),'stable_descriptor':ident(pre)==ident(post),'keys':sorted(c)}
 out['candidate']['binding']={k:c[k] for k in ('schema','candidate_id','parent_id','base_id','adapter_sha256','profile','objective','window','training','training_metrics','validation_metrics','action_calibration','action_profile','runtime_sha256') if k in c}
except Exception as e:out['candidate']={'error':type(e).__name__+': '+str(e)}
try:
 raw=(base/'base-manifest.json').read_bytes();m=json.loads(raw)
 canonical=json.dumps(m,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
 h=hashlib.sha256();total=0
 with (base/'model.safetensors').open('rb') as f:
  pre=os.fstat(f.fileno());assert stat.S_ISREG(pre.st_mode) and pre.st_size<1073741824
  while True:
   block=f.read(1048576)
   if not block:break
   h.update(block);total+=len(block)
  post=os.fstat(f.fileno())
 out['base']={'base_canonical_id':hashlib.sha256(canonical).hexdigest(),'manifest_sha256':hashlib.sha256(raw).hexdigest(),'model_bytes':total,'model_sha256':h.hexdigest(),'manifest_expected':m['files']['model.safetensors'],'matches_manifest':total==m['files']['model.safetensors']['size'] and h.hexdigest()==m['files']['model.safetensors']['sha256'],'identity':ident(pre),'stable_descriptor':ident(pre)==ident(post),'actual_full_base_read':True}
except Exception as e:out['base']={'error':type(e).__name__+': '+str(e)}
out.update(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,model_forwards=0,gradient_updates=0,parameter_writes=0)
print(json.dumps(out,sort_keys=True,allow_nan=False))
