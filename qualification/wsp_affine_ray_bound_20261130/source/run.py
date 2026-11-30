"""One fixed-ray, bound-only comparison on an authenticated prior frontier."""
from fractions import Fraction
import ctypes
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback


def enc(x):
    if isinstance(x,Fraction):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {str(k):enc(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [enc(v) for v in x]
    return x


def write(path,raw):
    if not isinstance(raw,bytes):raw=(json.dumps(enc(raw),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    start=time.monotonic();protocol_path,protocol_sha,input_path,out_path=sys.argv[1:]
    raw=Path(protocol_path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=protocol_sha:raise ValueError('frozen protocol')
    p=json.loads(raw)
    if p['status']!='FROZEN_FOR_ONE_LOCAL_STUDY':raise ValueError('protocol status')
    out=Path(out_path);out.mkdir(parents=True,exist_ok=False)
    denied={'socket.connect','socket.bind','socket.getaddrinfo','subprocess.Popen','os.system','os.posix_spawn','os.fork','pty.spawn'}
    def audit(event,args):
        if event in denied:raise RuntimeError('NO_NETWORK_OR_SPAWN:'+event)
    sys.addaudithook(audit)
    work={'original_frame_headers_authenticated':0,'original_selected_frame_arrays_read':0,
          'exact_affine_envelopes_attempted':0,'exact_affine_envelopes_completed':0,
          'coefficient_worlds_retained':0,
          'original_graph_validations':0,'literal49_incumbent_replays':0,
          'new_point_evaluations':0,'hidden_forwards':0,'neural_gradients':0,'parameter_writes':0,
          'fresh_worlds':0,'entropy_draws':0}
    result={'schema':'hepta-correlated-f64-ray-bound-v1','status':'FAILED','work':work,'intervals':[],
            'source_numeric_contract_conditional':True,'four_ray_global_optimum_claimed':False,
            'global147_optimum_claimed':False,'candidate_selection':False,'production_adoptions':0}
    ledger=(out/'PREFIX.jsonl').open('xb')
    def event(stage,**fields):
        ledger.write((json.dumps(enc(dict(stage=stage,work=dict(work),**fields)),sort_keys=True,allow_nan=False)+'\n').encode())
        ledger.flush();os.fsync(ledger.fileno())
    def budget():
        usage=resource.getrusage(resource.RUSAGE_SELF)
        if usage.ru_utime+usage.ru_stime>110 or time.monotonic()-start>130:raise TimeoutError('frozen bound-only budget')
        if sum(x.stat().st_size for x in out.iterdir() if x.is_file())>29<<20:raise OverflowError('science artifact reserve')
    try:
        import numpy as np
        import affine_envelope as A
        import ray_interval as R
        import ordered_dp as D
        import exact_dag_certificate as exact
        import read_originals as I
        for n,pin in p['source_files'].items():I.checked(Path(protocol_path).parent/n,pin)
        inputs=json.loads(I.checked(input_path,p['input_config']))
        if ctypes.CDLL(None).fegetround()!=0 or float.fromhex('0x1p-1022')*.5!=float.fromhex('0x0.8p-1022'):
            raise ValueError('RN and gradual scalar underflow required')
        if np.__version__!=p['numpy_version'] or len(os.sched_getaffinity(0))!=1:
            raise ValueError('one-core original NumPy profile')
        result['runtime']={'python':sys.version,'numpy':np.__version__,'affinity':sorted(os.sched_getaffinity(0))}
        parent,endpoints,worlds,old,points=I.load(inputs,p,work);ray=p['ray_index']
        if type(ray) is not int or not 0<=ray<4:raise ValueError('one frozen ray')
        result['ray_index']=ray;result['old_frontier']=old
        selected=[x for x in old['pending'] if x['ray']==ray]
        if len(selected)!=p['expected_intervals']:raise ValueError('fixed interval count')
        coefficients=[];offsets=[0];result['coefficient_archives']=[]
        for w in worlds:
            budget();g,h,score=w['graph'],w['h'],w['scores'];masks=np.asarray(g['masks'],dtype=bool)
            old_actions=np.where(masks,score,-np.inf).argmax(1).tolist()
            exact.validate(g,old_actions,old_actions);work['original_graph_validations']+=1
            replay,_=R.score_box(h,parent[:3],parent[:3],score[:,(0,4,5)],work,budget)
            if replay.tobytes()!=score.tobytes():raise ValueError('literal49 versus original strict score words')
            work['literal49_incumbent_replays']+=1
            block=[]
            for row in h:
                cells=[]
                for action in range(3):
                    work['exact_affine_envelopes_attempted']+=1
                    e=A.build(row,parent[action],endpoints[ray][action]);cells.append(e)
                    work['exact_affine_envelopes_completed']+=1
                block.append(cells)
            coefficients.append(block);offsets.append(offsets[-1]+len(h))
            # Every completed world is durable before processing the next one.
            # Minimal exact coefficients reproduce E from the published constants.
            line={'world':w['world_index'],'envelopes':[[[enc(e.intercept),enc(e.slope),
                    enc(e.absolute_product_bound),enc(e.hidden_l1)] for e in row] for row in block]}
            data=gzip.compress((json.dumps(line,separators=(',',':'))+'\n').encode(),compresslevel=6,mtime=0)
            filename='COEFFICIENT_WORLD_'+str(w['world_index']).zfill(2)+'.json.gz'
            pin=write(out/filename,data)
            result['coefficient_archives'].append(dict(world=w['world_index'],file=filename,**pin))
            work['coefficient_worlds_retained']+=1
            event('WORLD_COEFFICIENTS_COMPLETE',world=w['world_index'],rows=len(h),artifact=pin)
        best=I.fraction(old['best']['objective'])
        for interval_index,item in enumerate(selected):
            budget();event('INTERVAL_ATTEMPT',interval_index=interval_index,lo=item['lo'],hi=item['hi'])
            lo,hi=R.parameter(item['lo']),R.parameter(item['hi'])
            qlo,qhi=R.word_box(parent,endpoints[ray],item['lo'],item['hi'],work,budget)
            old_initial=[];new_initial=[];save_lo=[];save_hi=[];save_allowed=[];save_values=[];save_old_values=[]
            possible_before=0;possible_after=0
            for w,block in zip(worlds,coefficients):
                budget();g,h,score=w['graph'],w['h'],w['scores'];masks=np.asarray(g['masks'],dtype=bool)
                lower,upper=R.score_box(h,qlo,qhi,score[:,(0,4,5)],work,budget)
                old_possible=R.possible_actions(lower,upper,masks,work,budget)
                old_value=D.upper({'graph':g},old_possible.tolist(),work,budget)
                for row,cells in enumerate(block):
                    for action,e in enumerate(cells,1):
                        lower[row,action],upper[row,action]=A.intersect(e.interval_words(lo,hi),(lower[row,action],upper[row,action]))
                allowed=R.possible_actions(lower,upper,masks,work,budget)
                if np.any(allowed&~old_possible):raise ArithmeticError('intersection expanded possible actions')
                new_value=D.upper({'graph':g},allowed.tolist(),work,budget)
                if any(a>b for a,b in zip(new_value['values'],old_value['values'])):
                    raise ArithmeticError('ordered upper monotonicity failed')
                old_initial.append(old_value['initial_value']);new_initial.append(new_value['initial_value'])
                possible_before+=int(old_possible.sum());possible_after+=int(allowed.sum())
                save_lo.append(lower[:,1:4].copy());save_hi.append(upper[:,1:4].copy());save_allowed.append(allowed)
                save_values.append(np.asarray(new_value['values'],dtype='<f8'));save_old_values.append(np.asarray(old_value['values'],dtype='<f8'))
            old_mean=D.mean_words(old_initial);new_mean=D.mean_words(new_initial)
            effective=min(I.fraction(item['upper']),old_mean,new_mean)
            for point in points:
                belongs=point['point_index']==0 or point['ray']==ray
                if belongs and item['lo']<=point['key']<=item['hi'] and I.fraction(point['objective'])>effective:
                    raise ArithmeticError('new bound below original authenticated point')
            arrays={'offsets':np.asarray(offsets,dtype='<i8'),'lower_q':np.vstack(save_lo),'upper_q':np.vstack(save_hi),
                    'possible':np.vstack(save_allowed),'new_values':np.concatenate(save_values),'old_box_values':np.concatenate(save_old_values)}
            raw_npz=io.BytesIO();np.savez_compressed(raw_npz,**arrays)
            identity=write(out/('INTERVAL_'+str(interval_index).zfill(2)+'.npz'),raw_npz.getvalue())
            row={'lo':item['lo'],'hi':item['hi'],'old_recorded_upper':I.fraction(item['upper']),
                 'old_box_recomputed_upper':old_mean,'correlated_intersection_upper':new_mean,'effective_upper':effective,
                 'possible_actions_before':possible_before,'possible_actions_after':possible_after,
                 'dominated_by_existing_witness':effective<=best,'artifact':identity,
                 'arrays':{k:dict(shape=list(a.shape),dtype=a.dtype.str,bytes=a.nbytes,sha256=I.sha(a.tobytes())) for k,a in arrays.items()}}
            result['intervals'].append(row);write(out/('INTERVAL_'+str(interval_index).zfill(2)+'.json'),row)
            event('INTERVAL_COMPLETE',interval_index=interval_index,new_upper=new_mean,dominated=effective<=best)
        if len(result['intervals'])!=len(selected):raise ValueError('all fixed intervals completed')
        result['old_witness_objective']=best
        result['new_ray_upper']=max(x['effective_upper'] for x in result['intervals'])
        result['old_ray_upper']=max(I.fraction(x['upper']) for x in selected)
        result['dominated_intervals']=sum(x['dominated_by_existing_witness'] for x in result['intervals'])
        result['status']='COMPLETE'
    except BaseException as exc:
        result['error']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        event('FAILED',error=result['error'])
    finally:
        ledger.flush();os.fsync(ledger.fileno());ledger.close()
    usage=resource.getrusage(resource.RUSAGE_SELF)
    result['self_cpu_cumulative_seconds']=usage.ru_utime+usage.ru_stime
    result['body_wall_seconds']=time.monotonic()-start
    result['max_rss_bytes']=usage.ru_maxrss*1024
    pin=write(out/'RESULT.json',result)
    print(json.dumps({'status':result['status'],'result':pin,'ray':p['ray_index'],'completed_intervals':len(result['intervals'])}),flush=True)
    return 0 if result['status']=='COMPLETE' else 1


if __name__=='__main__':
    os.umask(0o077)
    raise SystemExit(main())
