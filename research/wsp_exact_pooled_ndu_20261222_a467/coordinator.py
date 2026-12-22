"""Bounded one-shot execution; retain failures without automatic reruns."""
from pathlib import Path
import hashlib,json,os,resource,subprocess,sys,time,traceback
HERE=Path(__file__).resolve().parent

def save(path,data):
    used=sum(p.stat().st_size for p in HERE.rglob('*') if p.is_file())
    if len(data)>4*1024**2 or used+len(data)>64*1024**2:
        raise ValueError('pre-write output byte admission')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())

def main(expected):
    start,cpu=time.monotonic(),time.process_time()
    raw=(HERE/'PROTOCOL.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==expected
    proto=json.loads(raw)
    result={'completed':False,'protocol_sha256':expected,'children':[],
            'model_forwards':0,'gradient_steps':0,'weight_edits':0,'new_worlds':0}
    try:
        for i,job in enumerate(proto['jobs']):
            if time.monotonic()-start>1560:raise TimeoutError('epoch dispatch deadline')
            try:
                p=subprocess.run([sys.executable,str(HERE/'worker.py'),str(i),expected],
                    cwd=HERE,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),
                    stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=125)
                stdout,stderr,code=p.stdout,p.stderr,p.returncode
            except subprocess.TimeoutExpired as exc:
                stdout,stderr,code=exc.stdout or b'',exc.stderr or b'',None
            folder=HERE/'results'/job['id']
            for name,data in [('stdout.txt',stdout),('stderr.txt',stderr)]:
                assert len(data)<=1024**2
                save(folder/name,data)
            path=folder/'RESULT.json'
            status=json.loads(path.read_bytes()) if path.exists() else {'completed':False}
            result['children'].append({'job':job,'exit_code':code,'completed':status['completed'],
                'result_sha256':hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None,
                'CPU_seconds':status.get('CPU_seconds'),'wall_seconds':status.get('wall_seconds')})
            print(json.dumps(result['children'][-1]),flush=True)
            if code!=0 or not status['completed']:break
        result['completed']=len(result['children'])==len(proto['jobs']) and all(x['completed'] for x in result['children'])
    except BaseException as exc:
        result.update(error=repr(exc),traceback=traceback.format_exc())
    finally:
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(coordinator_CPU_seconds=time.process_time()-cpu,
            aggregate_child_CPU_seconds=usage.ru_utime+usage.ru_stime,
            wall_seconds=time.monotonic()-start)
        save(HERE/'EPOCH_RESULT.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
        print(json.dumps(result),flush=True)
    assert result['completed'],'failed epoch retained without automatic retry'

if __name__=='__main__':main(sys.argv[1])
