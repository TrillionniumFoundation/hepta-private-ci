"""One task-owned exact CPU environment; official packages and pinned model bytes."""
from pathlib import Path
import datetime,hashlib,json,os,resource,shutil,signal,subprocess,sys,time,traceback,urllib.request
root=Path(__file__).resolve().parent
plan=json.loads((root/'SETUP_PLAN.json').read_text())
started=time.monotonic()
utc=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda:source.read(1048576),b''):h.update(block)
    return h.hexdigest()
def write(name,value):
    with (root/name).open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
write('SETUP_STARTED.json',{'schema':'pft.cpu-setup-start.v1','utc':utc(),'setup_source_sha256':sha(Path(__file__)),'plan_sha256':sha(root/'SETUP_PLAN.json'),'model_loads':0,'scientific_runs':0})
report={'schema':'pft.isolated-cpu-setup-result.v1','complete':False,'stages':[],'model_files':{},'system_modified':False,'existing_envs_modified':False,'GPU_requested':False,'model_loads':0,'model_forwards':0,'scientific_runs':0,'started_utc':utc(),'setup_source_sha256':sha(Path(__file__)),'plan_sha256':sha(root/'SETUP_PLAN.json')}
env=dict(os.environ,PIP_CONFIG_FILE=os.devnull,PIP_DISABLE_PIP_VERSION_CHECK='1',PYTHONNOUSERSITE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',CUDA_VISIBLE_DEVICES='')
env.pop('PYTHONPATH',None)
env.pop('PYTHONHOME',None)
def progress(value):
    with (root/'SETUP_PROGRESS.jsonl').open('a') as f:f.write(json.dumps(value)+'\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(value),flush=True)
def stage(name,argv,timeout):
    t=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
    record={'name':name,'argv':argv,'started_utc':utc(),'complete':False}
    report['stages'].append(record);progress({'stage':name,'status':'started'})
    try:
        with (root/(name+'.stdout')).open('x') as out,(root/(name+'.stderr')).open('x') as err:
            result=subprocess.run(argv,cwd=root,env=env,stdout=out,stderr=err,timeout=timeout)
        record['exit_code']=result.returncode
        if result.returncode:raise RuntimeError(name+' failed; retained original stdout/stderr')
        record['complete']=True
    finally:
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(wall_seconds=time.monotonic()-t,child_cpu_seconds=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime),finished_utc=utc())
        progress({'stage':name,'status':'complete' if record['complete'] else 'failed','wall_seconds':record['wall_seconds']})
def timeout_handler(*args):raise TimeoutError('isolated setup soft deadline')
signal.signal(signal.SIGALRM,timeout_handler);signal.alarm(plan['maximum_setup_seconds'])
try:
    os.nice(10)
    allowed=os.sched_getaffinity(0);os.sched_setaffinity(0,{max(allowed)})
    venv=root/'venv'
    if venv.exists():raise ValueError('new isolated venv already exists; no blind setup replay')
    stage('create_venv',[plan['python_executable'],'-m','venv',str(venv)],60)
    python=str(venv/'bin/python')
    shared=[python,'-m','pip','--isolated','install','--no-input','--no-cache-dir','--disable-pip-version-check','--only-binary=:all:','--progress-bar','off']
    stage('install_numerics_transformers',shared+['--index-url','https://pypi.org/simple','--report',str(root/'PYPI_INSTALL_REPORT.json'),'numpy==2.3.5','scipy==1.17.0','transformers==4.57.3','threadpoolctl==3.6.0'],360)
    stage('install_torch_cpu',shared+['--index-url','https://download.pytorch.org/whl/cpu','--report',str(root/'TORCH_INSTALL_REPORT.json'),'torch==2.10.0+cpu'],360)
    verify="import json,sys,importlib.metadata as m;import numpy,scipy,torch,transformers,threadpoolctl;torch.set_num_threads(2);torch.set_num_interop_threads(1);names=['numpy','scipy','torch','transformers','threadpoolctl'];v={n:m.version(n) for n in names};expected="+repr(plan['required_versions'])+";assert v==expected,(v,expected);assert torch.version.cuda is None;assert not torch.cuda.is_initialized();print(json.dumps({'python':sys.version,'versions':v,'torch_cuda':torch.version.cuda,'cuda_initialized':torch.cuda.is_initialized(),'torch_threads':torch.get_num_threads(),'interop_threads':torch.get_num_interop_threads(),'model_loads':0}))"
    stage('verify_cpu_imports',[python,'-c',verify],60)
    report['verified_environment']=json.loads((root/'verify_cpu_imports.stdout').read_text())
    model=root/'model/pythia-14m';model.mkdir(parents=True,exist_ok=False)
    total=0
    for name,expected in plan['model_files'].items():
        t=time.monotonic();dest=model/name;h=hashlib.sha256();size=0
        origin='https://huggingface.co/'+plan['model']+'/resolve/'+plan['model_revision']+'/'+name
        cached=root.parent/plan['cached_checkpoint_relative_to_tasks']
        reused=name=='model.safetensors' and cached.is_file() and sha(cached)==expected
        source=cached.open('rb') if reused else urllib.request.urlopen(origin,timeout=45)
        with source,(dest.open('xb')) as out:
            for block in iter(lambda:source.read(1048576),b''):
                size+=len(block)
                if size>plan['maximum_model_file_bytes']:raise ValueError('model file cap exceeded')
                out.write(block);h.update(block)
        total+=size
        if total>plan['maximum_total_model_bytes'] or h.hexdigest()!=expected:raise ValueError('pinned model hash or total cap differs: '+name)
        report['model_files'][name]={'bytes':size,'sha256':h.hexdigest(),'expected_sha256':expected,'canonical_url':origin,'reused_existing_exact_bytes':reused,'wall_seconds':time.monotonic()-t}
        progress({'stage':'model_file','file':name,'bytes':size,'reused':reused})
    reports={}
    for name in ['PYPI_INSTALL_REPORT.json','TORCH_INSTALL_REPORT.json']:
        data=json.loads((root/name).read_text())
        reports[name]={'sha256':sha(root/name),'installed_packages':[{'name':item['metadata']['name'],'version':item['metadata']['version'],'download_url':item['download_info']['url'],'archive_hashes':item['download_info'].get('archive_info',{}).get('hashes',{})} for item in data['install']]}
    report['package_install_reports']=reports;report['model_total_bytes']=total
    report['model_relative_directory']='model/pythia-14m';report['python_relative_executable']='venv/bin/python'
    report['complete']=True
except BaseException as error:
    report['error']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
finally:
    signal.alarm(0)
    usage=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
    report.update(wall_seconds=time.monotonic()-started,process_cpu_seconds=time.process_time(),child_cpu_seconds=children.ru_utime+children.ru_stime,peak_self_rss_KiB=usage.ru_maxrss,peak_child_rss_KiB=children.ru_maxrss,finished_utc=utc(),affinity=sorted(os.sched_getaffinity(0)),nice=os.getpriority(os.PRIO_PROCESS,0))
    write('SETUP_RESULT.json',report)
print(json.dumps({'complete':report['complete'],'error':report.get('error'),'wall_seconds':report['wall_seconds'],'verified_environment':report.get('verified_environment'),'model_files':len(report['model_files']),'model_loads':0}),flush=True)
raise SystemExit(0 if report['complete'] else 1)
