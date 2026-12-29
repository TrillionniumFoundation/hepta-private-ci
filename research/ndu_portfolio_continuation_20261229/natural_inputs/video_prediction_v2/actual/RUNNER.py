import hashlib,json,os,pathlib,resource,signal,subprocess,time
os.umask(0o077)
stage=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
source=stage/'execution/video_v2_causal_transport_v1/source.py'
out=stage/'execution/video_v2_causal_actual_rog_v1';out.mkdir()
art=out/'artifacts';art.mkdir();work=out/'work';work.mkdir()
python='/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python'
expected='e2e6d62180c56fa607b1011ce69faf393362ce1f3931b31b8c2a1b61433b430c'
assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
manifest=stage/'execution/video_v2_causal_transport_v1/PRIVATE_INPUT_MANIFEST.json'
m=json.loads(manifest.read_text())
for file,digest in {'PRIVATE_INPUT_MANIFEST.json':'354419c5059dc7478b257de7296827fc507ace814fabfd2349e84f82e0596677','SOURCE_FREEZE.json':'7a7b24c8d92adea22b256c19efaf59b96cb3228721173a33c475eb168b5bc904'}.items():assert hashlib.sha256((source.parent/file).read_bytes()).hexdigest()==digest

for row in m['files']:
 p=pathlib.Path(row['path']);assert p.is_file() and not p.is_symlink() and p.stat().st_nlink==1
 b=p.read_bytes();assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
mem={a:int(b.split()[0]) for a,b in (line.split(':',1) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())}
assert mem['MemAvailable']>3*1024*1024,mem['MemAvailable']
allowed=sorted(os.sched_getaffinity(0));assert len(allowed)>=2;chosen=allowed[-2:]
cgline=next(x for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'));cg=pathlib.Path('/sys/fs/cgroup')/cgline[3:].lstrip('/')
cgroup={n:(cg/n).read_text().strip() for n in ('memory.max','cpu.max','memory.current')}
assert int(cgroup['memory.max'])==2147483648
quota,period=map(int,cgroup['cpu.max'].split());assert 0<quota/period<=2
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',NUMEXPR_NUM_THREADS='2',TMPDIR=str(work),HEPTA_PRIVATE_INPUT_ROOT='/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/davis-video-v2-20261229-rgb32-v1')
env.pop('PYTHONPATH',None)
def limits():
 os.sched_setaffinity(0,set(chosen));resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
def cpu_times():
 rows={}
 for line in pathlib.Path('/proc/stat').read_text().splitlines():
  key,*values=line.split()
  if key.startswith('cpu') and key[3:].isdigit():
   nums=list(map(int,values));rows[int(key[3:])]=(sum(nums[:8]),nums[3]+nums[4])
 return rows
first=cpu_times();time.sleep(.25);second=cpu_times()
idle={c:(second[c][1]-first[c][1])/max(1,second[c][0]-first[c][0]) for c in allowed}
chosen=sorted(sorted(allowed,key=lambda c:(-idle[c],c))[:2])
assert sum(idle.values())>=2,{'available_idle_core_equivalents':sum(idle.values())}
check=[python,'-I','-B','-c',"import json,torch,numpy,sys;print(json.dumps({'python':sys.version,'torch':torch.__version__,'numpy':numpy.__version__,'executable':sys.executable}))"]
p=subprocess.run(check,env=env,preexec_fn=limits,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
(out/'environment.stdout.log').write_bytes(p.stdout);(out/'environment.stderr.log').write_bytes(p.stderr);assert p.returncode==0,p.stderr.decode()
environment=json.loads(p.stdout)
import sys
runner=sys.orig_argv[sys.orig_argv.index('-c')+1].encode();(out/'RUNNER.py').write_bytes(runner)
pre={'source_sha256':expected,'source_freeze_sha256':'7a7b24c8d92adea22b256c19efaf59b96cb3228721173a33c475eb168b5bc904','runner_sha256':hashlib.sha256(runner).hexdigest(),'environment':environment,'affinity':chosen,'host_memory_available_kib':mem['MemAvailable'],'host_load':pathlib.Path('/proc/loadavg').read_text().strip(),'sampled_idle_core_equivalents':sum(idle.values()),'cgroup_before':cgroup,'per_process_rlimit_as_bytes':2147483648, 'scientific_timeout_seconds':480,'transport_timeout_seconds':550,'private_input_sha256':{r['name']:r['sha256'] for r in m['files']},'provider_route_evidence':'provider_readiness_video_durable_v1 plus fixed CPU600 profile mismatch; no cloud allocation'}
(out/'PREFLIGHT.json').write_text(json.dumps(pre,indent=2)+'\n')
command=[python,'-I','-B',str(source)];start=time.monotonic();timed=False
with (out/'transport.stdout.log').open('xb') as so,(out/'transport.stderr.log').open('xb') as se:
 process=subprocess.Popen(command,cwd=art,env=env,preexec_fn=limits,stdout=so,stderr=se,start_new_session=True)
 print(json.dumps({'phase':'scientific_transport_started','pid':process.pid,'affinity':chosen}),flush=True)
 try:code=process.wait(timeout=550)
 except subprocess.TimeoutExpired:
  timed=True;os.killpg(process.pid,signal.SIGTERM)
  try:process.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
  code=124
assert hashlib.sha256(source.read_bytes()).hexdigest()==expected

for file,digest in {'PRIVATE_INPUT_MANIFEST.json':'354419c5059dc7478b257de7296827fc507ace814fabfd2349e84f82e0596677','SOURCE_FREEZE.json':'7a7b24c8d92adea22b256c19efaf59b96cb3228721173a33c475eb168b5bc904'}.items():assert hashlib.sha256((source.parent/file).read_bytes()).hexdigest()==digest
for row in m['files']:assert hashlib.sha256(pathlib.Path(row['path']).read_bytes()).hexdigest()==row['sha256']
artifacts={}
for path in sorted(art.iterdir()):
 assert path.is_file() and not path.is_symlink()
 b=path.read_bytes();artifacts[path.name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'is_private':path.name.startswith('video_v2_private_')}
bundle=json.loads((art/'bundle_receipt.json').read_text()) if (art/'bundle_receipt.json').exists() else None
rec={'schema':'hepta.video-v2-rog-execution.v1','preflight':pre,'command':command,'transport_exit_code':code,'transport_timed_out':timed,'elapsed_seconds':time.monotonic()-start,'cgroup_memory_peak_bytes':int((cg/'memory.peak').read_text()),'child_peak_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'artifacts':artifacts,'bundle_execution_passed':None if bundle is None else bundle['execution_passed'],'planned_training_updates':1600,'reported_training_updates':None if bundle is None else bundle.get('all_training_steps_completed'),'actual_runtime':'ROG readonly PyTorch environment','cloud_execution_claimed':False}
b=(json.dumps(rec,indent=2)+'\n').encode();(out/'ROG_RUN_RECEIPT.json').write_bytes(b)
print(json.dumps({'phase':'finished','receipt':str(out/'ROG_RUN_RECEIPT.json'),'receipt_sha256':hashlib.sha256(b).hexdigest(),'transport_exit_code':code,'bundle_execution_passed':rec['bundle_execution_passed'],'artifacts':artifacts}),flush=True)
raise SystemExit(code)
