from pathlib import Path
import hashlib,importlib.metadata,json,os,platform,sys,time,traceback
root=Path(sys.argv[1]);source=Path(sys.argv[2]);model=Path(sys.argv[3])
started=time.monotonic()
report={'schema':'pft.physical-path-floor.selected-environment-preflight.v1','complete':False,
        'source_commit':'4e434a54af16801763835e65979decbad6fe69e0',
        'real_npz_members_read':0,'model_loads':0,'model_forwards':0,'owner_dispatches':0}
try:
    before=hashlib.sha256((source/'SOURCE_FREEZE.json').read_bytes()).hexdigest()
    if before!='2b8a4f34406dc8dd622189da1a4d12ab8ba9e66031739a8c63b7c90729b413bc':
        raise ValueError('authoritative freeze differs')
    review=json.loads((source/'ROOT_SOURCE_REVIEW.json').read_text())
    if review['accepted_for_registered_preparation'] is not True or review['source_freeze_sha256']!=before:
        raise ValueError('independent review/source identity mismatch')
    expected={'numpy':'2.3.5','scipy':'1.17.0','torch':'2.10.0+cpu','transformers':'4.57.3','threadpoolctl':'3.6.0'}
    versions={name:importlib.metadata.version(name) for name in expected}
    if versions!=expected:raise ValueError('existing environment versions differ')
    sys.path.insert(0,str(source))
    import run_local_stage as L
    from threadpoolctl import threadpool_info,threadpool_limits
    freeze,freeze_sha=L.check_freeze(model)
    if freeze_sha!=before:raise ValueError('freeze changed during preflight')
    with threadpool_limits(limits=2):
        pools=threadpool_info()
        if any(pool['num_threads']!=2 for pool in pools):raise ValueError('BLAS thread admission differs')
    cgroup_raw=Path('/proc/self/cgroup').read_text()
    relative=next(line.split(':',2)[2] for line in cgroup_raw.splitlines() if line.startswith('0::'))
    cg=Path('/sys/fs/cgroup')/relative.lstrip('/')
    cpu=(cg/'cpu.max').read_text().strip()
    memory=(cg/'memory.max').read_text().strip()
    nice=os.getpriority(os.PRIO_PROCESS,0)
    period=cpu.split()
    if len(period)!=2 or period[0]=='max' or int(period[0])!=int(period[1]):
        raise ValueError('actual cgroup CPU quota is not 100 percent')
    if memory!='1073741824' or nice!=15:raise ValueError('actual memory or nice differs')
    disk=os.statvfs(root)
    if disk.f_bavail*disk.f_frsize<64*1024*1024:raise ValueError('insufficient isolated output storage')
    if (root/'prepared_v1').exists():raise ValueError('prepare output already exists')
    report.update(complete=True,versions=versions,python=sys.version,python_executable=sys.executable,
        compiler=platform.python_compiler(),source_freeze_sha256=freeze_sha,
        frozen_source_files=len(freeze['files']),frozen_inputs=len(freeze['input_files']),
        model_files=len(freeze['model']),threadpools=pools,
        resource_observation={'cpu_max':cpu,'memory_max':memory,'nice':nice,'cgroup':relative,
                              'disk_available_bytes':disk.f_bavail*disk.f_frsize},
        torch_imported='torch' in sys.modules,transformers_imported='transformers' in sys.modules)
except BaseException as error:
    report.update(error=repr(error),traceback=traceback.format_exc())
finally:
    report['wall_seconds']=time.monotonic()-started
    with (root/'PREFLIGHT_RESULT.json').open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps({'complete':report['complete'],'wall_seconds':report['wall_seconds'],
                      'error':report.get('error'),'resource':report.get('resource_observation')}),flush=True)
if not report['complete']:raise SystemExit(1)
