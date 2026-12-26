from pathlib import Path
import concurrent.futures,datetime,hashlib,json,os,resource,signal,subprocess,sys,threading,time,traceback,urllib.request
root=Path('/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1')
dest=root/'continuation_v3'
dest.mkdir(exist_ok=False)
started=time.monotonic()
utc=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
plan=json.loads((root/'SETUP_PLAN.json').read_text())
old=json.loads((root/'SETUP_RESULT.json').read_text())
assert old['complete'] is False and old['error']['type']=='TimeoutExpired'
assert old['stages'][-1]['name']=='install_torch_cpu' and old['stages'][-1]['complete'] is False
report={'schema':'pft.cpu-environment-continuation.v3','complete':False,'original_result_sha256':sha(root/'SETUP_RESULT.json'),'original_setup_job':'1a2967504ee-d253-1cd1','reason':'Original Torch install exceeded 360 seconds; subsequent single-stream continuation was cancelled after official-range probes showed 67–134 KiB/s. Preserve both attempts. Fetch eight disjoint ranges from official CDN, validate each Content-Range and complete official index SHA256, then install pinned local wheel. Scientific protocol unchanged.','started_utc':utc(),'stages':[],'model_files':{},'model_loads':0,'model_forwards':0,'scientific_runs':0,'GPU_requested':False,'system_modified':False,'other_envs_modified':False}
env=dict(os.environ,PIP_CONFIG_FILE=os.devnull,PIP_DISABLE_PIP_VERSION_CHECK='1',PYTHONNOUSERSITE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',CUDA_VISIBLE_DEVICES='')
for k in ['PYTHONPATH','PYTHONHOME']:env.pop(k,None)
def write(name,v):
 with (dest/name).open('x') as f:json.dump(v,f,indent=2,allow_nan=False);f.write('\n')
def progress(v):
 with (dest/'PROGRESS.jsonl').open('a') as f:f.write(json.dumps(v)+'\n');f.flush();os.fsync(f.fileno())
 print(json.dumps(v),flush=True)
def stage(name,argv,timeout):
 t=time.monotonic();r={'name':name,'argv':argv,'timeout_seconds':timeout,'complete':False};report['stages'].append(r);progress({'stage':name,'status':'started'})
 try:
  with (dest/(name+'.stdout')).open('x') as out,(dest/(name+'.stderr')).open('x') as err:result=subprocess.run(argv,cwd=root,env=env,stdout=out,stderr=err,timeout=timeout)
  r['exit_code']=result.returncode
  if result.returncode:raise RuntimeError(name+' failed; original logs retained')
  r['complete']=True
 finally:r['wall_seconds']=time.monotonic()-t;progress({'stage':name,'complete':r['complete'],'wall_seconds':r['wall_seconds']})
def deadline(*args):raise TimeoutError('continuation setup soft deadline')
signal.signal(signal.SIGALRM,deadline);signal.alarm(1185)
try:
 allowed=os.sched_getaffinity(0);os.sched_setaffinity(0,{max(allowed)})
 python=str(root/'venv/bin/python')
 verify_existing="import importlib.metadata as m,json;v={n:m.version(n) for n in ['numpy','scipy','transformers','threadpoolctl']};e="+repr({k:v for k,v in plan['required_versions'].items() if k!='torch'})+";assert v==e,(v,e);print(json.dumps(v))"
 stage('verify_existing_versions',[python,'-c',verify_existing],30)
 wheel_name='torch-2.10.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl'
 wheel_total=188943803;wheel_expected='ee40b8a4b4b2cf0670c6fd4f35a7ef23871af956fecb238fbf5da15a72650b1d'
 wheel_url='https://download.pytorch.org/whl/cpu/torch-2.10.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl'
 report['official_wheel']={'index':'https://download.pytorch.org/whl/cpu/torch/','index_url':'https://download-r2.pytorch.org/whl/cpu/torch-2.10.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl#sha256='+wheel_expected,'download_url':wheel_url,'expected_sha256':wheel_expected,'bytes':wheel_total,'range_count':8,'index_read_job':'1a29681de0d-d253-1dac','superseded_cancelled_setup_job':'1a2967f2146-d253-1d6b'}
 pieces=dest/'wheel_parts';pieces.mkdir()
 download_start=time.monotonic();part_size=(wheel_total+7)//8;progress_lock=threading.Lock()
 def fetch_part(i):
  t=time.monotonic();start=i*part_size;end=min(wheel_total,(i+1)*part_size)-1;expected='bytes %d-%d/%d'%(start,end,wheel_total);path=pieces/('%02d.part'%i);h=hashlib.sha256();n=0
  request=urllib.request.Request(wheel_url,headers={'Range':'bytes=%d-%d'%(start,end)})
  with urllib.request.urlopen(request,timeout=40) as response,path.open('xb') as out:
   if response.status!=206 or response.headers.get('Content-Range')!=expected:raise ValueError('Range response differs: '+repr((response.status,response.headers.get('Content-Range'),expected)))
   for block in iter(lambda:response.read(65536),b''):
    n+=len(block)
    if n>end-start+1 or time.monotonic()-download_start>650:raise ValueError('Range size or time bound')
    out.write(block);h.update(block)
  if n!=end-start+1:raise ValueError('truncated range')
  result={'part':i,'start':start,'end':end,'bytes':n,'sha256':h.hexdigest(),'wall_seconds':time.monotonic()-t}
  with progress_lock:progress({'stage':'wheel_range','complete':True,**result})
  return result
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
  futures=[pool.submit(fetch_part,i) for i in range(8)]
  report['official_wheel']['parts']=[future.result() for future in futures]
 wheel=dest/wheel_name
 with wheel.open('xb') as out:
  for i in range(8):
   with (pieces/('%02d.part'%i)).open('rb') as source:
    for block in iter(lambda:source.read(1048576),b''):out.write(block)
 actual_wheel=sha(wheel)
 if wheel.stat().st_size!=wheel_total or actual_wheel!=wheel_expected:raise ValueError('official wheel complete hash mismatch')
 report['official_wheel'].update(verified_sha256=actual_wheel,wall_seconds=time.monotonic()-download_start)
 progress({'stage':'official_wheel_complete','sha256':actual_wheel,'wall_seconds':time.monotonic()-download_start})
 stage('install_torch_cpu',[python,'-m','pip','--isolated','install','--no-input','--no-cache-dir','--disable-pip-version-check','--only-binary=:all:','--progress-bar','off','--timeout','45','--retries','1','--index-url','https://pypi.org/simple','--report',str(dest/'TORCH_INSTALL_REPORT.json'),str(wheel),'setuptools==78.1.0','sympy==1.14.0','networkx==3.7','jinja2==3.1.6','mpmath==1.3.0','MarkupSafe==3.0.3'],240)
 verify="import sys,json,importlib.metadata as m;import numpy,scipy,torch,transformers,threadpoolctl;torch.set_num_threads(2);torch.set_num_interop_threads(1);v={n:m.version(n) for n in ['numpy','scipy','torch','transformers','threadpoolctl']};e="+repr(plan['required_versions'])+";assert v==e,(v,e);assert torch.version.cuda is None;assert not torch.cuda.is_initialized();print(json.dumps({'python':sys.version,'versions':v,'torch_cuda':torch.version.cuda,'cuda_initialized':torch.cuda.is_initialized(),'torch_threads':torch.get_num_threads(),'interop_threads':torch.get_num_interop_threads(),'model_loads':0}))"
 stage('verify_cpu_imports',[python,'-c',verify],60)
 report['verified_environment']=json.loads((dest/'verify_cpu_imports.stdout').read_text())
 model=root/'model/pythia-14m';model.mkdir(parents=True,exist_ok=False)
 total=0
 for name,expected in plan['model_files'].items():
  t=time.monotonic();path=model/name;h=hashlib.sha256();size=0
  url='https://huggingface.co/'+plan['model']+'/resolve/'+plan['model_revision']+'/'+name
  cached=root.parent/plan['cached_checkpoint_relative_to_tasks']
  reused=name=='model.safetensors' and cached.is_file() and sha(cached)==expected
  source=cached.open('rb') if reused else urllib.request.urlopen(url,timeout=45)
  with source,path.open('xb') as out:
   for block in iter(lambda:source.read(1048576),b''):
    size+=len(block)
    if size>plan['maximum_model_file_bytes']:raise ValueError('model cap')
    out.write(block);h.update(block)
  total+=size
  if total>plan['maximum_total_model_bytes'] or h.hexdigest()!=expected:raise ValueError('model hash or total cap: '+name)
  report['model_files'][name]={'bytes':size,'sha256':h.hexdigest(),'expected_sha256':expected,'canonical_url':url,'reused_existing_exact_bytes':reused,'wall_seconds':time.monotonic()-t}
  progress({'stage':'model_file','file':name,'bytes':size,'reused':reused})
 report['model_total_bytes']=total
 report['model_relative_directory']='model/pythia-14m';report['python_relative_executable']='venv/bin/python'
 for name,path in [('pypi',root/'PYPI_INSTALL_REPORT.json'),('torch',dest/'TORCH_INSTALL_REPORT.json')]:
  data=json.loads(path.read_text());report[name+'_package_report']={'sha256':sha(path),'installed_packages':[{'name':x['metadata']['name'],'version':x['metadata']['version'],'download_url':x['download_info']['url'],'archive_hashes':x['download_info'].get('archive_info',{}).get('hashes',{})} for x in data['install']]}
 report['complete']=True
except BaseException as e:report['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
finally:
 signal.alarm(0);usage=resource.getrusage(resource.RUSAGE_SELF);child=resource.getrusage(resource.RUSAGE_CHILDREN)
 report.update(wall_seconds=time.monotonic()-started,process_cpu_seconds=time.process_time(),child_cpu_seconds=child.ru_utime+child.ru_stime,peak_child_rss_KiB=child.ru_maxrss,finished_utc=utc(),affinity=sorted(os.sched_getaffinity(0)),nice=os.getpriority(os.PRIO_PROCESS,0))
 write('SETUP_RESULT.json',report)
print(json.dumps({'complete':report['complete'],'error':report.get('error'),'wall_seconds':report['wall_seconds'],'verified_environment':report.get('verified_environment'),'model_files':len(report['model_files']),'model_loads':0}),flush=True)
raise SystemExit(0 if report['complete'] else 1)
