"""One fixed whole unresolved parent: all exact window events, no new head."""
from fractions import Fraction as F
import bisect
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import time
import traceback

def enc(x):
    if isinstance(x,F):return dict(numerator=str(x.numerator),denominator=str(x.denominator))
    if isinstance(x,dict):return {str(k):enc(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [enc(v) for v in x]
    return x
def word(v):return struct.pack('<d',float(v)).hex()
def value(w):return struct.unpack('<d',bytes.fromhex(w))[0]
def bits(row):return sum((1<<a) for a,v in enumerate(row) if v)

def main():
    started=time.monotonic();protocol_path,protocol_sha,input_path,output=sys.argv[1:]
    out=Path(output);out.mkdir(parents=True,exist_ok=False);artifact_bytes=0;journal=None
    def write(name,body):
        nonlocal artifact_bytes
        if not isinstance(body,bytes):body=(json.dumps(enc(body),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        if artifact_bytes+len(body)>29<<20:raise OverflowError('whole retained output reserve')
        with (out/name).open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
        artifact_bytes+=len(body);return dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
    def budget():
        if time.process_time()>100 or time.monotonic()-started>120:raise TimeoutError('fixed complete event sweep budget')
    work=dict(original_frame_headers_authenticated=0,original_selected_frame_arrays_read=0,
        hidden_forwards=0,head_forwards=0,new_point_evaluations=0,neural_gradients=0,parameter_writes=0,
        fresh_worlds=0,entropy_draws=0,full_DP_replays=0,complete_event_cells=0,incremental_world_updates=0)
    result=dict(schema='hepta-whole-alpha-event-sweep-v1',status='FAILED',work=work,
        new_candidate=False,four_ray_optimality=False,global147_optimality=False,production_adoptions=0,
        conditional_original_numeric_premises=True)
    summaries=[];last_complete=None
    denied={'socket.connect','socket.bind','socket.getaddrinfo','subprocess.Popen','os.system','os.posix_spawn','os.fork','pty.spawn'}
    def audit(event,args):
        if event in denied:raise RuntimeError('NO_NETWORK_OR_SPAWN:'+event)
    sys.addaudithook(audit)
    try:
        import numpy as np
        import events as E
        import incremental_dp as K
        import ordered_dp as D
        import read_originals as I
        import read_inputs as R
        raw=Path(protocol_path).read_bytes()
        if I.sha(raw)!=protocol_sha:raise ValueError('whole frozen protocol')
        p=json.loads(raw)
        if p['status']!='FROZEN_FOR_ONE_LOCAL_STUDY':raise ValueError('fixed source required')
        for name,spec in p['source_files'].items():I.checked(Path(protocol_path).parent/name,spec)
        if (ctypes.CDLL(None).fegetround()!=0 or float.fromhex('0x1p-1022')*.5!=float.fromhex('0x0.8p-1022')
            or np.__version__!=p['numpy_version'] or len(os.sched_getaffinity(0))!=1):raise ValueError('original RN gradual one-core numpy profile')
        config=json.loads(I.checked(input_path,p['input_config']))
        data=R.load(config,p,work,budget);arrays=data['arrays'];row=data['row'];offsets=data['offsets']
        parent_mask=arrays['possible'].tolist();parent_values=arrays['values'].tolist()
        first,cells=E.plan(parent_mask,arrays['window_lower_keys'].tolist(),arrays['window_upper_keys'].tolist(),row['lo'],row['hi'])
        if len(cells)!=p['expected_event_cells']:raise ValueError('unchanged complete event census')
        result.update(ray_index=p['ray_index'],interval_index=p['interval_index'],lo=row['lo'],hi=row['hi'],
            expected_event_cells=len(cells),parent_upper=I.fraction(row['effective_upper']),old_witness=data['best'],
            predecessor_archive=data['predecessor_archive'],predecessor_readback=data['predecessor_readback'],
            runtime=dict(python=sys.version,numpy=np.__version__,affinity=sorted(os.sched_getaffinity(0))))
        engines=[]
        for wi,g in enumerate(data['graphs']):
            lo,hi=offsets[wi:wi+2]
            engines.append(K.Engine(g,parent_mask[lo:hi],parent_values[lo:hi],work,budget))
        current=[r.copy() for r in parent_mask];ambiguous=sum(sum(r)>1 for r in current)
        journal=(out/'EVENTS.frames').open('xb');journal.write(E.MAGIC);artifact_bytes+=len(E.MAGIC)
        def frame(record):
            nonlocal artifact_bytes
            n,_=E.write_frame(journal,enc(record),max_total=(28<<20));artifact_bytes+=n
        frame(dict(stage='HEADER',protocol_sha256=protocol_sha,ray=p['ray_index'],interval=p['interval_index'],
            parent_artifact=row['artifact'],parent_arrays=row['arrays'],lo=row['lo'],hi=row['hi'],expected_cells=len(cells)))
        for index,(left,right,toggles) in enumerate(cells):
            budget();new_rows={}
            if index==0:
                new_rows={s:new.copy() for s,new in enumerate(first) if new!=current[s]}
            else:
                for state,action,allowed in toggles:
                    new_rows.setdefault(state,current[state].copy())[action]=allowed
            grouped={};mask_changes=[]
            for state,new in sorted(new_rows.items()):
                old=current[state]
                if len(new)!=6 or not any(new) or any(v and not parent_mask[state][a] for a,v in enumerate(new)):
                    raise ArithmeticError('nonempty original parent action subset')
                if old==new:continue
                wi=bisect.bisect_right(offsets,state)-1
                if not 0<=wi<32:raise ValueError('fixed state/world mapping')
                grouped.setdefault(wi,[]).append((state-offsets[wi],new.copy()))
                mask_changes.append([state,bits(old),bits(new)]);ambiguous+=int(sum(new)>1)-int(sum(old)>1)
                current[state]=new.copy()
            updates=[]
            for wi,changes in sorted(grouped.items()):
                update=engines[wi].apply(changes);work['incremental_world_updates']+=1
                vc=update['value_changes'];snapshot=engines[wi].snapshot_values()
                for node,old_word,new_word in vc:
                    if word(snapshot[node])!=new_word or value(new_word)>parent_values[offsets[wi]+node]:
                        raise ArithmeticError('retained incremental value/parent upper guard')
                updates.append(dict(world=wi,value_changes=vc))
            initial=[e.initial_value() for e in engines]
            mean=D.mean_words(initial);upper=min(mean,I.fraction(row['effective_upper']))
            for point in data['points']:
                if ((point['point_index']==0 or point['ray']==p['ray_index']) and left<=point['key']<=right
                    and I.fraction(point['objective'])>upper):raise ArithmeticError('bound below authenticated old point')
            cell=dict(stage='CELL',index=index,lo=left,hi=right,mask_changes=mask_changes,world_updates=updates,
                initial_words=[word(v) for v in initial],mean_upper=mean,effective_upper=upper,
                ambiguous_rows=ambiguous,all_state_masks_singleton=ambiguous==0,dominated_by_old_witness=upper<=data['best'],
                work=dict(work))
            frame(cell);work['complete_event_cells']+=1;last_complete=right
            summaries.append(dict(index=index,lo=left,hi=right,mean_upper=mean,effective_upper=upper,
                ambiguous_rows=ambiguous,dominated_by_old_witness=upper<=data['best']))
        budget()
        if last_complete!=row['hi'] or len(summaries)!=len(cells):raise ArithmeticError('complete unchanged key cover')
        maximum=max(x['effective_upper'] for x in summaries)
        maximizers=[x for x in summaries if x['effective_upper']==maximum]
        result.update(status='COMPLETE',complete_parent_cover=True,new_parent_upper=maximum,
            maximal_cells=maximizers,remaining_cells=sum(not x['dominated_by_old_witness'] for x in summaries),
            singleton_cells=sum(x['ambiguous_rows']==0 for x in summaries),
            completed_cells=len(summaries),parent_bound_reduction=I.fraction(row['effective_upper'])-maximum)
        write('CELL_SUMMARIES.json',summaries)
    except BaseException as exc:
        result['status']='FAILED'
        result['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        result.update(complete_parent_cover=False,completed_cells=len(summaries),last_complete_key=last_complete,
            uncovered_keys_keep_original_parent_bound=True)
        if 'engines' in locals():
            partial=[dict(world=wi,last_attempt=e.last_attempt) for wi,e in enumerate(engines) if not e.usable]
            if partial:write('FAILED_INCREMENTAL_PREFIX.json',partial)
    finally:
        if journal is not None:
            journal.flush();os.fsync(journal.fileno());journal.close()
            raw=(out/'EVENTS.frames').read_bytes()
            result['journal']=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    result.update(self_cpu_cumulative_seconds=time.process_time(),body_wall_seconds=time.monotonic()-started)
    result_pin=write('RESULT.json',result);print(json.dumps(dict(status=result['status'],result=result_pin)),flush=True)
    return 0 if result['status']=='COMPLETE' else 1

if __name__=='__main__':raise SystemExit(main())
