from pathlib import Path
import hashlib,json,os,resource,subprocess,sys,time
source=Path('/tmp/ndu_curve_v2_282018_v1/WHOLE_CURVE_V2_CPU600.py')
input_root=source.parent
work=Path('/tmp/ndu_curve_v2_actual_local_282018_v1')
expected={'WHOLE_CURVE_V2_CPU600.py':'5e64130d1df639496aa0a539307fcdc5cf2a8fe5da71cb84b18ec5b578704cae','whole_curve_v2_r369.private.zip':'b7588d6ae0909364d9e5e87071767f369d96ba22afb43a4f820ac66bda012496'}
for name,digest in expected.items():
 assert hashlib.sha256((input_root/name).read_bytes()).hexdigest()==digest
work.mkdir(mode=0o700,exist_ok=False)
resource.setrlimit(resource.RLIMIT_CPU,(600,600))
resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE,(96*1024**2,96*1024**2))
env=dict(os.environ);env['HEPTA_PRIVATE_INPUT_ROOT']=str(input_root)
receipt={'schema':'hepta.qvi.v2.local-fallback-run.v1','provider':'local-executor','normal_hepta_compute_request':None,'normal_colab_job':None,'source_pins':expected,'cpu_seconds_limit':600,'address_space_bytes_limit':2*1024**3,'file_bytes_limit':96*1024**2,'wrapper_wall_timeout_seconds':580,'colab_plan_or_scientific_execution_dispatched':False,'fallback_reason':'H source binary_write returned MCP timeout; no input/manifest write or Colab plan was dispatched','returncode':None,'timeout':False}
start=time.monotonic()
try:
 with (work/'OWNER.stdout').open('xb') as out,(work/'OWNER.stderr').open('xb') as err:
  completed=subprocess.run([sys.executable,'-E','-s','-B',str(source)],cwd=work,env=env,stdout=out,stderr=err,timeout=580,check=False)
 receipt['returncode']=completed.returncode
except subprocess.TimeoutExpired:
 receipt['timeout']=True
finally:
 receipt['elapsed_seconds']=time.monotonic()-start
 receipt['source_before_after_equal']=all(hashlib.sha256((input_root/n).read_bytes()).hexdigest()==d for n,d in expected.items())
 receipt['artifacts']={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(work.iterdir()) if p.is_file()}
 (work/'LOCAL_OWNER_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
 print(json.dumps({'provider':'local-executor','returncode':receipt['returncode'],'timeout':receipt['timeout'],'elapsed_seconds':receipt['elapsed_seconds'],'source_before_after_equal':receipt['source_before_after_equal'],'work':str(work)}))
sys.exit(0 if receipt['returncode']==0 and not receipt['timeout'] and receipt['source_before_after_equal'] else 1)
