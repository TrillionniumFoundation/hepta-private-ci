"""Owned ROG development run; never touches a cloud UNKNOWN request."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from datetime import datetime,timezone

payload=json.load(sys.stdin);base=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
run=base/'structural_migration_v1_retry';run.mkdir(exist_ok=False)
began=time.perf_counter();source=run/'source';shutil.copytree(base/'cold_dynamics_v1_retry/source',source)
for name,text in payload['files'].items():
    p=source/name
    if p.exists():raise FileExistsError(p)
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=payload['sha256'][name]:raise ValueError('source_payload_changed')
payload.pop('files');payload['created_at_utc']=datetime.now(timezone.utc).isoformat()
payload['source_copy_seconds']=time.perf_counter()-began
(run/'SOURCE.json').write_text(json.dumps(payload,indent=2)+'\n')
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
command=['/usr/bin/python3','qualification/hcsn_continuation_20261207/clock_sensitivity/structural_migration/run.py',
    '--prepared',str(base/'cold_dynamics_v1_retry/prepared'),'--output',str(run/'results'),
    '--source-revision',payload['source_commit']]
began=time.perf_counter()
with (run/'run.stdout').open('w') as out,(run/'run.stderr').open('w') as err:
    result=subprocess.run(command,cwd=source,env=env,stdout=out,stderr=err,timeout=180)
record={'exit_code':result.returncode,'seconds':time.perf_counter()-began,'command':command}
(run/'EXECUTION.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record),flush=True);print((run/'run.stdout').read_text(),flush=True)
if result.returncode:print((run/'run.stderr').read_text(),file=sys.stderr,flush=True)
raise SystemExit(result.returncode)
