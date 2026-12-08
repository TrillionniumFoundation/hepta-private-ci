from pathlib import Path
import json,hashlib,subprocess,os,time
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-imported-count-native-chain-gate-20261208-v3')
r=root/'actual-count-chain'
files=[]
for p in sorted(r.rglob('*')):
 if p.is_file() and not p.is_symlink():
  rel=p.relative_to(r).as_posix()
  if 'package/' in rel or '/source/' in rel: continue
  b=p.read_bytes()
  record={'path':rel,'size':len(b),'sha256':hashlib.sha256(b).hexdigest()}
  if p.name in ('TERMINAL.json','PREPARATION.json','STARTED.json','ADMITTED.json','CHAIN.json','LIVE-REVOCATION.json') and len(b)<20000:
   record['body']=b.decode('utf-8')
  files.append(record)
print(json.dumps({'realm_exists':r.exists(),'files':files},sort_keys=True),flush=True)
unit='hepta-runtime-job-1a25513ba6e-e37d-1b956'
q=subprocess.run(['systemctl','--user','show',unit,'-p','LoadState','-p','ActiveState','-p','MainPID','-p','ControlGroup'],capture_output=True,text=True,timeout=10)
print(json.dumps({'systemd_returncode':q.returncode,'stdout':q.stdout,'stderr':q.stderr}),flush=True)

