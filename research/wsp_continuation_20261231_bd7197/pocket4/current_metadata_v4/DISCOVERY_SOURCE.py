from pathlib import Path
import json,hashlib,os,stat,sys,time,datetime
ROOT=Path('/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533')
PARENT=Path('/home/alex/.local/state/heptatrader/neuron-learning/laya-candidates/resume-real-v3')
def read_meta(path,cap=262144):
 b=path.read_bytes()
 if len(b)>cap:raise ValueError('METADATA_CAP')
 s=path.stat();return json.loads(b),{'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'version':':'.join(map(str,(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)))}
status,identity=read_meta(ROOT/'control/status.json',65536)
keys=('at_ms','state','reason','job_counts','last_candidate_id','current_job_id','current_job_directory','running_job_id','active_job_id','registered_candidate_id')
out={'schema':'hepta.pocket-current-readonly-discovery.v4','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status_identity':identity,'status':{k:status.get(k) for k in keys if k in status},'status_key_names':sorted(status),'directory_entries':{},'fixed_candidate_files':{},'model_imports':0,'model_forwards':0,'labels_or_rows_read':0,'base_file_bytes_read':0,'orders':0}
for p in (ROOT,ROOT/'control',ROOT/'candidates',PARENT):
 if p.is_dir():
  names=sorted(x.name for x in p.iterdir())
  if len(names)>512:raise ValueError('DIRECTORY_ENTRY_CAP')
  out['directory_entries'][str(p)]=names
for name in ('CURRENT','current','LATEST','latest','CURRENT.json','current.json','latest.json'):
 for base in (ROOT,ROOT/'control'):
  p=base/name
  if os.path.lexists(p):
   s=p.lstat();d={'mode':stat.S_IFMT(s.st_mode),'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'is_symlink':p.is_symlink()}
   if p.is_symlink():d['symlink_target']=os.readlink(p)
   elif p.is_file() and s.st_size<=4096:
    b=p.read_bytes();d['sha256']=hashlib.sha256(b).hexdigest()
    try:
     j=json.loads(b);d['json_keys']=sorted(j) if isinstance(j,dict) else None
     if isinstance(j,dict):d['selected']={k:j.get(k) for k in ('candidate_id','job_id','parent_id','state','version','artifact_directory') if k in j}
    except Exception:d['text_single_line']=b.decode(errors='replace').strip() if b.count(b'\n')<=1 and len(b)<=512 else 'NOT_DECODED'
   out['fixed_candidate_files'][str(p)]=d
print(json.dumps(out,sort_keys=True))
