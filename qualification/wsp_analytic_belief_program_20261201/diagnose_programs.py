"""Evaluate compiled/source programs and explicit controls on disclosed graphs."""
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


def run(candidates,confirmation,source):
    start=time.process_time()
    code=Path(__file__).parent
    sys.path.insert(0,str(code.parent/'wsp_robust_actual_replay_20261201'))
    from validate import exact_values
    sys.path.insert(0,str(code.parent/'wsp_repair_capacity_20261201'))
    from diagnose import occupied
    old_model=json.loads(gzip.decompress((candidates/'KEEP.MODEL.json.gz').read_bytes()))
    sign_program={'schema':'hepta-interval-terminal-permutation-v1','program_kind':'native_control_with_fixed_permutation_weights',
        'domain_changed_from_B49_weight_edit':True,'base_model_unchanged':True,
        'permutation_weights':[[[1.,0.],[0.,1.]],[[0.,1.],[1.,0.]]],
        'condition':'strict supplied-law probability interval sign disagrees with original terminal order; otherwise identity',
        'implementation':'swap original terminal score words directly; no arithmetic blend or probability re-encoding',
        'native_source_sha256':hashlib.sha256((code/'native_belief.rs').read_bytes()).hexdigest(),
        'allowed_information':'model tables, known public future schedule, completed observation history; no realized future labels'}
    packed=gzip.compress((json.dumps({'schema':'joint-policy-with-analytic-program-v1','base_model':old_model,'head_program':sign_program},sort_keys=True,separators=(',',':'))+'\n').encode(),mtime=0)
    (source/'SIGN_PROGRAM.MODEL.json.gz').write_bytes(packed)
    assert json.loads(gzip.decompress(packed))['base_model']==old_model
    probability_model=json.loads(gzip.decompress((source/'PROBABILITY_PROGRAM.MODEL.json.gz').read_bytes()))
    assert probability_model['base_model']==old_model
    coefficients=np.asarray(probability_model['head_program']['terminal_affine_weights'])
    assert np.array_equal(coefficients,np.array([[-2.,1.],[2.,-1.]]))
    native_raw=(source/'NATIVE_OUTPUT.private.bin').read_bytes();view=memoryview(native_raw)
    assert view[:8].tobytes()==b'HBELIFO1'
    count=struct.unpack_from('<I',view,8)[0];assert count==128
    at=12
    output=source/'quality';output.mkdir(exist_ok=False)
    arms=('KEEP','NATIVE_INTERVAL_SIGN','ORACLE_SIGN_COUNTERFACTUAL','COMPILED_PROBABILITY_HEAD',
          'DIRECT_SOURCE_PROBABILITY_NO_EDIT','ORACLE_FULL_COUNTERFACTUAL','STOP','SUBMIT_0','SUBMIT_1')
    rows=[];checked_states=0;minimum_gain=F(0);source_enclosed=oracle_enclosed=0
    for ordinal in range(128):
        folder=confirmation/f'world_{ordinal:03}'
        graph=json.loads(gzip.decompress((folder/'graph.private.json.gz').read_bytes()))
        with np.load(folder/'arrays.private.npz',allow_pickle=False) as data:
            old=data['KEEP_scores'].copy();old_actions=data['KEEP_actions'].copy()
        with np.load(source/f'world_{ordinal:03}.source.private.npz',allow_pickle=False) as data:
            p=data['inputs'][:,83].copy()
        n=struct.unpack_from('<I',view,at)[0];at+=4;assert n==len(old)
        interval=np.empty((n,2));native=np.empty((n,6));swapped=np.empty(n,dtype=bool)
        for i in range(n):
            interval[i]=struct.unpack_from('<dd',view,at);at+=16
            native[i]=struct.unpack_from('<6d',view,at);at+=48
            swapped[i]=view[at]!=0;at+=1
        ref=np.asarray(graph['posterior']);masks=np.asarray(graph['masks'],dtype=bool)
        assert np.all(interval[:,0]<=p) and np.all(interval[:,1]>=p)
        assert np.all(interval[:,0]<=ref) and np.all(interval[:,1]>=ref)
        source_enclosed+=n;oracle_enclosed+=n
        assert native[:,:4].tobytes()==old[:,:4].tobytes()
        for i in range(n):
            expected=old[i].copy()
            if swapped[i]:
                assert (interval[i,0]>.5 and old[i,4]>old[i,5]) or (interval[i,1]<.5 and old[i,5]>old[i,4])
                expected[4],expected[5]=expected[5],expected[4]
            assert expected.tobytes()==native[i].tobytes()
        oracle_sign=old.copy()
        flip=((ref>.5)&(old[:,4]>old[:,5]))|((ref<.5)&(old[:,5]>old[:,4]))
        oracle_sign[flip,4]=old[flip,5];oracle_sign[flip,5]=old[flip,4]
        source_full=old.copy();source_full[:,4]=1-2*p;source_full[:,5]=2*p-1
        compiled=old.copy()
        direct_input=np.column_stack((p,np.ones(n)))
        compiled[:,4:6]=(direct_input[:,None,:]*coefficients[None,:,:]).sum(-1)
        assert compiled.tobytes()==source_full.tobytes()
        oracle_full=old.copy();oracle_full[:,4]=1-2*ref;oracle_full[:,5]=2*ref-1
        score_map={'KEEP':old,'NATIVE_INTERVAL_SIGN':native,'ORACLE_SIGN_COUNTERFACTUAL':oracle_sign,
            'COMPILED_PROBABILITY_HEAD':compiled,'DIRECT_SOURCE_PROBABILITY_NO_EDIT':source_full,
            'ORACLE_FULL_COUNTERFACTUAL':oracle_full}
        arrays={};values={};actions={}
        for arm in arms:
            if arm in score_map:
                chosen=np.where(masks,score_map[arm],-np.inf).argmax(1)
            else:
                chosen=np.full(n,{'STOP':0,'SUBMIT_0':4,'SUBMIT_1':5}[arm],dtype=np.int64)
            actions[arm]=chosen;values[arm]=exact_values(graph,chosen)
            arrays[arm+'_actions']=chosen;arrays[arm+'_values']=np.asarray([float(x) for x in values[arm]])
        assert np.array_equal(actions['KEEP'],old_actions)
        keep=values['KEEP'];native_values=values['NATIVE_INTERVAL_SIGN']
        for i in range(n):
            assert native_values[i]>=keep[i]
            if old_actions[i] in (1,2,3):
                assert actions['NATIVE_INTERVAL_SIGN'][i]==old_actions[i]
            else:
                assert actions['NATIVE_INTERVAL_SIGN'][i] in (0,4,5)
        occupancy=occupied(graph,old_actions)
        gain=sum((mass*(F(graph['terminal'][i][int(actions['NATIVE_INTERVAL_SIGN'][i])])-F(graph['terminal'][i][int(old_actions[i])]))
                  for i,mass in enumerate(occupancy) if old_actions[i] in (0,4,5)),F(0))
        initial=graph['initial']
        assert gain==native_values[initial]-keep[initial]
        gains={arm:float(values[arm][initial]-keep[initial]) for arm in arms}
        quality={arm:float(values[arm][initial]) for arm in arms}
        row={'ordinal':ordinal,'domain':'IID' if ordinal<64 else 'OOD','states':n,'gains':gains,'utilities':quality,
            'source_probability_enclosed':True,'reference_probability_enclosed':True,
            'native_sign_matches_oracle_control_words':native.tobytes()==oracle_sign.tobytes(),
            'native_noninferior_all_states':True,'native_continuation_and_stopping_invariant':True,
            'compiled_probability_matches_direct_noedit_control_words':True,
            'terminal_channel_swaps':int(swapped.sum()),
            'positive_occupancy_terminal_action_changes':sum(mass>0 and int(actions['NATIVE_INTERVAL_SIGN'][i])!=int(old_actions[i]) for i,mass in enumerate(occupancy)),
            'native_initial_gain_exact':{'numerator':str(gain.numerator),'denominator':str(gain.denominator)}}
        rows.append(row);checked_states+=n
        np.savez_compressed(output/f'world_{ordinal:03}.private.npz',**arrays)
    assert at==len(view)
    stats={}
    for domain in ('IID','OOD'):
        pop=[r for r in rows if r['domain']==domain]
        stats[domain]={}
        for arm in arms:
            gains=[r['gains'][arm] for r in pop]
            stats[domain][arm]={'n':len(pop),'mean_gain':math.fsum(gains)/len(pop),'mean_utility':math.fsum(r['utilities'][arm] for r in pop)/len(pop),
                'wins':sum(g>0 for g in gains),'ties':sum(g==0 for g in gains),'losses':sum(g<0 for g in gains),
                'minimum_gain':min(gains),'maximum_gain':max(gains)}
    result={'status':'DISCLOSED_WORLD_DIAGNOSTIC_COMPLETE','worlds':128,'states':checked_states,'statistics':stats,
        'native_all_state_noninferiority_checks':checked_states,'native_continuation_and_stopping_invariant':True,
        'native_sign_matches_oracle_control_all_words':all(r['native_sign_matches_oracle_control_words'] for r in rows),
        'compiled_probability_equals_direct_noedit_all_words':True,'source_probability_enclosures':source_enclosed,'retained_oracle_probability_enclosures':oracle_enclosed,
        'exact_policy_DP_passes':128*len(arms),'new_candidates_in_original_B49_domain':0,'expanded_scope_programs':2,
        'new_independent_quality_claim':False,'production_adoption':False,'model_input_contains_realized_future_or_oracle_posterior':False,
        'SIGN_program_gzip_sha256':hashlib.sha256(packed).hexdigest(),'NATIVE_output_sha256':hashlib.sha256(native_raw).hexdigest(),
        'cpu_seconds':time.process_time()-start}
    (output/'OBSERVATIONS.private.json').write_text(json.dumps(rows,indent=2)+'\n')
    (output/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
