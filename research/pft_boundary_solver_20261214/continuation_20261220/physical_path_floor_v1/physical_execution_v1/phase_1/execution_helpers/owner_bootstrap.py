from pathlib import Path
import hashlib,json,os,platform,sys,time,traceback
data=json.load(sys.stdin);started=time.monotonic()
root=Path.home()/'HeptaRuntimeTasks'/data['task_name']
root.mkdir(parents=True,exist_ok=False)
def put(path,value):
    with path.open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
report={'schema':'pft.physical-path-floor.owner-source-staging.v1','complete':False,'host_alias':data['host'],
        'owner_id':data['owner_id'],'root':str(root),'source_commit':data['source_commit'],
        'published_input_manifest_commit':data['published_input_manifest_commit'],
        'manifest_sha256':data['manifest_sha256'],'scientific_owner_jobs':0,'model_calls':0,'array_arithmetic_calls':0,
        'files':[],'python':sys.version,'hostname':platform.node(),'executable':sys.executable}
put(root/'STAGING_STARTED.json',{'owner_id':data['owner_id'],'source_commit':data['source_commit'],'started_unix':time.time(),'pid':os.getpid()})
put(root/'HARDWARE_ADMISSION.json',data['hardware'])
try:
    cg_rel=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    cg=Path('/sys/fs/cgroup')/cg_rel.lstrip('/')
    resources={'cpu_max':(cg/'cpu.max').read_text().strip(),'memory_max':(cg/'memory.max').read_text().strip(),'nice':os.getpriority(os.PRIO_PROCESS,0)}
    if resources!={'cpu_max':'100000 100000','memory_max':'268435456','nice':15}:
        raise ValueError('external owner resource admission differs')
    disk=os.statvfs(root)
    if disk.f_bavail*disk.f_frsize<64*1024*1024:raise ValueError('insufficient isolated owner storage')
    for row in data['files']:
        raw=row['content'].encode()
        if hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('source/input/request transport bytes differ')
        path=root/row['name']
        with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        if hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('source/input/request readback differs')
        report['files'].append({'name':row['name'],'bytes':len(raw),'sha256':row['sha256']})
    packet=json.loads((root/'INPUT.json').read_text())
    request=json.loads((root/'phase_1_request.json').read_text())
    if packet['owner_id']!=data['owner_id'] or packet['source_commit']!=data['source_commit'] or request['phase']!=1:
        raise ValueError('owner packet identity differs')
    report.update(complete=True,resources_observed=resources,disk_available_bytes=disk.f_bavail*disk.f_frsize,
                  source_input_request_unmodified=True)
except BaseException as error:report.update(error=repr(error),traceback=traceback.format_exc())
finally:
    report['wall_seconds']=time.monotonic()-started
    put(root/'STAGING_RESULT.json',report)
    print(json.dumps({'complete':report['complete'],'owner_id':data['owner_id'],'root':str(root),'error':report.get('error')}),flush=True)
if not report['complete']:raise SystemExit(1)
