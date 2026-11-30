"""One fixed whole ray: common-alpha rival feasibility, no new candidate."""
from fractions import Fraction as F
import ctypes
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
    if isinstance(x,F):return dict(numerator=str(x.numerator),denominator=str(x.denominator))
    if isinstance(x,dict):return {str(k):enc(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [enc(v) for v in x]
    return x


def main():
    started=time.monotonic();protocol_path,protocol_sha,input_path,output=sys.argv[1:]
    out=Path(output);out.mkdir(parents=True,exist_ok=False);artifact_bytes=0
    def write(name,body):
        nonlocal artifact_bytes
        if not isinstance(body,bytes):body=(json.dumps(enc(body),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        if artifact_bytes+len(body)>29<<20:raise OverflowError('retained output reserve')
        with (out/name).open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
        artifact_bytes+=len(body)
        return dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
    def budget():
        if time.process_time()>110 or time.monotonic()-started>130:raise TimeoutError('fixed primary numerical budget')
    work=dict(original_frame_headers_authenticated=0,original_selected_frame_arrays_read=0,
        new_point_evaluations=0,new_affine_coefficient_builds=0,hidden_forwards=0,
        head_forwards=0,neural_gradients=0,parameter_writes=0,fresh_worlds=0,entropy_draws=0)
    r=dict(schema='hepta-common-alpha-rival-bound-v1',status='FAILED',intervals=[],work=work,
        global147_optimality=False,four_ray_optimality=False,candidate_quality_gain=False,production_adoptions=0,
        source_numeric_contract_conditional=True)
    ledger=(out/'PREFIX.jsonl').open('xb')
    def event(stage,**fields):
        ledger.write((json.dumps(enc(dict(stage=stage,work=dict(work),**fields)),sort_keys=True)+'\n').encode())
        ledger.flush();os.fsync(ledger.fileno())
    denied={'socket.connect','socket.bind','socket.getaddrinfo','subprocess.Popen','os.system','os.posix_spawn','os.fork','pty.spawn'}
    def audit(event,args):
        if event in denied:raise RuntimeError('NO_NETWORK_OR_SPAWN:'+event)
    sys.addaudithook(audit)
    try:
        import numpy as np
        import read_originals as I
        import read_context as C
        import pairwise_alpha as P
        import ordered_dp as D
        raw=Path(protocol_path).read_bytes()
        if I.sha(raw)!=protocol_sha:raise ValueError('complete frozen protocol')
        p=json.loads(raw)
        if p['status']!='FROZEN_FOR_ONE_LOCAL_STUDY':raise ValueError('frozen source required')
        for n,v in p['source_files'].items():I.checked(Path(protocol_path).parent/n,v)
        if (ctypes.CDLL(None).fegetround()!=0 or float.fromhex('0x1p-1022')*.5!=float.fromhex('0x0.8p-1022')
                or np.__version__!=p['numpy_version'] or len(os.sched_getaffinity(0))!=1):
            raise ValueError('original RN gradual one-core numpy profile')
        config=json.loads(I.checked(input_path,p['input_config']))
        worlds,coefficients,offsets,intervals,old,points=C.load(config,p,work,budget)
        r.update(ray_index=p['ray_index'],old_frontier=old,runtime=dict(python=sys.version,numpy=np.__version__,affinity=sorted(os.sched_getaffinity(0))))
        best=I.fraction(old['best']['objective'])
        for item in intervals:
            index=item['index'];row=item['row'];prior=item['arrays'];budget()
            event('INTERVAL_ATTEMPT',index=index,lo=row['lo'],hi=row['hi'])
            masks=[];values=[];lo_windows=[];hi_windows=[];new_initial=[];changed_worlds=0;pruned=0
            for wi,(w,block) in enumerate(zip(worlds,coefficients)):
                budget();lo,hi=offsets[wi:wi+2];g=w['graph'];legal=np.asarray(g['masks'],dtype=bool)
                old_mask=prior['possible'][lo:hi];new_mask=old_mask.copy();old_value=prior['new_values'][lo:hi]
                wl=np.full(old_mask.shape,-1,dtype='<i8');wh=wl.copy()
                for state in range(hi-lo):
                    candidates=np.flatnonzero(old_mask[state]).tolist()
                    if len(candidates)==1:
                        action=candidates[0];wl[state,action]=row['lo'];wh[state,action]=row['hi']
                        work['singleton_mask_rows_reused']=work.get('singleton_mask_rows_reused',0)+1
                        continue
                    budget();score=w['scores'][state]
                    cells=[(F(float(score[0])),F(),F()),*block[state],
                           (F(float(score[4])),F(),F()),(F(float(score[5])),F(),F())]
                    for action in candidates:
                        window=P.candidate_window(cells,legal[state].tolist(),action,row['lo'],row['hi'],work,budget)
                        if window is None:new_mask[state,action]=False;pruned+=1
                        else:wl[state,action],wh[state,action]=window
                    if not new_mask[state].any():raise ArithmeticError('all actions removed; premise conflict')
                if np.any(new_mask&~old_mask):raise ArithmeticError('candidate set expansion')
                if np.array_equal(new_mask,old_mask):
                    value=old_value.copy();work['unchanged_mask_world_DP_arrays_reused']=work.get('unchanged_mask_world_DP_arrays_reused',0)+1
                else:
                    dp=D.upper({'graph':g},new_mask.tolist(),work,budget);value=np.asarray(dp['values'],dtype='<f8')
                    if not np.all(value<=old_value):raise ArithmeticError('ordered mask monotonicity conflict')
                    changed_worlds+=1
                masks.append(new_mask);values.append(value);lo_windows.append(wl);hi_windows.append(wh)
                new_initial.append(float(value[g['initial']]))
            mean=D.mean_words(new_initial);effective=min(I.fraction(row['effective_upper']),mean)
            for point in points:
                if ((point['point_index']==0 or point['ray']==p['ray_index']) and row['lo']<=point['key']<=row['hi']
                        and I.fraction(point['objective'])>effective):raise ArithmeticError('bound below original authenticated point')
            arrays=dict(offsets=np.asarray(offsets,dtype='<i8'),possible=np.vstack(masks),values=np.concatenate(values),
                window_lower_keys=np.vstack(lo_windows),window_upper_keys=np.vstack(hi_windows))
            buffer=io.BytesIO();np.savez_compressed(buffer,**arrays);ap=write(f'INTERVAL_{index:02}.npz',buffer.getvalue())
            result=dict(index=index,lo=row['lo'],hi=row['hi'],prior_upper=I.fraction(row['effective_upper']),
                common_alpha_upper=mean,effective_upper=effective,dominated_by_old_witness=effective<=best,
                prior_possible_actions=int(prior['possible'].sum()),possible_actions=int(arrays['possible'].sum()),
                actions_pruned=pruned,new_world_DPs=changed_worlds,reused_world_DPs=32-changed_worlds,artifact=ap,
                arrays={k:dict(shape=list(a.shape),dtype=a.dtype.str,bytes=a.nbytes,sha256=I.sha(a.tobytes())) for k,a in arrays.items()})
            r['intervals'].append(result);write(f'INTERVAL_{index:02}.json',result);event('INTERVAL_COMPLETE',index=index,upper=effective)
        if len(r['intervals'])!=p['expected_intervals']:raise ValueError('complete unchanged ray interval set')
        budget()
        r.update(status='COMPLETE',old_witness=best,new_ray_upper=max(x['effective_upper'] for x in r['intervals']),
            prior_ray_upper=max(x['prior_upper'] for x in r['intervals']))
    except BaseException as exc:
        r['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc());event('FAILED',error=r['error'])
    finally:
        ledger.flush();os.fsync(ledger.fileno());ledger.close()
    r.update(self_cpu_cumulative_seconds=time.process_time(),body_wall_seconds=time.monotonic()-started)
    result_pin=write('RESULT.json',r);print(json.dumps(dict(status=r['status'],result=result_pin)),flush=True)
    return 0 if r['status']=='COMPLETE' else 1


if __name__=='__main__':raise SystemExit(main())
