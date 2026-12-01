"""One post-seal independent draw for the frozen native analytic-belief program."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time
import traceback

import numpy as np
from scipy.stats import beta


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def native_input(ctx,policy,model,worlds):
    blob=bytearray(b'HBELIF01')
    n=policy.n_grid+2
    blob.extend(struct.pack('<II',n,len(worlds)))
    blob.extend(bytes(int(x>0) for x in model['coordinates']))
    blob.extend(np.asarray(model['confusion'],dtype='<f8').tobytes())
    for graph,scores in worlds:
        public=graph['public'];key_map={};keys=[];state_keys=[]
        for state in graph['states']:
            key=(state['tick'],tuple((r['observation_tick'],r['observation']) for r in state['history']))
            if key not in key_map:
                key_map[key]=len(keys);keys.append(key)
            state_keys.append(key_map[key])
        blob.extend(np.asarray(ctx.deploy['prior_mass'](policy.n_grid,public['prior_distance']),dtype='<f8').tobytes())
        for duration,drive in zip(public['duration'],public['drive']):
            blob.extend(np.asarray(policy.tables[(duration,drive)],dtype='<f8').tobytes())
        blob.extend(np.asarray(public['reliability'],dtype='<f8').tobytes())
        blob.extend(struct.pack('<II',len(keys),len(graph['states'])))
        for tick,history in keys:
            blob.extend(struct.pack('<BB',tick,len(history)))
            for boundary,symbol in history:
                blob.extend(struct.pack('<BB',boundary,symbol))
        for key,row in zip(state_keys,scores):
            blob.extend(struct.pack('<I',key));blob.extend(np.asarray(row,dtype='<f8').tobytes())
    return bytes(blob)


def native_outputs(raw):
    assert raw[:8]==b'HBELIFO1'
    worlds=struct.unpack_from('<I',raw,8)[0];at=12;result=[]
    for _ in range(worlds):
        n=struct.unpack_from('<I',raw,at)[0];at+=4
        intervals=np.empty((n,2));scores=np.empty((n,6));swaps=np.empty(n,dtype=bool)
        for i in range(n):
            intervals[i]=struct.unpack_from('<2d',raw,at);at+=16
            scores[i]=struct.unpack_from('<6d',raw,at);at+=48
            swaps[i]=raw[at]!=0;at+=1
        result.append((intervals,scores,swaps))
    assert at==len(raw)
    return result


def stopping_paths(graph,old,new):
    todo=[graph['initial']];seen=set();terminal=set();edges=0
    while todo:
        i=todo.pop()
        if i in seen:continue
        seen.add(i)
        if int(old[i]) in (0,4,5):
            assert int(new[i]) in (0,4,5) and (old[i]==0)==(new[i]==0)
            terminal.add((i,graph['states'][i]['tick']))
        else:
            assert old[i]==new[i] and old[i] in (1,2,3)
            for probability,child,fee in graph['edges'][i][int(old[i])-1]:
                if probability>0:
                    edges+=1;todo.append(child)
    return {'visited_states':len(seen),'terminal_state_tick_events':len(terminal),'positive_edges':edges,'identical_nonterminal_paths_and_stopping':True}


def certified_event_lower(k,n):
    if k==0:
        return {'successes':0,'trials':n,'lower_probability':0.,'exact_tail_le_alpha':True,'downward_ulps':0}
    proposed=float(beta.ppf(1/80,k,n-k+1))
    for ulps in range(65):
        q=F(proposed);a,d=q.numerator,q.denominator
        numerator=sum(math.comb(n,j)*a**j*(d-a)**(n-j) for j in range(k,n+1))
        denominator=d**n
        if numerator*80<=denominator:
            return {'successes':k,'trials':n,'lower_probability':proposed,'exact_tail_le_alpha':True,'downward_ulps':ulps,
                'probability_dyadic':{'numerator':str(a),'denominator':str(d)},
                'tail_integer_hash_encoding':'unsigned big-endian minimal bytes',
                'tail_numerator_sha256':digest(numerator.to_bytes((numerator.bit_length()+7)//8,'big')),
                'tail_denominator_sha256':digest(denominator.to_bytes((denominator.bit_length()+7)//8,'big'))}
        proposed=float(np.nextafter(proposed,0.))
    return {'successes':k,'trials':n,'lower_probability':0.,'exact_tail_le_alpha':True,'downward_ulps':64,'fallback_to_zero':True}


def run(original,candidates,programs,prior_confirmation,output,protocol_commit):
    output.mkdir(exist_ok=False)
    start_cpu,start_wall=time.process_time(),time.monotonic()
    directory=Path(__file__).parent
    protocol_raw=(directory/'PROTOCOL.json').read_bytes();protocol=json.loads(protocol_raw)
    pins_raw=(directory/'CANDIDATE_PINS.json').read_bytes();pins=json.loads(pins_raw)
    reference=original/'authenticated_v1/044/outer/source/reference'
    semantic=original/'authenticated_v1/044/outer/source/semantic'
    sys.path.insert(0,str(reference))
    import data_contract as dc
    import own_context
    import public_sampling
    import value_graph as vg
    sys.path.insert(0,str(directory.parent/'wsp_robust_actual_replay_20261201'))
    from validate import exact_values
    sys.path.insert(0,str(directory.parent/'wsp_repair_capacity_20261201'))
    from diagnose import occupied
    for name,expected in pins.items():
        path=(candidates if name in {a+'.MODEL.json.gz' for a in ('KEEP','EDIT','GD128_FULL','GD128_EIGHTH','REPAIR_EDIT','REPAIR_GD128_EIGHTH')} else programs)/name
        raw=path.read_bytes();assert {'bytes':len(raw),'sha256':digest(raw)}==expected
    model=json.loads(gzip.decompress((candidates/'KEEP.MODEL.json.gz').read_bytes()))
    head_arms=('KEEP','EDIT','GD128_FULL','GD128_EIGHTH','REPAIR_EDIT','REPAIR_GD128_EIGHTH')
    heads={a:dc.head(json.loads(gzip.decompress((candidates/(a+'.MODEL.json.gz')).read_bytes()))) for a in head_arms}
    for head in heads.values():assert head[3].tobytes()==heads['KEEP'][3].tobytes()
    probability_checkpoint=json.loads(gzip.decompress((programs/'PROBABILITY_PROGRAM.MODEL.json.gz').read_bytes()))
    sign_checkpoint=json.loads(gzip.decompress((programs/'SIGN_PROGRAM.MODEL.json.gz').read_bytes()))
    assert probability_checkpoint['base_model']==model and sign_checkpoint['base_model']==model
    coefficients=np.asarray(probability_checkpoint['head_program']['terminal_affine_weights'])
    assert np.array_equal(coefficients,np.array([[-2.,1.],[2.,-1.]]))
    source_pins={name:dc.pin(semantic/(name+'.py')) for name in ('checked_replay','legacy_task','joint_task','joint_deploy','run_head_edit','planning')}
    ctx=own_context.load(source_pins);policy=ctx.NumpyPolicy(model)
    supports={
        'IID':dict(durations=(.25,.5),drives=(-1,0,1),reliabilities=(.65,.85),prices=(.03,.12),delays=(1,2),latency_price=.025,repair_price=.03,failure_probability=.08),
        'OOD':dict(durations=(.25,.75,1.5),drives=(-1,0,1),reliabilities=(.55,.95),prices=(.01,.18),delays=(1,2),latency_price=.04,repair_price=.05,failure_probability=.16)}
    prior_hashes={json.loads(line)['schedule_sha256'] for line in (prior_confirmation/'OBSERVATIONS.jsonl').read_text().splitlines()}
    # This is the only entropy draw, after checking every pinned candidate.
    seeds=os.urandom(512*32);(output/'SEEDS.private.bin').write_bytes(seeds)
    (output/'INPUT_SEAL.json').write_bytes(canonical({'protocol_commit':protocol_commit,'protocol_sha256':digest(protocol_raw),
        'candidate_pins_sha256':digest(pins_raw),'candidate_pins':pins,'source_pins':source_pins,
        'seeds_sha256':digest(seeds),'entropy_calls':1,'worlds':512,'numpy':np.__version__})+b'\n')
    observations=[];native_runs=[];seen=set();all_states=0;path_totals={'visited_states':0,'terminal_state_tick_events':0,'positive_edges':0}
    def budget():
        if time.process_time()-start_cpu>1800 or time.monotonic()-start_wall>2400:raise TimeoutError('frozen resource limit')
    try:
        for batch in range(8):
            batch_worlds=[];batch_context=[]
            for offset in range(64):
                budget();ordinal=batch*64+offset;domain='IID' if ordinal<256 else 'OOD';index=ordinal%256
                seed=seeds[ordinal*32:(ordinal+1)*32]
                rng=np.random.Generator(np.random.PCG64(int.from_bytes(seed,'little')))
                public=public_sampling.public_world(rng,supports[domain],(.125,.375,.75),f'hepta-native-belief-confirm-20261201-3fa9/{domain}/{index}')
                schedule=dict(public);del schedule['id'];schedule_hash=digest(canonical(schedule))
                duplicate=schedule_hash in seen;seen.add(schedule_hash)
                graph=vg.build(ctx,public,model,20000,budget)
                x,cache=vg.semantic_inputs(ctx,public,policy,graph['states'],budget)
                hidden=vg.strict_hidden(model,x)
                original_graph=dc.serializable(graph)
                raw_graph=canonical(original_graph)
                scores={a:vg.strict_scores(heads[a],hidden)[0] for a in head_arms}
                folder=output/f'world_{ordinal:03}';folder.mkdir()
                (folder/'graph.private.json.gz').write_bytes(gzip.compress(raw_graph,mtime=0))
                np.savez_compressed(folder/'inputs.private.npz',hidden=hidden,inputs=x,**{a+'_scores':s for a,s in scores.items()})
                batch_worlds.append((original_graph,scores['KEEP']))
                batch_context.append({'ordinal':ordinal,'domain':domain,'index':index,'states':len(hidden),'seed_sha256':digest(seed),
                    'schedule_sha256':schedule_hash,'duplicate_within_draw':duplicate,'overlap_prior_draw':schedule_hash in prior_hashes,
                    'graph_sha256':digest(raw_graph),'hidden_sha256':digest(hidden.tobytes()),'cache':cache})
            native_in=native_input(ctx,policy,model,batch_worlds)
            input_path=output/f'native_{batch:02}.input.private.bin';output_path=output/f'native_{batch:02}.output.private.bin'
            input_path.write_bytes(native_in)
            ru=resource.getrusage(resource.RUSAGE_CHILDREN);cpu_before=ru.ru_utime+ru.ru_stime;wall=time.monotonic()
            process=subprocess.run([str(programs/'native_belief'),str(input_path),str(output_path)],capture_output=True,text=True,timeout=120)
            ru=resource.getrusage(resource.RUSAGE_CHILDREN)
            run={'batch':batch,'returncode':process.returncode,'child_cpu_seconds':ru.ru_utime+ru.ru_stime-cpu_before,
                'wall_seconds':time.monotonic()-wall,'stdout':process.stdout,'stderr':process.stderr,'input_sha256':digest(native_in)}
            native_runs.append(run);(output/'NATIVE_RUNS.json').write_bytes(canonical(native_runs)+b'\n')
            assert process.returncode==0
            native_raw=output_path.read_bytes();run['output_sha256']=digest(native_raw)
            native_rows=native_outputs(native_raw);assert len(native_rows)==64
            for row,(graph,old),(intervals,native,swaps) in zip(batch_context,batch_worlds,native_rows):
                budget();ordinal=row['ordinal'];n=row['states'];folder=output/f'world_{ordinal:03}'
                with np.load(folder/'inputs.private.npz',allow_pickle=False) as a:
                    p=a['inputs'][:,83].copy();score_map={arm:a[arm+'_scores'].copy() for arm in head_arms}
                ref=np.asarray(graph['posterior']);masks=np.asarray(graph['masks'],dtype=bool)
                assert np.all(intervals[:,0]<=p) and np.all(intervals[:,1]>=p)
                assert np.all(intervals[:,0]<=ref) and np.all(intervals[:,1]>=ref)
                assert native[:,:4].tobytes()==old[:,:4].tobytes()
                for i in range(n):
                    expected=old[i].copy()
                    if swaps[i]:
                        assert (intervals[i,0]>.5 and old[i,4]>old[i,5]) or (intervals[i,1]<.5 and old[i,5]>old[i,4])
                        expected[4],expected[5]=expected[5],expected[4]
                    assert expected.tobytes()==native[i].tobytes()
                oracle_sign=old.copy();flip=((ref>.5)&(old[:,4]>old[:,5]))|((ref<.5)&(old[:,5]>old[:,4]))
                oracle_sign[flip,4]=old[flip,5];oracle_sign[flip,5]=old[flip,4]
                direct=old.copy();direct[:,4]=1-2*p;direct[:,5]=2*p-1
                compiled=old.copy();features=np.column_stack((p,np.ones(n)))
                compiled[:,4:6]=(features[:,None,:]*coefficients[None,:,:]).sum(-1)
                assert compiled.tobytes()==direct.tobytes()
                oracle_full=old.copy();oracle_full[:,4]=1-2*ref;oracle_full[:,5]=2*ref-1
                score_map.update(NATIVE_INTERVAL_SIGN=native,COMPILED_PROBABILITY_HEAD=compiled,
                    DIRECT_SOURCE_PROBABILITY_NO_EDIT=direct,ORACLE_SIGN_COUNTERFACTUAL=oracle_sign,ORACLE_FULL_COUNTERFACTUAL=oracle_full)
                actions={};values={};arrays={'intervals':intervals,'native_scores':native}
                for arm in protocol['arms']:
                    chosen=np.where(masks,score_map[arm],-np.inf).argmax(1) if arm in score_map else np.full(n,{'STOP':0,'SUBMIT_0':4,'SUBMIT_1':5}[arm],dtype=np.int64)
                    actions[arm]=chosen;values[arm]=exact_values(graph,chosen)
                    arrays[arm+'_actions']=chosen;arrays[arm+'_values']=np.asarray([float(v) for v in values[arm]])
                keep=values['KEEP'];new=values['NATIVE_INTERVAL_SIGN']
                assert all(v>=k for v,k in zip(new,keep))
                old_actions=actions['KEEP'];new_actions=actions['NATIVE_INTERVAL_SIGN']
                assert all((a==b if a in (1,2,3) else b in (0,4,5)) for a,b in zip(old_actions,new_actions))
                traversal=stopping_paths(graph,old_actions,new_actions)
                for name in path_totals:path_totals[name]+=traversal[name]
                occupancy=occupied(graph,old_actions)
                gain=sum((mass*(F(graph['terminal'][i][int(new_actions[i])])-F(graph['terminal'][i][int(old_actions[i])])) for i,mass in enumerate(occupancy) if old_actions[i] in (0,4,5)),F(0))
                initial=graph['initial'];assert gain==new[initial]-keep[initial]
                differences={arm:float(values[arm][initial]-keep[initial]) for arm in protocol['arms']}
                bound=protocol['unconditional_mean_bounds']['difference_bounds'][row['domain']]
                assert all(abs(d)<=bound for d in differences.values())
                row.update(differences=differences,utilities={a:float(v[initial]) for a,v in values.items()},
                    native_exact_gain={'numerator':str(gain.numerator),'denominator':str(gain.denominator)},positive_event=bool(gain>=F(1,1024)),
                    structural_gate=True,path_check=traversal,native_matches_oracle_sign_words=native.tobytes()==oracle_sign.tobytes(),
                    native_ambiguous_rows=int(np.sum((intervals[:,0]<=.5)&(intervals[:,1]>=.5))),
                    native_terminal_channel_swaps=int(swaps.sum()),source_probability_max_error=float(np.max(np.abs(p-ref))))
                np.savez_compressed(folder/'evaluations.private.npz',**arrays)
                (folder/'RESULT.json').write_bytes(canonical(row)+b'\n')
                with (output/'OBSERVATIONS.jsonl').open('ab') as journal:
                    journal.write(canonical(row)+b'\n');journal.flush();os.fsync(journal.fileno())
                observations.append(row);all_states+=n
            print(json.dumps({'completed':len(observations),'self_cpu_seconds':time.process_time()-start_cpu,'wall_seconds':time.monotonic()-start_wall}),flush=True)
        statistics={};events={}
        for domain in protocol['domains']:
            rows=[r for r in observations if r['domain']==domain];assert len(rows)==256
            statistics[domain]={}
            bound=protocol['unconditional_mean_bounds']['difference_bounds'][domain]
            for arm in protocol['arms']:
                differences=[r['differences'][arm] for r in rows];mean=math.fsum(differences)/256
                statistics[domain][arm]={'n':256,'mean_gain':mean,'mean_utility':math.fsum(r['utilities'][arm] for r in rows)/256,
                    'wins':sum(x>0 for x in differences),'ties':sum(x==0 for x in differences),'losses':sum(x<0 for x in differences),
                    'minimum_gain':min(differences),'maximum_gain':max(differences),
                    'unconditional_hoeffding_lower':None if arm=='KEEP' else mean-bound*math.sqrt(2*math.log(1040)/256)}
            events[domain]=certified_event_lower(sum(r['positive_event'] for r in rows),256)
            events[domain]['conditional_mean_lower_under_nonnegative_gain_theorem']=events[domain]['lower_probability']/1024
        result={'status':'COMPLETE_FROZEN_INDEPENDENT_CONFIRMATION','worlds':512,'states':all_states,'statistics':statistics,'positive_event_gates':events,
            'all_state_structural_gate':True,'positive_event_gate':all(e['lower_probability']>0 for e in events.values()),
            'native_control_confirmation_passed':all(e['lower_probability']>0 for e in events.values()),
            'duplicate_worlds_retained':sum(r['duplicate_within_draw'] for r in observations),'prior_world_overlap_retained':sum(r['overlap_prior_draw'] for r in observations),
            'independent_stopping_path_check':path_totals,'native_matches_oracle_sign_all_words':all(r['native_matches_oracle_sign_words'] for r in observations),
            'compiled_probability_equals_direct_source_noedit_all_words':True,'new_hidden_source_work':vg.WORK,
            'exact_policy_DP_passes':512*len(protocol['arms']),'self_cpu_seconds':time.process_time()-start_cpu,
            'native_child_cpu_seconds':math.fsum(r['child_cpu_seconds'] for r in native_runs),'wall_seconds':time.monotonic()-start_wall,
            'candidate_pins':pins,'protocol_commit':protocol_commit,'production_adoption':False,'pure_weight_edit_success_claim':False,
            'epistemic_transition_uncertainty_coverage':False,'scope':protocol['scope']}
    except BaseException:
        result={'status':'FAILED_PRESERVED_PREFIX','completed_worlds':len(observations),'error':traceback.format_exc(),
            'self_cpu_seconds':time.process_time()-start_cpu,'wall_seconds':time.monotonic()-start_wall,'second_draw':False,'production_adoption':False}
    (output/'NATIVE_RUNS.json').write_bytes(canonical(native_runs)+b'\n')
    (output/'RESULT.json').write_bytes(canonical(result)+b'\n')
    print(json.dumps({'status':result['status'],'worlds':len(observations),'cpu':result['self_cpu_seconds']}),flush=True)
    return result['status']=='COMPLETE_FROZEN_INDEPENDENT_CONFIRMATION'


if __name__=='__main__':
    raise SystemExit(0 if run(*(Path(x) for x in sys.argv[1:6]),sys.argv[6]) else 1)
