import hashlib,json,os,shutil,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
payload=json.load(sys.stdin);base=Path('/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2')
run=base/'response_alignment_v1_retry';assert not run.exists();run.mkdir()
began=time.perf_counter();source=run/'source';shutil.copytree(base/'linear_response_v1/source',source)
for name,text in payload['files'].items():
 p=source/name;assert not p.exists();p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==payload['sha256'][name]
payload.pop('files');payload['created_at_utc']=datetime.now(timezone.utc).isoformat();payload['source_copy_seconds']=time.perf_counter()-began
payload['source_copy_total_bytes']=sum(p.stat().st_size for p in source.rglob('*') if p.is_file())
(run/'SOURCE.json').write_text(json.dumps(payload,indent=2)+'\n')
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
folder='qualification/hcsn_continuation_20261207/clock_sensitivity/response_alignment'
stages=[('train.py',['--output',str(run/'training'),'--diagnostic',str(base/'state_learning_v1/diagnostic'),
 '--previous',str(base/'dynamic_development_v1/results'),'--geometry',str(base/'readout_geometry_v1/training'),
 '--memory-source',str(base/'state_development_components_v1/controls')]),
 ('evaluate.py',['--output',str(run/'check'),'--trained',str(run/'training')]),
 ('summarize.py',['--output',str(run/'check'),'--trained',str(run/'training')])]
for i,(name,args) in enumerate(stages):
 started=time.perf_counter();command=['/usr/bin/python3',folder+'/'+name,*args]
 with (run/f'stage{i}.stdout').open('w') as out,(run/f'stage{i}.stderr').open('w') as err:
  result=subprocess.run(command,cwd=source,env=env,stdout=out,stderr=err,timeout=120)
 record={'stage':name,'exit_code':result.returncode,'seconds':time.perf_counter()-started,'command':command}
 (run/f'stage{i}.json').write_text(json.dumps(record,indent=2)+'\n')
 print(json.dumps(record),flush=True)
 if result.returncode:
  print((run/f'stage{i}.stderr').read_text(),file=sys.stderr,flush=True);raise SystemExit(result.returncode)
print(json.dumps({'run':str(run),'seconds':time.perf_counter()-began}),flush=True)
