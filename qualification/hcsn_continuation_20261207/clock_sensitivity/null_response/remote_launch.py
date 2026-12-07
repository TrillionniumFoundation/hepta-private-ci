import hashlib,json,os,shutil,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
x=json.load(sys.stdin)
base=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
run=base/'null_response_v1';run.mkdir(exist_ok=False)
source=run/'source';shutil.copytree(base/'readout_geometry_v1/source',source)
rel=Path('qualification/hcsn_continuation_20261207/clock_sensitivity/null_response')
(source/rel).mkdir(exist_ok=False)
for name,value in x['files'].items():
 assert hashlib.sha256(value.encode()).hexdigest()==x['sha256'][name]
 with (source/rel/name).open('x') as f:f.write(value)
(run/'SOURCE.json').write_text(json.dumps({'source_commit':x['source_commit'],'source_sha256':x['sha256'],'frozen_at_utc':datetime.now(timezone.utc).isoformat()},indent=2)+'\n')
commands=[['probe.py','--output',str(run/'results'),'--previous',str(base/'readout_geometry_v1/check'),'--trained',str(base/'readout_geometry_v1/training')],['summarize.py','--output',str(run/'results')]]
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
for i,args in enumerate(commands):
 cmd=[sys.executable,str(rel/args[0]),*args[1:]];began=time.perf_counter()
 with (run/f'stage{i}.stdout').open('x') as stdout,(run/f'stage{i}.stderr').open('x') as stderr:
  result=subprocess.run(cmd,cwd=source,env=env,stdout=stdout,stderr=stderr,timeout=600)
 receipt={'stage':args[0],'exit_code':result.returncode,'seconds':time.perf_counter()-began,'command':cmd}
 (run/f'stage{i}.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt),flush=True)
 if result.returncode:sys.exit(result.returncode)
