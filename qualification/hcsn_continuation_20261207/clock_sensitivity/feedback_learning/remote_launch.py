import hashlib,json,os,shutil,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
payload=json.load(sys.stdin);base=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
run=base/'feedback_learning_v1';assert not run.exists();run.mkdir()
began=time.perf_counter();source=run/'source';shutil.copytree(base/'feedback_plane_v1/source',source)
for name,text in payload['files'].items():
 p=source/name;assert not p.exists();p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==payload['sha256'][name]
payload.pop('files');payload['created_at_utc']=datetime.now(timezone.utc).isoformat();payload['source_copy_seconds']=time.perf_counter()-began
(run/'SOURCE.json').write_text(json.dumps(payload,indent=2)+'\n')
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
command=['/usr/bin/python3','qualification/hcsn_continuation_20261207/clock_sensitivity/feedback_learning/run.py',
 '--output',str(run/'training'),'--trained',str(base/'response_alignment_v1_retry/training'),
 '--diagnostic',str(base/'state_learning_v1/diagnostic'),'--previous',str(base/'dynamic_development_v1/results'),
 '--plane',str(base/'feedback_plane_v1/results'),'--memory-source',str(base/'state_development_components_v1/controls')]
started=time.perf_counter()
with (run/'stage0.stdout').open('w') as out,(run/'stage0.stderr').open('w') as err:
 result=subprocess.run(command,cwd=source,env=env,stdout=out,stderr=err,timeout=300)
record={'exit_code':result.returncode,'seconds':time.perf_counter()-started,'command':command}
(run/'stage0.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps(record),flush=True)
if result.returncode:
 print((run/'stage0.stderr').read_text(),file=sys.stderr,flush=True);raise SystemExit(result.returncode)
print((run/'stage0.stdout').read_text(),flush=True)

