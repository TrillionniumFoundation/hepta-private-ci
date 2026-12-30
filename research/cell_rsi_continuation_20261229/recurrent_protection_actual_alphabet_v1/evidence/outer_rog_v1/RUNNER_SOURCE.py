from pathlib import Path,PurePosixPath
import json,hashlib,zipfile,os,sys,time,subprocess,resource
base=Path('/home/qian-qi/hepta-cell-rsi-0cac303a-20261229/continuation_tests');root=base/'actual_alphabet_preparation_v1';outer=base/'actual_alphabet_outer_v1';outer.mkdir(exist_ok=False)
payload=json.load(sys.stdin);(outer/'RUNNER_SOURCE.py').write_text(payload['outer_source']);t0=time.monotonic()
zpath=base/'actual-alphabet-source-v1.zip';assert hashlib.sha256(zpath.read_bytes()).hexdigest()=='5536be3df1ac91acfccde0707741e5c567a3d75a38a0539bdc49bf83b0469d50'
assert not root.exists()
with zipfile.ZipFile(zpath) as z:
 raw=z.read('SOURCE_FREEZE_V1.json');assert hashlib.sha256(raw).hexdigest()=='86287ced10ca9abde593ae75af506e080d5a21b5bfd99a1015fc0f38089ee931';m=json.loads(raw);assert set(z.namelist())=={'SOURCE_FREEZE_V1.json'}|{f['path'] for f in m['files']}
 planned=[]
 for f in m['files']:
  rel=PurePosixPath(f['path']);assert str(rel)==f['path'] and not rel.is_absolute() and '..' not in rel.parts
  d=z.read(f['path']);assert len(d)==f['bytes'] and hashlib.sha256(d).hexdigest()==f['sha256'];planned.append((root/str(rel),d))
 root.mkdir();(root/'SOURCE_FREEZE_V1.json').write_bytes(raw)
 for dest,d in planned:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(d)
affinity=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{affinity[0]})
cgroup_rel=next(x.split(':',2)[2].strip() for x in Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'));cg=Path('/sys/fs/cgroup')/cgroup_rel.lstrip('/');mem=(cg/'memory.max').read_text().strip();cpu=(cg/'cpu.max').read_text().strip();assert mem=='2147483648',mem;quota,period=cpu.split();assert quota!='max' and int(quota)<=int(period),cpu
limits={'memory_max_bytes':int(mem),'cpu_max':cpu,'cpu_affinity':sorted(os.sched_getaffinity(0)),'timeout_seconds':150};(outer/'RESOURCE_OBSERVATION.json').write_text(json.dumps(limits,indent=2)+'\n')
output=root/'evidence/rog_once_v1';python='/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python';extra='/home/qian-qi/ndu-work-f75a-20261229/verifyenv/lib/python3.12/site-packages'
bootstrap="import sys,runpy,json; from pathlib import Path; sys.path.insert(0,"+repr(str(root))+"); sys.path.append("+repr(extra)+"); import numpy,scipy,torch; info={'python':sys.version,'numpy':numpy.__version__,'scipy':scipy.__version__,'torch':torch.__version__}; Path("+repr(str(outer/'ENVIRONMENT.json'))+").write_text(json.dumps(info,indent=2)+'\\n'); assert sys.version_info[:2]==(3,12) and numpy.__version__=='2.3.5' and scipy.__version__=='1.17.0' and torch.__version__=='2.9.1+cpu',info; sys.argv=["+repr(str(root/'runner.py'))+",'--output',"+repr(str(output))+"]; runpy.run_path(sys.argv[0],run_name='__main__')"
cmd=[python,'-I','-B','-c',bootstrap];env=dict(os.environ);env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1');(outer/'COMMAND.json').write_text(json.dumps({'argv':cmd,'cwd':str(root),'env_overrides':{k:env[k] for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','PYTHONDONTWRITEBYTECODE']},'source_manifest_sha256':hashlib.sha256(raw).hexdigest()},indent=2)+'\n')
start=time.monotonic();timed=False
with (outer/'stdout.log').open('wb') as so,(outer/'stderr.log').open('wb') as se:
 try:r=subprocess.run(cmd,cwd=root,env=env,stdout=so,stderr=se,timeout=150);rc=r.returncode
 except subprocess.TimeoutExpired:timed=True;rc=124
receipt={'child_exit_code':rc,'timed_out':timed,'child_wall_seconds':time.monotonic()-start,'outer_wall_seconds':time.monotonic()-t0,'limits':limits,'source_manifest_sha256':hashlib.sha256(raw).hexdigest(),'source_unchanged':all(hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256'] for f in m['files']),'actual_child_launches':1,'automatic_retries':0,'resource_fallback':'ROG existing CPU environment; no Colab/Kaggle claim'}
for n in ['stdout','stderr']:
 d=(outer/(n+'.log')).read_bytes();receipt[n+'_bytes']=len(d);receipt[n+'_sha256']=hashlib.sha256(d).hexdigest()
result=output/'result.json';summary={}
if result.exists():
 receipt['result_sha256']=hashlib.sha256(result.read_bytes()).hexdigest();v=json.loads(result.read_text());summary={k:v.get(k) for k in ['success','checks','counted_work','comparison_metrics','numeric_common_space','elapsed_seconds','max_rss_kib_linux']};summary['errors']=len(v.get('errors',[]));summary['head_shift_summary']={n:{'maximum_absolute':max(abs(x) for x in values),'final':values[-1]} for n,values in v.get('actual_head_shifts',{}).items()}
(outer/'RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n');(outer/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps({'receipt':receipt,'scientific_summary':summary},ensure_ascii=False));raise SystemExit(rc)
