"""Reconstruct frozen T6 records; no resampling, fitting or native execution."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import sys
import time

S = 1 << 32

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()

def identity(path):
    raw=path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def value_gradient(raw, model):
    """Direct stationary-policy dual recurrence, independently organized."""
    pi=[[(1-x/S)/2,(1+x/S)/2] for x in raw]
    transition=[[sum(pi[s][a]*model['transition'][s][a][n] for a in range(2)) for n in range(2)] for s in range(2)]
    immediate=[sum(pi[s][a]*model['reward'][s][a] for a in range(2)) for s in range(2)]
    values=list(model['terminal']);grad=[[0.,0.],[0.,0.]]
    for _ in range(10):
        new_values=[];new_grad=[]
        for s in range(2):
            z=sum(transition[s][n]*values[n] for n in range(2))
            k=model['beta']+2*model['gamma']*z
            row=[k*sum(transition[s][n]*grad[n][j] for n in range(2)) for j in range(2)]
            row[s]+=(model['reward'][s][1]-model['reward'][s][0])/2+k*sum((model['transition'][s][1][n]-model['transition'][s][0][n])*values[n]/2 for n in range(2))
            new_values.append(immediate[s]+model['beta']*z+model['gamma']*z*z)
            new_grad.append(row)
        values,grad=new_values,new_grad
    return sum(model['initial'][s]*values[s] for s in range(2)),[sum(model['initial'][s]*grad[s][j] for s in range(2)) for j in range(2)]

def multiply(a,b):
    product=a*b
    value=abs(product)//S
    return -value if product<0 else value

def delta(args):
    a,b,c,d,lo,hi=args
    return max(lo,min(hi,multiply(multiply(multiply(a,b),c),d)))

def run(root, source):
    sys.path.insert(0,str(source))
    from interval_credit import actual_step_lower_bound
    from observed_model import observed_models, truth_coverage, true_point_model
    cpu,wall=time.process_time(),time.perf_counter()
    load=lambda name:json.loads((root/name).read_text())
    protocol=json.loads((source/'PROTOCOL.json').read_text())
    lock=json.loads((source/'SOURCE_LOCK.json').read_text())
    for name,item in lock['files'].items():assert identity(source/name)==item,name
    for name,item in load('FIT_COMMIT.json')['files'].items():assert identity(root/name)==item,name
    raw=(root/'TRAJECTORIES.bin').read_bytes();assert raw[:9]==b'HEPTA6v1\n' and len(raw)==9437193
    trajectory=load('TRAJECTORY_MANIFEST.json')
    assert identity(root/'TRAJECTORIES.bin')=={k:trajectory[k] for k in ['bytes','sha256']}
    models=load('OBSERVED_MODELS.json');observed={(x['seed'],x['budget']):x for x in models}
    assert len(observed)==96
    all_rows=[json.loads(x) for x in (root/'OBSERVATION_PREFIXES.jsonl').read_text().splitlines()]
    assert models==all_rows
    spec_rows=load('ENVIRONMENT_SPECS.json')
    seeds=protocol['replicate_seeds'];budgets=protocol['observation_budgets']
    assert len(spec_rows)==len(seeds)==24 and [x['seed'] for x in spec_rows]==seeds
    assert len(models)==96 and set(observed)=={(s,b) for s in seeds for b in budgets}
    assert trajectory['episodes']==786432 and trajectory['transitions']==7864320
    assert trajectory['behavior_propensity']==protocol['behavior_propensity']
    assert len(trajectory['blocks'])==24
    specs={x['seed']:x for x in spec_rows}
    truths={s:true_point_model(v) for s,v in specs.items()}
    checked_prefixes=0
    for block_index,block in enumerate(trajectory['blocks']):
        assert block['seed']==seeds[block_index] and block['offset']==9+block_index*32768*12
        assert block['sampling_rng_seed']==block['seed']+protocol['sampling_seed_offset']
        assert block['episodes']==32768
        data=raw[block['offset']:block['offset']+block['bytes']]
        assert len(data)==32768*12 and hashlib.sha256(data).hexdigest()==block['sha256']
        counts={'episodes':0,'initial0':0,'visits':[[0,0],[0,0]],'next0':[[0,0],[0,0]],'reward_positive':[[0,0],[0,0]],'terminal_visits':[0,0],'terminal_positive':[0,0]}
        prefix=hashlib.sha256()
        for offset in range(0,len(data),12):
            episode=data[offset:offset+12];assert episode[0] in (0,1) and episode[-1] in (0,1)
            prefix.update(episode);state=episode[0];counts['initial0']+=state==0
            for symbol in episode[1:11]:
                assert 0<=symbol<8
                action=symbol%2;success=symbol//4;next_state=(symbol//2)%2
                counts['visits'][state][action]+=1;counts['next0'][state][action]+=next_state==0
                counts['reward_positive'][state][action]+=success;state=next_state
            counts['terminal_visits'][state]+=1;counts['terminal_positive'][state]+=episode[-1];counts['episodes']+=1
            if counts['episodes'] in protocol['observation_budgets']:
                row=observed[(block['seed'],counts['episodes'])]
                assert row['counts']==counts and row['counts_sha256']==digest(counts)
                assert row['trajectory_prefix_sha256']==prefix.hexdigest() and row['trajectory_bytes']==offset+12
                point,box=observed_models(counts,Fraction(*row['gamma']),protocol['confidence'])
                assert point==row['point_model'] and encoded(box)==encoded(row['confidence_box'])
                assert digest(point)==row['point_model_sha256'] and digest(box)==row['confidence_box_sha256']
                checked_prefixes+=1
    assert checked_prefixes==96
    journal=[json.loads(x) for x in (root/'NATIVE_CALLS.jsonl').read_text().splitlines()]
    assert len(journal)==18432
    native={};trace=hashlib.sha256()
    for i in range(0,len(journal),2):
        intent,returned=journal[i:i+2];sequence=i//2+1
        assert intent['phase']=='intent' and returned['phase']=='returned'
        assert intent['sequence']==returned['sequence']==sequence
        assert intent['monotonic_ns']<=returned['monotonic_ns']
        actual=delta(intent['arguments']);assert intent['expected']==returned['value']==actual
        trace.update((json.dumps([intent['arguments'],actual],separators=(',',':'))+'\n').encode())
        native[sequence]=(intent,actual)
    receipt=load('NATIVE_RECEIPT.json');assert receipt['calls']==9216 and receipt['trace_sha256']==trace.hexdigest()
    assert receipt['image_sha256']==protocol['native_image_sha256'] and receipt['mismatches']==0
    assert identity(root/'NATIVE_CALLS.jsonl')=={k:receipt['journal'][k] for k in ['bytes','sha256']}
    proposals=[json.loads(x) for x in (root/'PROPOSALS.jsonl').read_text().splitlines()]
    assert len(proposals)==9216
    state={};accepted={};residual=0.;gradient_residual=0.;guard_rows=[]
    for i in range(0,len(proposals),2):
        intent,finished=proposals[i:i+2];assert intent['phase']=='intent' and finished['phase']=='completed'
        key=tuple(intent[k] for k in ['seed','budget','arm']);assert key==tuple(finished[k] for k in ['seed','budget','arm'])
        before,iteration=state.get(key,([0,0],0));assert intent['before_q32']==finished['before_q32']==before
        assert intent['iteration']==finished['iteration']==iteration and intent['proposal_index']==i//2
        observation=observed[key[:2]];model=truths[key[0]] if key[2]=='oracle' else observation['point_model']
        assert intent['model_sha256']==finished['model_sha256']==digest(model)
        expected_box=None if key[2]=='oracle' else observation['confidence_box_sha256']
        assert intent['confidence_box_sha256']==finished['confidence_box_sha256']==expected_box
        score,gradient=value_gradient(before,model);residual=max(residual,abs(score-intent['point_model_value']))
        gradient_residual=max(gradient_residual,max(abs(a-b) for a,b in zip(gradient,intent['gradient'])))
        norm=math.hypot(*intent['gradient']);controlled=[x/norm for x in intent['gradient']] if norm else [0.,0.]
        assert controlled==intent['controlled_gradient'] and intent['zero_gradient']==(norm==0)
        sequences=[i+1,i+2];assert intent['native_sequences']==finished['native_sequences']==sequences
        values=[]
        for j,sequence in enumerate(sequences):
            request,actual=native[sequence]
            assert request['arguments']==intent['native_arguments'][j]==[round(-controlled[j]*S),-S,S//64,S,-S//32,S//32]
            assert request['input_gradient']==-controlled[j];values.append(actual)
        candidate=[before[j]+values[j] for j in range(2)]
        assert candidate==finished['candidate_q32'] and values==finished['native_delta_q32']
        target=0 if norm==0 else S//64;tol=4 if norm else 0;squared=sum(x*x for x in values)
        assert max(0,target-tol)**2<=squared<=(target+tol)**2
        assert squared==finished['actual_candidate_step_squared_q64'] and all(abs(x)<=9*S//10 for x in candidate)
        if key[2]=='observed_guarded':
            bound=actual_step_lower_bound(observation['confidence_box'],before,candidate,10,Fraction(*observation['gamma']))
            assert encoded(bound)==encoded(finished['guard'])
            adoption=bound['gain_lower_numerator']*100000000>bound['gain_lower_denominator']
            true_gain=value_gradient(candidate,truths[key[0]])[0]-value_gradient(before,truths[key[0]])[0]
            guard_rows.append({'accepted':adoption,'gain':true_gain,'lower':bound['gain_lower_numerator']/bound['gain_lower_denominator']})
        else:adoption=True
        assert adoption==finished['accepted'] and finished['parameter_projection_components']==finished['delta_clipped_components']==0
        after=candidate if adoption else before;assert after==finished['accepted_next_q32']
        state[key]=(after,iteration+1);accepted[key]=accepted.get(key,0)+adoption
    assert len(state)==288 and len(guard_rows)==1536 and residual<1e-12 and gradient_residual<1e-12
    expected_keys={(s,b,a) for s in seeds for b in budgets for a in protocol['arms']}
    assert set(state)==expected_keys
    fits=load('FIT_RESULTS.json')
    assert len(fits)==288 and {tuple(x[k] for k in ['seed','budget','arm']) for x in fits}==expected_keys
    for fit in fits:
        key=tuple(fit[k] for k in ['seed','budget','arm'])
        assert state[key]==(fit['parameters_q32'],16) and accepted[key]==fit['counts']['accepted']
    assessment=load('ASSESSMENT_ROWS.json');index={}
    for row in assessment:
        key=tuple(row[k] for k in ['seed','budget','arm']);assert row['parameters_q32']==state[key][0]
        score=value_gradient(row['parameters_q32'],truths[key[0]])[0];baseline=value_gradient([0,0],truths[key[0]])[0]
        residual=max(residual,abs(score-row['true_model_ndu']),abs(score-baseline-row['gain_over_zero']))
        index[key]=row
    assert len(assessment)==len(index)==288 and set(index)==expected_keys and residual<1e-12
    coverage=load('TRUTH_COVERAGE.json')
    assert len(coverage)==96 and {(x['seed'],x['budget']) for x in coverage}==set(observed)
    for row in coverage:
        expected=truth_coverage(specs[row['seed']],observed[(row['seed'],row['budget'])]['confidence_box'])
        assert all(row[k]==v for k,v in expected.items())
    seeds=protocol['replicate_seeds'];rng=random.Random(776001)
    strata=[[j for j,s in enumerate(seeds) if s%2==p] for p in (0,1)]
    plan=[[rng.choice(g) for g in strata for _ in g] for _ in range(10000)]
    summary=load('ASSESSMENT_SUMMARY.json');assert digest(plan)==summary['bootstrap_plan_sha256']
    diagnostic={'guard_proposals':len(guard_rows),
                'wrong_accepts_true_gain_nonpositive':sum(r['accepted'] and r['gain']<=0 for r in guard_rows),
                'rejected_but_true_gain_positive':sum(not r['accepted'] and r['gain']>0 for r in guard_rows),
                'rejected_but_true_gain_above_threshold':sum(not r['accepted'] and r['gain']>1e-8 for r in guard_rows),
                'lower_exceeds_binary64_gain_plus_tolerance':sum(r['lower']>r['gain']+1e-12 for r in guard_rows)}
    assert diagnostic==summary['guard_diagnostics']
    def check(gaps,reported):
        samples=sorted(sum(gaps[i] for i in row)/24 for row in plan)
        def quantile(q):
            x=q*9999;i=int(x);return samples[i]+(samples[min(i+1,9999)]-samples[i])*(x-i)
        assert statistics.mean(gaps)==reported['mean'] and [quantile(.025),quantile(.975)]==reported['paired_stratified_percentile_95']
        assert sum(x>0 for x in gaps)==reported['positive'] and sum(x<0 for x in gaps)==reported['negative']
    for budget in protocol['observation_budgets']:
        for arm in protocol['arms']:check([index[(s,budget,arm)]['gain_over_zero'] for s in seeds],summary['gain_over_zero_by_budget_arm'][str(budget)][arm])
        check([index[(s,budget,'observed_guarded')]['true_model_ndu']-index[(s,budget,'observed_unconstrained')]['true_model_ndu'] for s in seeds],summary['guarded_minus_unconstrained_same_budget'][str(budget)])
    return {'passed':True,'scope':'Record and arithmetic reconstruction only; no new independent scientific samples',
            'complete_episodes_decoded':786432,'transition_records_decoded':7864320,'prefixes_reconstructed':96,
            'native_records_checked_without_execution':9216,'parameter_chains_checked':288,'guard_bounds_recomputed':1536,
            'paired_bootstrap_summaries_recomputed':16,'score_max_abs_residual':residual,'gradient_max_abs_residual':gradient_residual,
            'scientific_outcomes_retained':summary['guard_diagnostics'],'primary_endpoint':summary['primary_endpoint'],
            'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall,
            'frozen_source_lock_sha256':identity(source/'SOURCE_LOCK.json')['sha256'],
            'audit_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('results',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parent.parent)
    args=parser.parse_args();result=run(args.results,args.source)
    with args.output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,sort_keys=True))
