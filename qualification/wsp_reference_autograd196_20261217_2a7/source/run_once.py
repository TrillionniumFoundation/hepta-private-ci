"""One claim, one fixed training trajectory, then one frozen-endpoint review."""
import argparse,hashlib,importlib.util,json,os,resource,signal,subprocess,sys,time,traceback
from pathlib import Path

THREAD_KEYS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
def digest(b):return hashlib.sha256(b).hexdigest()
def put(path,value):
    with path.open('xb') as f:f.write(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n')
def bind_inputs(root):
    result=[]
    for item in json.loads((root/'INPUT_MANIFEST.json').read_bytes())['files']:
        p=root/'inputs'/item['path']
        if not p.resolve().is_relative_to((root/'inputs').resolve()):raise ValueError('input path escaped')
        b=p.read_bytes()
        if len(b)!=item['bytes'] or digest(b)!=item['sha256']:raise ValueError('input binding mismatch')
        result.append({k:item[k] for k in ('path','role','bytes','sha256')})
    return result
def child(root,name,protocol_hash,timeout,out):
    cmd=[sys.executable,str(root/'source'/name),'--root',str(root),'--protocol-sha256',protocol_hash]
    began=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN);timed_out=False
    with (out/(name+'.stdout.log')).open('xb') as stdout,(out/(name+'.stderr.log')).open('xb') as stderr:
        proc=subprocess.Popen(cmd,cwd=root,env=os.environ.copy(),stdout=stdout,stderr=stderr,start_new_session=True)
        try:code=proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out=True;os.killpg(proc.pid,signal.SIGKILL);code=proc.wait()
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    return {'entry':name,'returncode':code,'timed_out':timed_out,'limit_seconds':timeout,
            'wall_seconds':time.monotonic()-began,'user_cpu_seconds':after.ru_utime-before.ru_utime,
            'system_cpu_seconds':after.ru_stime-before.ru_stime,'children_max_rss_kib':after.ru_maxrss}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--protocol-sha256',required=True);args=ap.parse_args()
    root=Path(args.root).resolve()
    for key in THREAD_KEYS:os.environ[key]='1'
    os.environ['PYTHONHASHSEED']='0'
    from support import read_protocol
    protocol=read_protocol(root,args.protocol_sha256)
    missing=[name for name in ('numpy','torch','threadpoolctl') if importlib.util.find_spec(name) is None]
    if missing:raise RuntimeError('dependency admission failed before science claim: '+','.join(missing))
    binding=bind_inputs(root);out=root/'output';out.mkdir(exist_ok=False)
    put(out/'CLAIM.json',{'protocol_sha256':args.protocol_sha256,'epoch_ns':time.time_ns(),'pid':os.getpid(),
        'attempt':1,'resume':False,'input_hashing_is_transport_only':True})
    put(out/'INPUT_BINDING_BEFORE.json',binding)
    began=time.monotonic();runs=[]
    try:
        runs.append(child(root,'train_autograd.py',args.protocol_sha256,protocol['training_timeout_seconds'],out))
        if runs[-1]['returncode']!=0:raise RuntimeError('training child failed; no endpoint substitution')
        remaining=protocol['science_timeout_seconds']-(time.monotonic()-began)
        if remaining<=0:raise TimeoutError('science wall budget exhausted before verification')
        runs.append(child(root,'verify_original.py',args.protocol_sha256,remaining,out))
        if runs[-1]['returncode']!=0:raise RuntimeError('verification child failed')
        final=json.loads((out/'verification/RESULT.json').read_bytes())
        result={'status':'completed','gate_pass':final['bp_gate_pass']}
    except BaseException as exc:result={'status':'failed','error':repr(exc),'traceback':traceback.format_exc()}
    result.update(children=runs,science_wall_seconds=time.monotonic()-began,one_attempt=True,
        protocol_sha256=args.protocol_sha256,new_worlds=0,network_access_required=False)
    try:
        after=bind_inputs(root);put(out/'INPUT_BINDING_AFTER.json',after)
        if after!=binding:raise ValueError('input identities changed during science')
        result['inputs_unchanged']=True
    except BaseException as exc:result.update(status='failed',input_binding_error=repr(exc))
    put(out/'RESULT.json',result)
    files=[]
    for p in sorted(out.rglob('*')):
        if p.is_file():
            b=p.read_bytes();files.append({'path':str(p.relative_to(out)),'bytes':len(b),'sha256':digest(b)})
    put(out/'OUTPUT_MANIFEST.json',{'files':files,'self_excluded':True})
    print(json.dumps({'status':result['status'],'gate_pass':result.get('gate_pass'),'output':str(out)}),flush=True)
    return 0 if result['status']=='completed' else 1

if __name__=='__main__':sys.exit(main())
