"""One immutable development shard; return every attempt and never select."""
import hashlib,json,os,resource,signal,sys,time,traceback,zipfile
from pathlib import Path
from fractions import Fraction as F

def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def run(payload):
    started,cpu=time.monotonic(),time.process_time();p=payload['protocol'];out=Path.cwd()
    assert not (out/'SHARD_RESULT.zip').exists() and not (out/'SUMMARY.json').exists()
    result=dict(schema='hepta-matched-adam-cloud-shard-v1',completed=False,shard=p['shard'],
        protocol_sha256=pin(canonical(p))['sha256'],new_worlds=0,entropy_calls=0,
        candidate_selection=False,production_adoption=False,attempts=[])
    files={};used=0
    private=out/'_wsp_partial';private.mkdir(exist_ok=False)
    def total_cpu():
        children=resource.getrusage(resource.RUSAGE_CHILDREN)
        return time.process_time()+children.ru_utime+children.ru_stime
    def put(name,raw):
        nonlocal used
        assert name not in files and len(raw)<=4*1024**2
        used+=len(raw);assert used<=32*1024**2
        relative=Path(name);assert not relative.is_absolute() and '..' not in relative.parts
        target=private/relative;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        files[name]=raw
        return dict(file=name,**pin(raw))
    def snapshot():
        result['observed_total_CPU_seconds']=total_cpu()
        result['observed_wall_seconds']=time.monotonic()-started
        data=dict(files);data['SUMMARY.json']=canonical(result)
        data['MANIFEST.json']=canonical({name:pin(raw) for name,raw in data.items()})
        temporary=out/'SHARD_RESULT.tmp.zip'
        with zipfile.ZipFile(temporary,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for name,raw in sorted(data.items()):z.writestr(name,raw)
        with temporary.open('rb') as stream:os.fsync(stream.fileno())
        os.replace(temporary,out/'SHARD_RESULT.zip')
        temp=out/'SUMMARY.tmp.json'
        with temp.open('wb') as stream:
            stream.write(canonical(result));stream.flush();os.fsync(stream.fileno())
        os.replace(temp,out/'SUMMARY.json')
        directory=os.open(out,os.O_RDONLY);os.fsync(directory);os.close(directory)
    put('START.json',canonical(dict(protocol=p,initial_state=result)));snapshot()
    try:
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_CPU,(520,540))
        resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
        def expired(*args):raise TimeoutError('fixed shard wall570')
        signal.signal(signal.SIGALRM,expired);signal.alarm(570)
        signal.signal(signal.SIGXCPU,expired)
        from environment_setup import setup
        result['environment']=setup()
        assert result['environment']['completed'],'isolated environment qualification failed; no scientific work'
        children=resource.getrusage(resource.RUSAGE_CHILDREN)
        own_hard=int(540-children.ru_utime-children.ru_stime)
        assert own_hard>time.process_time()+20,'dependency CPU leaves insufficient cleanup reserve'
        resource.setrlimit(resource.RLIMIT_CPU,(own_hard-20,own_hard))
        result['CPU_budget_enforcement']=dict(aggregate_seconds=540,self_hard_seconds=own_hard,
            self_soft_seconds=own_hard-20,children_CPU_charged=True,cleanup_reserve_seconds=20,
            no_children_after_environment_setup=True)
        import numpy as np
        from threadpoolctl import threadpool_info
        import cloud_features as features
        import matched_adam as adam
        assert np.__version__==p['numpy_version']
        assert pin(canonical(payload['model']))==p['model_canonical_pin']
        result['runtime']=dict(python=sys.version,numpy=np.__version__,threadpools=threadpool_info(),affinity=sorted(os.sched_getaffinity(0)))
        assert all(x['num_threads']==1 for x in result['runtime']['threadpools'])
        result['gradient_qualification']=adam.qualify_gradient(np)
        result['layout147_qualification']=adam.qualify_layout147(np)
        before=time.process_time();a,qualification=features.recover(payload,np)
        qualification['CPU_seconds']=time.process_time()-before;result['feature_qualification']=qualification
        radius=F(p['radius_exact'])
        for arm in p['arms']:
            assert total_cpu()<520,'predeclared shard aggregate CPU reserve exhausted'
            result['current_arm']=arm['id'];result['current_arm_status']='started_not_completed'
            result['unfinished_arm_update_count_interval']=[0,arm['configuration']['rounds']*arm['configuration']['steps_per_round']]
            put(arm['id']+'/INTENT.json',canonical(arm));snapshot()
            problem=adam.SafetyProblem(a,payload['targets'][arm['target_id']],np)
            attempt,theta,actions=adam.optimize(problem,arm['configuration'],radius,np)
            prefix=arm['id']+'/'
            attempt['theta147']=put(prefix+'theta147.f64le',theta.astype('<f8').tobytes())
            attempt['actions']=put(prefix+'actions.u8',actions.tobytes())
            record=put(prefix+'RESULT.json',canonical(attempt))
            result['attempts'].append(dict(id=arm['id'],result=record,cached_gate=attempt['gate'],
                CPU_seconds=attempt['CPU_seconds'],wall_seconds=attempt['wall_seconds'],real_Adam_updates=attempt['real_Adam_updates']))
            result['current_arm_status']='completed';result['unfinished_arm_update_count_interval']=[0,0];snapshot()
            print(json.dumps(dict(shard=p['shard'],arm=arm['id'],completed=True,cached_gate_passed=attempt['gate']['passed'],CPU_seconds=attempt['CPU_seconds'])),flush=True)
        assert len(result['attempts'])==len(p['arms']);result['completed']=True
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        children=resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(CPU_seconds=time.process_time()+children.ru_utime+children.ru_stime,
            worker_CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        put('PROTOCOL.json',canonical(p));snapshot()
    print(json.dumps(dict(completed=result['completed'],shard=p['shard'],CPU_seconds=result['CPU_seconds'],wall_seconds=result['wall_seconds'])),flush=True)
    return result
