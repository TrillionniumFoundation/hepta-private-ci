"""Same-clock admission check only; never advances or reruns a scientific input."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

payload=json.load(sys.stdin);base=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
run=base/'structural_migration_coordinate_boundary_v1';run.mkdir(exist_ok=False)
(run/'SOURCE.py').write_text(payload['source'])
if hashlib.sha256((run/'SOURCE.py').read_bytes()).hexdigest()!=payload['sha256']:raise ValueError('source_payload_changed')
original=base/'structural_migration_v1_retry';results=original/'results'
anchor=results/'split_continued/ANCHOR.json';merged=results/'merged'
old=json.loads(anchor.read_text());new=json.loads((merged/'ANCHOR.json').read_text())
if old['components']['clock']!=new['components']['clock']:raise ValueError('clock_confound_remains')
if old['components']['coordinates']==new['components']['coordinates']:raise ValueError('coordinate_change_required')
command=['/usr/bin/python3','-I','-B',str(original/'source/qualification/hcsn_continuation_20261207/clock_sensitivity/structural_migration/worker.py'),
    '--capsule',str(merged/'capsule'),'--anchor',str(anchor),'--anchor-sha',hashlib.sha256(anchor.read_bytes()).hexdigest(),
    '--events',str(base/'cold_dynamics_v1_retry/prepared/EVENTS.npz'),'--output',str(run/'worker')]
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
began=time.perf_counter();execution=subprocess.run(command,capture_output=True,text=True,env=env,timeout=120)
receipt={'source_sha256':payload['sha256'],'command':command,'returncode':execution.returncode,'stdout':execution.stdout,
    'stderr':execution.stderr,'seconds':time.perf_counter()-began,'same_clock_component':old['components']['clock'],
    'changed_components':[n for n in old['components'] if old['components'][n]!=new['components'][n]],
    'split_anchor_sha256':hashlib.sha256(anchor.read_bytes()).hexdigest(),
    'merged_anchor_sha256':hashlib.sha256((merged/'ANCHOR.json').read_bytes()).hexdigest()}
value=json.loads((run/'worker/RESULT.json').read_text());receipt['worker']=value
receipt['passed']=execution.returncode==0 and value['status']=='REJECTED' and value['reason']=='qualification_identity_changed:coordinates' and value['state_steps']==value['kernel_attempts']==0
(run/'RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt),flush=True)
if not receipt['passed']:raise ArithmeticError('coordinate_boundary_not_enforced')
