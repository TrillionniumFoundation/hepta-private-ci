"""Independent source/binary/policy/statistical verification of the complete draw."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time

import numpy as np


class Reader:
    def __init__(self,raw):self.raw=raw;self.at=0
    def take(self,n):
        out=self.raw[self.at:self.at+n];self.at+=n;assert len(out)==n;return out
    def u32(self):return struct.unpack('<I',self.take(4))[0]
    def u8(self):return self.take(1)[0]
    def f64(self,n):return np.frombuffer(self.take(8*n),dtype='<f8').copy()


def policy_values(graph,choices):
    result=[None]*len(choices)
    for i in sorted(range(len(choices)),key=lambda j:(-graph['states'][j]['tick'],-j)):
        action=int(choices[i]);assert graph['masks'][i][action]
        if action in (0,4,5):result[i]=F(graph['terminal'][i][action])
        else:
            acc=F(0)
            for p,j,fee in graph['edges'][i][action-1]:
                assert p>=0 and fee>=0 and graph['states'][j]['tick']>graph['states'][i]['tick'] and result[j] is not None
                acc+=F(p)*(result[j]-F(fee))
            result[i]=acc
    return result


def path_and_occupancy(graph,keep,new):
    order=sorted(range(len(keep)),key=lambda i:(graph['states'][i]['tick'],i))
    occupancy=[F(0)]*len(keep);occupancy[graph['initial']]=F(1)
    visited=terminals=edges=0;gain=F(0)
    for i in order:
        if not occupancy[i]:continue
        visited+=1;a=int(keep[i]);b=int(new[i])
        if a in (0,4,5):
            assert b in (0,4,5) and (a==0)==(b==0)
            terminals+=1;gain+=occupancy[i]*(F(graph['terminal'][i][b])-F(graph['terminal'][i][a]))
        else:
            assert a==b
            for p,j,fee in graph['edges'][i][a-1]:
                if p>0:
                    edges+=1;occupancy[j]+=occupancy[i]*F(p)
    return gain,{'visited_states':visited,'terminal_state_tick_events':terminals,'positive_edges':edges}


def run(original,candidates,programs,folder):
    start=time.process_time();code=Path(__file__).parent
    ref=original/'authenticated_v1/044/outer/source/reference';sys.path.insert(0,str(ref))
    import data_contract as dc
    import value_graph as vg
    seal=json.loads((folder/'INPUT_SEAL.json').read_text())
    protocol_raw=(code/'PROTOCOL.json').read_bytes();protocol=json.loads(protocol_raw)
    sha=lambda b:hashlib.sha256(b).hexdigest()
    assert sha(protocol_raw)==seal['protocol_sha256']
    assert sha((folder/'SEEDS.private.bin').read_bytes())==seal['seeds_sha256'] and seal['entropy_calls']==1
    result=json.loads((folder/'RESULT.json').read_text())
    assert result['status']=='COMPLETE_FROZEN_INDEPENDENT_CONFIRMATION' and result['worlds']==512
    observations=[json.loads(line) for line in (folder/'OBSERVATIONS.jsonl').read_text().splitlines()]
    assert len(observations)==512 and [r['ordinal'] for r in observations]==list(range(512))
    heads={}
    for arm in ('KEEP','EDIT','GD128_FULL','GD128_EIGHTH','REPAIR_EDIT','REPAIR_GD128_EIGHTH'):
        raw=(candidates/(arm+'.MODEL.json.gz')).read_bytes()
        assert sha(raw)==seal['candidate_pins'][arm+'.MODEL.json.gz']['sha256']
        heads[arm]=dc.head(json.loads(gzip.decompress(raw)))
    model=json.loads(gzip.decompress((candidates/'KEEP.MODEL.json.gz').read_bytes()))
    positive=bytes(int(x>0) for x in model['coordinates']);n=len(positive)
    tables={(x['dt'],x['drive']):np.asarray(x['matrix'],dtype='<f8') for x in model['core']['tables']}
    stats_values={domain:{arm:[] for arm in protocol['arms']} for domain in protocol['domains']}
    events={d:0 for d in protocol['domains']};all_states=0;passes=0;action_checks=0;source_words=0
    total_paths={'visited_states':0,'terminal_state_tick_events':0,'positive_edges':0}
    native_runs=json.loads((folder/'NATIVE_RUNS.json').read_text());assert len(native_runs)==8
    for batch in range(8):
        raw_in=(folder/f'native_{batch:02}.input.private.bin').read_bytes();rin=Reader(raw_in)
        raw_out=(folder/f'native_{batch:02}.output.private.bin').read_bytes();rout=Reader(raw_out)
        assert sha(raw_in)==native_runs[batch]['input_sha256'] and sha(raw_out)==native_runs[batch]['output_sha256']
        assert rin.take(8)==b'HBELIF01' and rin.u32()==n and rin.u32()==64
        assert rin.take(n)==positive and rin.take(32)==np.asarray(model['confusion'],dtype='<f8').tobytes()
        assert rout.take(8)==b'HBELIFO1' and rout.u32()==64
        for offset in range(64):
            ordinal=batch*64+offset;row=observations[ordinal];path=folder/f'world_{ordinal:03}'
            graph_raw=gzip.decompress((path/'graph.private.json.gz').read_bytes());assert sha(graph_raw)==row['graph_sha256']
            graph=json.loads(graph_raw);public=graph['public'];states=graph['states'];count=len(states)
            with np.load(path/'inputs.private.npz',allow_pickle=False) as saved:
                x=saved['inputs'].copy();hidden=saved['hidden'].copy();base_scores={a:saved[a+'_scores'].copy() for a in heads}
            assert sha(hidden.tobytes())==row['hidden_sha256']
            assert vg.strict_hidden(model,x).tobytes()==hidden.tobytes()
            for arm,head in heads.items():assert vg.strict_scores(head,hidden)[0].tobytes()==base_scores[arm].tobytes()
            prior=np.zeros(n,dtype='<f8');coordinates=np.asarray(model['coordinates'][:model['n_grid']])
            for target in (public['prior_distance'],-public['prior_distance']):
                indices=np.flatnonzero(coordinates==target);assert len(indices)==1;prior[int(indices[0])]+=.5
            assert rin.take(8*n)==prior.tobytes()
            for duration,drive in zip(public['duration'],public['drive']):assert rin.take(8*n*n)==tables[(duration,drive)].tobytes()
            assert rin.take(48)==np.asarray(public['reliability'],dtype='<f8').tobytes()
            keys=rin.u32();assert rin.u32()==count
            histories=[]
            for _ in range(keys):
                tick=rin.u8();size=rin.u8();history=tuple((rin.u8(),rin.u8()) for _ in range(size))
                assert all(0<t<=tick and y in (0,1) for t,y in history)
                histories.append((tick,history))
            old=base_scores['KEEP']
            for i,state in enumerate(states):
                key=rin.u32();assert histories[key]==(state['tick'],tuple((h['observation_tick'],h['observation']) for h in state['history']))
                assert rin.take(48)==np.asarray(old[i],dtype='<f8').tobytes()
            assert rout.u32()==count
            intervals=np.empty((count,2));native=np.empty((count,6));swaps=[]
            for i in range(count):
                intervals[i]=rout.f64(2);native[i]=rout.f64(6);swaps.append(rout.u8())
            ref_p=np.asarray(graph['posterior']);p=x[:,83]
            assert np.all(intervals[:,0]<=p) and np.all(p<=intervals[:,1])
            assert np.all(intervals[:,0]<=ref_p) and np.all(ref_p<=intervals[:,1])
            for i,swap in enumerate(swaps):
                expected=old[i].copy()
                should_swap=(intervals[i,0]>.5 and old[i,4]>old[i,5]) or (intervals[i,1]<.5 and old[i,5]>old[i,4])
                assert swap==int(should_swap)
                if swap:expected[4],expected[5]=expected[5],expected[4]
                assert expected.tobytes()==native[i].tobytes()
            oracle_sign=old.copy()
            flipped=((ref_p>.5)&(old[:,4]>old[:,5]))|((ref_p<.5)&(old[:,5]>old[:,4]))
            oracle_sign[flipped,4]=old[flipped,5];oracle_sign[flipped,5]=old[flipped,4]
            full=old.copy();full[:,4]=1-2*p;full[:,5]=2*p-1
            oracle_full=old.copy();oracle_full[:,4]=1-2*ref_p;oracle_full[:,5]=2*ref_p-1
            score_map=dict(base_scores,NATIVE_INTERVAL_SIGN=native,COMPILED_PROBABILITY_HEAD=full,
                DIRECT_SOURCE_PROBABILITY_NO_EDIT=full,ORACLE_SIGN_COUNTERFACTUAL=oracle_sign,ORACLE_FULL_COUNTERFACTUAL=oracle_full)
            values={};actions={};masks=np.asarray(graph['masks'],dtype=bool)
            with np.load(path/'evaluations.private.npz',allow_pickle=False) as saved:
                assert saved['native_scores'].tobytes()==native.tobytes() and saved['intervals'].tobytes()==intervals.tobytes()
                for arm in protocol['arms']:
                    action=saved[arm+'_actions'];stored=saved[arm+'_values']
                    predicted=np.where(masks,score_map[arm],-np.inf).argmax(1) if arm in score_map else np.full(count,{'STOP':0,'SUBMIT_0':4,'SUBMIT_1':5}[arm])
                    assert np.array_equal(action,predicted)
                    exact=policy_values(graph,action)
                    assert all(float(v)==s for v,s in zip(exact,stored))
                    assert float(exact[graph['initial']])==row['utilities'][arm]
                    actions[arm]=action.copy();values[arm]=exact;passes+=1;action_checks+=count
            keep=values['KEEP'];native_values=values['NATIVE_INTERVAL_SIGN'];initial=graph['initial']
            assert all(a>=b for a,b in zip(native_values,keep))
            gain,path_counts=path_and_occupancy(graph,actions['KEEP'],actions['NATIVE_INTERVAL_SIGN'])
            assert gain==native_values[initial]-keep[initial]
            assert gain==F(int(row['native_exact_gain']['numerator']),int(row['native_exact_gain']['denominator']))
            assert bool(gain>=F(1,1024))==row['positive_event'];events[row['domain']]+=int(row['positive_event'])
            for k,v in path_counts.items():assert v==row['path_check'][k];total_paths[k]+=v
            for arm,exact in values.items():
                difference=float(exact[initial]-keep[initial]);assert difference==row['differences'][arm]
                stats_values[row['domain']][arm].append(difference)
            all_states+=count;source_words+=count*(85+49+6*6)
        assert rin.at==len(raw_in) and rout.at==len(raw_out)
        print(json.dumps({'readback_worlds':(batch+1)*64,'cpu':time.process_time()-start}),flush=True)
    for domain in protocol['domains']:
        for arm,values in stats_values[domain].items():
            report=result['statistics'][domain][arm]
            mean=math.fsum(values)/256
            assert report['mean_gain']==mean and report['losses']==sum(v<0 for v in values)
            assert report['minimum_gain']==min(values) and report['maximum_gain']==max(values)
            if arm!='KEEP':
                bound=protocol['unconditional_mean_bounds']['difference_bounds'][domain]
                assert report['unconditional_hoeffding_lower']==mean-bound*math.sqrt(2*math.log(1040)/256)
        event=result['positive_event_gates'][domain];assert event['successes']==events[domain]
        q=F(event['lower_probability']);a,d=q.numerator,q.denominator;k=events[domain]
        numerator=sum(math.comb(256,j)*a**j*(d-a)**(256-j) for j in range(k,257)) if k else 0
        denominator=d**256
        assert numerator*80<=denominator
        assert event['conditional_mean_lower_under_nonnegative_gain_theorem']==event['lower_probability']/1024
        if 'tail_numerator_sha256' in event:
            assert sha(numerator.to_bytes((numerator.bit_length()+7)//8,'big'))==event['tail_numerator_sha256']
            assert sha(denominator.to_bytes((denominator.bit_length()+7)//8,'big'))==event['tail_denominator_sha256']
    assert total_paths==result['independent_stopping_path_check']
    verification={'status':'COMPLETE_INDEPENDENT_SOURCE_AND_EXACT_READBACK','worlds':512,'states':all_states,
        'exact_policy_DP_passes':passes,'actions_and_exact_values_verified':action_checks,
        'source_feature_hidden_score_words_checked':source_words,'all_native_input_model_schedule_histories_bound':True,
        'all_native_output_protections_bound':True,'exact_positive_event_bounds_verified':True,'path_and_terminal_attribution_verified':True,
        'additional_hidden_and_readout_work':vg.WORK,'new_random_worlds':0,'parameter_or_gate_changes':0,
        'cpu_seconds':time.process_time()-start}
    (folder/'INDEPENDENT_READBACK.json').write_text(json.dumps(verification,indent=2)+'\n')
    pins={str(f.relative_to(folder)):{'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())} for f in sorted(folder.rglob('*')) if f.is_file() and f.name!='COMPLETE_MEMBER_PINS.json'}
    (folder/'COMPLETE_MEMBER_PINS.json').write_text(json.dumps(pins,indent=2)+'\n')
    print(json.dumps(verification),flush=True)


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
