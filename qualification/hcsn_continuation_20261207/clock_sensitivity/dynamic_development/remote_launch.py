import hashlib,json,os,shutil,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
x=json.load(sys.stdin)
base=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
run=base/'dynamic_development_v1';run.mkdir(exist_ok=False)
source=run/'source';shutil.copytree(base/'state_development_components_v1/source',source)
rel=Path('qualification/hcsn_continuation_20261207/clock_sensitivity/dynamic_development')
(source/rel).mkdir(exist_ok=False)
for name,value in x['files'].items():
 assert hashlib.sha256(value.encode()).hexdigest()==x['sha256'][name]
 with (source/rel/name).open('x') as f:f.write(value)
(run/'SOURCE.json').write_text(json.dumps({'source_sha256':x['sha256'],'source_commit':x['source_commit'],'frozen_at_utc':datetime.now(timezone.utc).isoformat(),'development_only':True},indent=2)+'\n')
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
commands=[['run_dynamic.py','--output',str(run/'results'),'--memory-source',str(base/'state_development_components_v1/controls')],['summarize_dynamic.py','--output',str(run/'results')]]
for index,args in enumerate(commands):
 begin=time.perf_counter();cmd=[sys.executable,str(rel/args[0]),*args[1:]]
 print(json.dumps({'stage':args[0],'started_at_utc':datetime.now(timezone.utc).isoformat(),'command':cmd}),flush=True)
 with (run/f'stage{index}.stdout').open('x') as stdout,(run/f'stage{index}.stderr').open('x') as stderr:
  result=subprocess.run(cmd,cwd=source,env=env,stdout=stdout,stderr=stderr,timeout=600)
 receipt={'stage':args[0],'exit_code':result.returncode,'seconds':time.perf_counter()-begin,'command':cmd}
 (run/f'stage{index}.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt),flush=True)
 if result.returncode:sys.exit(result.returncode)
