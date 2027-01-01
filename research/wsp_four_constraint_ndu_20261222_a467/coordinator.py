"""Two bounded children; each frozen identity runs once, with no automatic retry."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import hashlib,json,os,subprocess,sys,time
HERE=Path(__file__).resolve().parent
def main(expected):
    start,cpu=time.monotonic(),time.process_time();raw=(HERE/'PROTOCOL.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==expected
    p=json.loads(raw)
    for name,i in p['files'].items():
        b=(HERE/name).read_bytes();assert len(b)==i['bytes'] and hashlib.sha256(b).hexdigest()==i['sha256']
    (HERE/'launch_logs').mkdir(exist_ok=False)
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    def run(i,job):
        with (HERE/'launch_logs'/(job['id']+'.stdout')).open('xb') as out,(HERE/'launch_logs'/(job['id']+'.stderr')).open('xb') as err:
            completed=subprocess.run([sys.executable,'-B',str(HERE/'worker.py'),str(i),expected],cwd=HERE,env=env,
                                     stdout=out,stderr=err,timeout=630)
        f=HERE/'results'/job['id']/'RESULT.json';r=json.loads(f.read_bytes()) if f.exists() else {}
        result={'id':job['id'],'exit_code':completed.returncode,'completed':r.get('completed',False),
                'closed':r.get('result',{}).get('closed_to_declared_tolerance'),
                'CPU_seconds':r.get('CPU_seconds'),'wall_seconds':r.get('wall_seconds'),
                'result_sha256':hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None}
        print(json.dumps(result),flush=True);return result
    results=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks=[pool.submit(run,i,job) for i,job in enumerate(p['jobs'])]
        for f in as_completed(tasks):results.append(f.result())
    result={'protocol_sha256':expected,'children':results,'all_completed':all(r['completed'] for r in results),
            'wall_seconds':time.monotonic()-start,'coordinator_CPU_seconds':time.process_time()-cpu,
            'aggregate_child_CPU_seconds':sum(r['CPU_seconds'] or 0 for r in results),'automatic_retry':False}
    with (HERE/'EPOCH_RESULT.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(result),flush=True)
    if not result['all_completed']:raise RuntimeError('one or more frozen cases incomplete')
if __name__=='__main__':main(sys.argv[1])
