"""Bounded stdlib launch envelope. Run only after one frozen root/peer review."""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,os,re,resource,signal,stat,subprocess,sys,time,zipfile
def digest(data):return hashlib.sha256(data).hexdigest()
def write(path,value):
    with path.open('xb') as f:
        f.write((json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
def duration_us(value):
    units={'us':1,'ms':1000,'s':1000000,'min':60000000,'h':3600000000}
    tokens=re.findall(r'([0-9]+)(us|ms|min|s|h)',value)
    if ''.join(n+u for n,u in tokens)!=value.replace(' ',''):raise RuntimeError('SYSTEMD_DURATION_FORMAT:'+value)
    return sum(int(n)*units[u] for n,u in tokens)
def verify_systemd_envelope(root,protocol):
    envelope=protocol['systemd_envelope'];unit=envelope['unit']
    if unit!='hepta-wsp-pocket4-six-forward-20261218-6016-v1.service':raise RuntimeError('SYSTEMD_UNIT_PIN')
    names=['Id','Type','ExitType','RemainAfterExit','RuntimeMaxUSec','MemoryMax','CPUQuotaPerSecUSec',
           'Nice','KillMode','TimeoutStopUSec','SendSIGKILL','KillSignal','FinalKillSignal','MainPID','ControlGroup']
    argv=['/usr/bin/systemctl','--user','show',unit,'--no-pager','--property='+','.join(names)]
    result=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          text=True,timeout=5,env={**os.environ,'LC_ALL':'C','SYSTEMD_PAGER':''})
    raw={}
    for line in result.stdout.splitlines():
        name,sep,value=line.partition('=')
        if not sep or name in raw:raise RuntimeError('SYSTEMD_PROPERTY_FORMAT')
        raw[name]=value
    record={'argv':argv,'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,
            'properties':raw,'main_pid':os.getpid(),'cgroup_file':Path('/proc/self/cgroup').read_text()}
    write(root/'SYSTEMD_ENVELOPE_OBSERVED.json',record)
    if result.returncode!=0 or set(raw)!=set(names):raise RuntimeError('SYSTEMD_PROPERTIES_UNAVAILABLE')
    exact={'Id':unit,'Type':'exec','ExitType':'main','RemainAfterExit':'no','MemoryMax':'8589934592',
           'Nice':'10','KillMode':'control-group','SendSIGKILL':'yes','KillSignal':'15','FinalKillSignal':'9',
           'MainPID':str(os.getpid())}
    if any(raw[k]!=v for k,v in exact.items()):raise RuntimeError('SYSTEMD_PROPERTY_MISMATCH')
    if duration_us(raw['RuntimeMaxUSec'])!=330000000 or duration_us(raw['TimeoutStopUSec'])!=5000000 or duration_us(raw['CPUQuotaPerSecUSec'])!=1000000:raise RuntimeError('SYSTEMD_DURATION_OR_CPU_QUOTA_MISMATCH')
    groups=[line.split(':',2)[2] for line in record['cgroup_file'].splitlines() if line.startswith('0::')]
    if groups!=[raw['ControlGroup']] or not raw['ControlGroup'].endswith('/'+unit):raise RuntimeError('SYSTEMD_CGROUP_IDENTITY')
    return record
def main():
    start=time.monotonic()
    inherited_cpu_soft,inherited_cpu_hard=resource.getrlimit(resource.RLIMIT_CPU)
    if inherited_cpu_hard!=resource.RLIM_INFINITY and inherited_cpu_hard<245:
        raise RuntimeError('INHERITED_CPU_HARD_LIMIT_BELOW_WORKER_BUDGET')
    parser=argparse.ArgumentParser();parser.add_argument('--bundle',required=True);parser.add_argument('--bundle-sha256',required=True);parser.add_argument('--run-root',required=True);a=parser.parse_args()
    p=Path(a.bundle);s=p.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>1024*1024:raise RuntimeError('BUNDLE_REGULAR_SIZE')
    raw=p.read_bytes()
    if digest(raw)!=a.bundle_sha256:raise RuntimeError('BUNDLE_HASH')
    root=Path(a.run_root);root.mkdir(mode=0o700,parents=False,exist_ok=False)
    source=root/'source';source.mkdir(mode=0o700)
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!={'probe_worker.py','PROTOCOL_FROZEN.json'}:raise RuntimeError('BUNDLE_MEMBERS')
        if sum(x.file_size for x in z.infolist())>256*1024:raise RuntimeError('BUNDLE_EXPANSION')
        for name in names:
            info=z.getinfo(name)
            if stat.S_ISLNK(info.external_attr>>16) or PurePosixPath(name).is_absolute():raise RuntimeError('BUNDLE_PATH')
            (source/name).write_bytes(z.read(name));(source/name).chmod(0o400)
    protocol_path=source/'PROTOCOL_FROZEN.json';pb=protocol_path.read_bytes();protocol=json.loads(pb)
    if protocol.get('review_state')!='FROZEN_APPROVED':raise RuntimeError('NOT_REVIEWED')
    worker=source/'probe_worker.py'
    if digest(worker.read_bytes())!=protocol['worker_sha256']:raise RuntimeError('WORKER_PIN')
    if protocol['budget']['worker_wall_seconds']!=300:raise RuntimeError('UNREVIEWED_WALL_BUDGET')
    # Actual manager and cgroup readback happens before any worker or model import.
    # ExitType=main + RemainAfterExit=no retires this service on supervisor exit;
    # KillMode=control-group then covers descendants that changed session/group.
    try:envelope=verify_systemd_envelope(root,protocol)
    except BaseException as exc:
        write(root/'LAUNCH_REJECTED_BEFORE_WORKER.json',{'schema':'hepta.pocket4.systemd-preflight-rejection.v1',
              'worker_processes_started':0,'model_forwards':0,'error_type':type(exc).__name__,'error':str(exc)})
        raise
    env=dict(os.environ)
    env.update({'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1',
                'TOKENIZERS_PARALLELISM':'false','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1',
                'HF_DATASETS_OFFLINE':'1','USE_TF':'0','PYTHONDONTWRITEBYTECODE':'1',
                'CUDA_VISIBLE_DEVICES':'','HIP_VISIBLE_DEVICES':'','ROCR_VISIBLE_DEVICES':''})
    request={'schema':'hepta.pocket4.six-forward-launch.v1','bundle_sha256':a.bundle_sha256,
             'protocol_sha256':digest(pb),'worker_sha256':digest(worker.read_bytes()),'run_root':str(root),
             'budget':protocol['budget'],'launch_count':1,'new_key_retry_allowed':False,
             'systemd_unit':protocol['systemd_envelope']['unit'],
             'systemd_observed_sha256':digest((root/'SYSTEMD_ENVELOPE_OBSERVED.json').read_bytes())}
    write(root/'LAUNCH_STARTED.json',request)
    out=open(root/'stdout.log','xb');err=open(root/'stderr.log','xb')
    args=[protocol['python'],'-I',str(worker),'--protocol',str(protocol_path),
          '--protocol-sha256',digest(pb),'--output',str(root/'output')]
    proc=None;timed_out=False;failure=None;code=None
    try:
        proc=subprocess.Popen(args,cwd=source,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
        # Lower only the supervisor after the worker has inherited the original hard limit.
        resource.setrlimit(resource.RLIMIT_CPU,(10,15))
        write(root/'CHILD_STARTED.json',{'pid':proc.pid,'protocol_sha256':digest(pb)})
        try:code=proc.wait(timeout=protocol['budget']['worker_wall_seconds'])
        except subprocess.TimeoutExpired:
            timed_out=True;os.killpg(proc.pid,signal.SIGTERM)
            try:code=proc.wait(timeout=3)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);code=proc.wait(timeout=3)
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc)}
        if proc is not None and proc.poll() is None:
            os.killpg(proc.pid,signal.SIGKILL);code=proc.wait(timeout=3)
    finally:
        out.close();err.close()
        result_path=root/'output'/'RESULT.json'
        result=json.loads(result_path.read_text()) if result_path.is_file() else None
        receipt={**request,'status':'COMPLETED' if code is not None and not timed_out and failure is None else 'FAILED_OR_TIMED_OUT',
                 'worker_exit_code':code,'timed_out':timed_out,'launch_failure':failure,
                 'elapsed_wall_seconds':time.monotonic()-start,'worker_result_present':result is not None,
                 'worker_passed':result.get('passed',False) if result else False,
                 'worker_counts':result.get('counts') if result else None,
                 'worker_result_sha256':digest(result_path.read_bytes()) if result else None}
        write(root/'EXECUTION_RECEIPT.json',receipt)
        files=[]
        for q in sorted(root.rglob('*')):
            if q.is_file():
                b=q.read_bytes();files.append({'path':str(q.relative_to(root)),'bytes':len(b),'sha256':digest(b)})
        write(root/'ALL_EVIDENCE_MANIFEST.json',{'schema':'hepta.pocket4.six-forward-evidence.v1','files':files})
        archive=Path(str(root)+'.private.zip')
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for q in sorted(root.rglob('*')):
                if q.is_file():z.write(q,str(q.relative_to(root)))
        archive_receipt={'path':str(archive),'bytes':archive.stat().st_size,'sha256':digest(archive.read_bytes()),'members':len(files)+1}
        write(root/'ARCHIVE_RECEIPT.json',archive_receipt)
        print(json.dumps({'execution':receipt,'archive':archive_receipt}),flush=True)
    return 0 if code==0 and receipt['worker_passed'] and not timed_out and failure is None else 1
if __name__=='__main__':raise SystemExit(main())
