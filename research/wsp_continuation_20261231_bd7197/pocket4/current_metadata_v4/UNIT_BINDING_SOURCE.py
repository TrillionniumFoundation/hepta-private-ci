from pathlib import Path
import json,hashlib,subprocess,datetime,os
CONFIG=Path('/home/alex/.config/heptatrader-laya-resident')
RUNTIME_PREFIX='/home/alex/.local/share/heptatrader/laya-resident/releases/'
units=('heptatrader-laya-trainer.service','heptatrader-laya-evaluator.service','heptatrader-laya-feed.service')
out={'schema':'hepta.pocket-running-controller-path-binding.v4','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'units':[],'configs':[],'model_calls':0,'evaluation_rows_read':0,'base_bytes_read':0}
paths=set()
for unit in units:
 p=subprocess.run(['/usr/bin/systemctl','--user','show',unit,'--no-pager','--property=Id,LoadState,ActiveState,SubState,MainPID,FragmentPath'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=5)
 fields=dict(x.split('=',1) for x in p.stdout.splitlines() if '=' in x)
 item={'unit':unit,'returncode':p.returncode,**fields}
 pid=fields.get('MainPID','0')
 if pid.isdigit() and int(pid)>0:
  cp=Path('/proc')/pid/'cmdline'
  try:
   data=cp.read_bytes()
   if len(data)>65536:raise ValueError('CMDLINE_CAP')
   args=[a.decode(errors='strict') for a in data.split(b'\0') if a]
   item['process_metadata_sha256']=hashlib.sha256(data).hexdigest()
   item['runtime_path_arguments']=[a for a in args if a.startswith(RUNTIME_PREFIX)]
   item['configuration_path_arguments']=[a for a in args if a.startswith(str(CONFIG)+'/') and a.endswith('.json')]
   paths.update(item['configuration_path_arguments'])
   item['other_arguments_not_emitted']=True
  except Exception as exc:item['process_identity_error_type']=type(exc).__name__
 out['units'].append(item)
if len(paths)>6:raise ValueError('CONFIG_PATH_CAP')
for path in sorted(paths):
 p=Path(path);s=p.stat()
 if s.st_size>262144:raise ValueError('CONFIG_CAP')
 b=p.read_bytes();j=json.loads(b)
 item={'path':path,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'version':':'.join(map(str,(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns))),'keys':sorted(j),'selected':{}}
 for k in ('runtime_directory','parent_directory','initial_parent_directory','base_directory','root','state_root','state_directory','original_config','original_config_path','guard_original_config','guard_original_config_sha256','role','schema'):
  if k in j:item['selected'][k]=j[k]
 out['configs'].append(item)
out['weights_or_profile_changed']=False
print(json.dumps(out,sort_keys=True))
