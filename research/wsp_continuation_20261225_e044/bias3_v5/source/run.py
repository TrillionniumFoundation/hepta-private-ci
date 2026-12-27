"""Fixed original-bias programs, finite-state qualification, selection and rollback."""
from collections import Counter
from fractions import Fraction as F
import json,os,platform,time,zlib
from pathlib import Path
import numpy as np
import bias_program as program
import checkpoint_edit as edit
import context
import semantic_actor as scoring
import worlds as w
import contracts
from io_helpers import pin,save,load

HERE=Path(__file__).resolve().parent

def source_pins():
    return {str(p.relative_to(HERE)):pin(p.read_bytes()) for p in sorted(HERE.rglob('*.py'))}

def runtime_record():
    keys=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')
    environment={key:os.environ.get(key) for key in keys};assert all(v=='1' for v in environment.values())
    try:
        from threadpoolctl import threadpool_info
        pools=[{key:p.get(key) for key in ('internal_api','prefix','version','num_threads')} for p in threadpool_info()]
        assert all(p['num_threads']==1 for p in pools)
    except ImportError:pools=None
    return {'numpy':np.__version__,'python':platform.python_version(),'thread_environment':environment,
        'observed_pools':pools,'threads_requested':1,'zlib':zlib.ZLIB_RUNTIME_VERSION}

def checked(root):
    p=load(root/'PROTOCOL.json');assert p['sources']==source_pins()
    raw=(root/'MODEL.private.json.gz').read_bytes();assert pin(raw)==p['model']
    model=edit.decode(raw);assert 'nominal_raw' not in model
    assert list(map(F,p['gammas']))==list(program.GAMMAS)
    assert p['report_all']==['e6','zero_bias3',*['bias_g'+str(k) for k in range(5)],*contracts.ALIASES]
    return p,model,raw

def record(pmf):
    return {'calls':str(pmf['calls']),'mean':str(pmf['mean']),'fees':str(pmf['fees']),
        'completion':str(pmf['completion']),'payoff':[[str(r),str(p)] for r,p in sorted(pmf['payoff'].items())]}

def read_candidate(root,entry):
    raw=(root/entry['file']).read_bytes();assert pin(raw)=={k:entry[k] for k in ('bytes','sha256')}
    assert pin(program.bias_words(raw))==entry['saved_bias']
    recipe_raw=(root/entry['recipe']['file']).read_bytes()
    assert pin(recipe_raw)=={k:entry['recipe'][k] for k in ('bytes','sha256')}
    recipe=json.loads(recipe_raw);assert recipe==program.program(F(recipe['gamma']))
    return raw,recipe

def programs(root):
    started,cpu=time.monotonic(),time.process_time();p,_,base=checked(root);radius=F(p['radius'])
    assert not (root/'EVALUATION_LAW.private.json').exists() and not (root/'FULL_BASE.private.json.gz').exists()
    candidates={}
    for k,gamma in enumerate(program.GAMMAS):
        label='bias_g'+str(k);recipe=program.program(gamma);raw,receipt=program.apply(base,recipe,radius)
        name=label+'.private.json.gz';recipe_name=label+'.program.json'
        with (root/name).open('xb') as stream:stream.write(raw)
        recipe_pin=save(root/recipe_name,recipe)
        candidates[label]={'file':name,**pin(raw),'recipe':{'file':recipe_name,**recipe_pin},
            'saved_bias':pin(program.bias_words(raw)),'edit':receipt}
    zero,receipt=edit.apply(base,np.zeros((3,49)),radius);assert zero==base
    save(root/'ZERO_EDIT_RECEIPT.json',receipt)
    result={'schema':'hepta-bias3-v5-programs-complete','candidate_files':candidates,'runtime':runtime_record(),
        'source_pins':source_pins(),'parameter_fit_calls':0,'gradient_calls':0,'teacher_target_calls':0,
        'worlds_generated':0,'independent_law_loaded':False,'production_adoption':False,
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started}
    ident=save(root/'PROGRAMS_COMPLETE.json',result)
    print(json.dumps({'phase':'programs_complete','identity':ident,'CPU_seconds':result['CPU_seconds']}),flush=True)

def select(root,expected_programs):
    started,cpu=time.monotonic(),time.process_time();p,model,base=checked(root);radius,eta=F(p['radius']),F(p['eta'])
    assert not (root/'EVALUATION_LAW.private.json').exists() and not (root/'FULL_BASE.private.json.gz').exists()
    prior=(root/'PROGRAMS_COMPLETE.json').read_bytes();assert pin(prior)['sha256']==expected_programs;prepared=json.loads(prior)
    assert prepared['runtime']==runtime_record() and prepared['source_pins']==source_pins()
    ctx,_,own,enumeration=context.load_model_context(model);base_actor=scoring.make_actor(ctx,base,base)
    own=own.__class__(base_actor,ctx);actors={'e6':base_actor};identities={'e6':pin(base)['sha256']}
    for label,entry in prepared['candidate_files'].items():
        raw,recipe=read_candidate(root,entry);assert program.apply(base,recipe,radius)[0]==raw
        actors[label]=scoring.make_actor(ctx,base,raw);identities[label]=pin(raw)['sha256']
    counts=Counter();pmfs={label:[] for label in actors};qualifications=[]
    qualified={label:True for label in actors};prefix={label:True for label in actors};monotone={label:True for label in actors}
    publics=w.sample(p['selection_seed'],p['selection_worlds'],'selection-bias3-v5');save(root/'SELECTION_PUBLICS.json',publics)
    for number,public in enumerate(publics):
        world=w.prepare(ctx,base_actor,own,enumeration,public,model,eta,counts,teacher=False)
        assert counts['augmented_states']<=p['caps']['selection_augmented_states']
        if number==0:
            ix=[0,len(world['states'])//2,len(world['states'])-1]
            save(root/'MATERIALIZATION_FIXTURE.private.json',{'public':public,'states':[world['states'][i] for i in ix]})
        actions,qs=scoring.family_actions(world,actors,identities,counts);row={'world':number,'qualifications':qs,'calls_bound':{}}
        for label in actors:
            pmf=w.evaluate(world,actions[label]);pmfs[label].append(pmf)
            qualified[label]&=qs[label]['qualified'];prefix[label]&=qs[label]['prefix_qualified'];monotone[label]&=qs[label]['score_monotone_qualified']
            if qs[label]['prefix_qualified']:
                assert pmf['calls']<=pmfs['e6'][-1]['calls'];row['calls_bound'][label]=True
            else:row['calls_bound'][label]=None
        qualifications.append(row);print(json.dumps({'phase':'selection','completed':number+1}),flush=True)
    save(root/'SELECTION_QUALIFICATIONS.private.json.gz',qualifications)
    metrics={label:w.pool(rows,eta) for label,rows in pmfs.items()};baseline=metrics['e6']
    assert all(qualified[label]==(prefix[label] and monotone[label]) for label in actors)
    selected,gates=contracts.choose(metrics,prefix,monotone,['bias_g'+str(k) for k in range(5)])
    result={'schema':'hepta-bias3-v5-candidates-sealed','selected_labels':selected,'candidate_files':prepared['candidate_files'],
        'selection_metrics':{k:w.summary.display(v) for k,v in metrics.items()},'decisions':gates,
        'program_receipt':pin(prior),'runtime':runtime_record(),'source_pins':source_pins(),'counts':dict(counts),
        'parameter_fit_calls':0,'gradient_calls':0,'independent_law_loaded':False,'test_worlds_generated':0,
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,'production_adoption':False}
    ident=save(root/'CANDIDATES_SEALED.json',result)
    print(json.dumps({'phase':'sealed','identity':ident,'selected_labels':selected,'CPU_seconds':result['CPU_seconds']}),flush=True)

def materialize(root,expected_seal,original):
    started,cpu=time.monotonic(),time.process_time();p,model,base=checked(root)
    raw=(root/'CANDIDATES_SEALED.json').read_bytes();assert pin(raw)['sha256']==expected_seal;seal=json.loads(raw)
    assert seal['runtime']==runtime_record() and seal['source_pins']==source_pins()
    assert not (root/'TEST_RANDOMNESS_AFTER_SEAL.json').exists()
    full_base=original.read_bytes();assert pin(full_base)==p['checkpoint'];reduced=edit.decode(full_base)
    evaluation={'raw':reduced.pop('nominal_raw'),'n_grid':reduced['n_grid']};assert edit.canonical(reduced)==edit.canonical(model)
    with (root/'FULL_BASE.private.json.gz').open('xb') as stream:stream.write(full_base)
    assert save(root/'EVALUATION_LAW.private.json',evaluation)==p['evaluation_law']
    (root/'full').mkdir(exist_ok=False);(root/'staged').mkdir(exist_ok=False)
    radius=F(p['radius']);ctx,_,_,_=context.load_model_context(model);fixture=load(root/'MATERIALIZATION_FIXTURE.private.json')
    noop,zero_receipt=edit.apply(full_base,np.zeros((3,49)),radius);assert noop==full_base
    entries={};predictions=0
    for label in ('e6',*seal['candidate_files']):
        if label=='e6':learner,full,receipt=base,full_base,zero_receipt
        else:
            learner,recipe=read_candidate(root,seal['candidate_files'][label]);full,receipt=program.apply(full_base,recipe,radius)
        assert program.bias_words(full)==program.bias_words(learner)
        reduced=edit.decode(full);reduced.pop('nominal_raw');assert edit.canonical(reduced)==edit.canonical(edit.decode(learner))
        left_actor=scoring.make_actor(ctx,base,learner);right_actor=scoring.make_actor(ctx,full_base,full)
        for state in fixture['states']:
            left=left_actor.predict(fixture['public'],state);right=right_actor.predict(fixture['public'],state);predictions+=2
            for key in ('q','belief','mass','bank','logit'):assert scoring.words_equal(left[key],right[key])
        name='FULL_BASE.private.json.gz' if label=='e6' else 'full/'+label+'.private.json.gz'
        if label!='e6':
            with (root/name).open('xb') as stream:stream.write(full)
        entries[label]={'file':name,**pin(full),'saved_bias':pin(program.bias_words(full)),'edit':receipt}
    selected=seal['selected_labels'];assert set(selected)==set(contracts.ALIASES)
    assert all(label in entries for label in selected.values())
    all_entries={label:entries['e6' if label=='zero_bias3' else selected.get(label,label)] for label in p['report_all']}
    staging={}
    for alias in contracts.ALIASES:
        staged=all_entries[alias];payload=(root/staged['file']).read_bytes();name='staged/'+alias+'.private.json.gz'
        with (root/name).open('xb') as stream:stream.write(payload)
        staging[alias]={'file':name,'edit':staged['edit'],**pin(payload)}
    result={'schema':'hepta-bias3-v5-full-materialization','seal_sha256':expected_seal,'full_checkpoints':all_entries,
        'staging':staging,'selected_labels':selected,'base':pin(full_base),
        'learner_base':pin(base),'zero_full_checkpoint_byte_identity':True,'all_saved_bias_words_match_seal':True,
        'actual_original_predict_calls':predictions,'runtime':runtime_record(),'source_pins':source_pins(),
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,'test_worlds_generated':0,'production_adoption':False}
    ident=save(root/'FULL_MATERIALIZATION.json',result)
    print(json.dumps({'phase':'materialized','identity':ident,'CPU_seconds':result['CPU_seconds'],'Actor_calls':predictions}),flush=True)

def evaluate(root,expected_seal,expected_materialization):
    started,cpu=time.monotonic(),time.process_time();p,_,_=checked(root)
    seal_raw=(root/'CANDIDATES_SEALED.json').read_bytes();assert pin(seal_raw)['sha256']==expected_seal;seal=json.loads(seal_raw)
    mat_raw=(root/'FULL_MATERIALIZATION.json').read_bytes();assert pin(mat_raw)['sha256']==expected_materialization;mat=json.loads(mat_raw)
    assert mat['seal_sha256']==expected_seal and seal['runtime']==runtime_record()==mat['runtime']
    assert mat['selected_labels']==seal['selected_labels'] and set(mat['staging'])==set(contracts.ALIASES)
    assert seal['source_pins']==source_pins()==mat['source_pins']
    full_base=(root/'FULL_BASE.private.json.gz').read_bytes();assert pin(full_base)==p['checkpoint']==mat['base'];model=edit.decode(full_base)
    ctx,_,own,enumeration=context.load_model_context(model);actors={};identities={}
    for label in p['report_all']:
        entry=mat['full_checkpoints'][label];raw=(root/entry['file']).read_bytes();assert pin(raw)=={k:entry[k] for k in ('bytes','sha256')}
        assert pin(program.bias_words(raw))==entry['saved_bias']
        actors[label]=scoring.make_actor(ctx,full_base,raw);identities[label]=pin(raw)['sha256']
    assert next(iter(actors))=='e6';own=own.__class__(actors['e6'],ctx)
    assert pin((root/'EVALUATION_LAW.private.json').read_bytes())==p['evaluation_law']
    ev=load(root/'EVALUATION_LAW.private.json');independent=context.load_independent(ev['raw'],ev['n_grid'])
    seed=int.from_bytes(os.urandom(16),'big')
    save(root/'TEST_RANDOMNESS_AFTER_SEAL.json',{'seed':seed,'seal_sha256':expected_seal,'materialization_sha256':expected_materialization})
    publics=w.sample(seed,p['test_worlds'],'test-bias3-v5');save(root/'TEST_PUBLICS.json',publics)
    eta=F(p['eta']);counts=Counter();records=[];qualifications=[];audits=[]
    prefix={label:True for label in actors};monotone={label:True for label in actors}
    outcomes={law:{label:[] for label in actors} for law in ('learned','independent')}
    for number,public in enumerate(publics):
        world=w.prepare(ctx,actors['e6'],own,enumeration,public,model,eta,counts,teacher=False)
        assert counts['augmented_states']<=p['caps']['test_augmented_states']
        _,eval_law,eval_posterior,correction=w.graph(ctx,actors['e6'],independent,enumeration,public,model,world['states'])
        actions,qs=scoring.family_actions(world,actors,identities,counts);assert actions['zero_bias3']==actions['e6']
        case={'world':number,'laws':{},'actions':{k:pin(v) for k,v in actions.items()}}
        qr={'world':number,'qualifications':qs,'calls_bound':{}}
        for label in actors:
            prefix[label]&=qs[label]['prefix_qualified'];monotone[label]&=qs[label]['score_monotone_qualified']
        for law,evaluator in [('learned',None),('independent',(eval_law,eval_posterior))]:
            case['laws'][law]={};qr['calls_bound'][law]={}
            for label in actors:
                pmf=w.evaluate(world,actions[label],evaluator);outcomes[law][label].append(pmf);case['laws'][law][label]=record(pmf)
                observed=pmf['calls']<=outcomes[law]['e6'][-1]['calls']
                if qs[label]['prefix_qualified']:assert observed
                qr['calls_bound'][law][label]={'observed':observed,'prefix_certificate':True if qs[label]['prefix_qualified'] else None}
        records.append(case);qualifications.append(qr)
        audits.append({'world':number,'physical_states':len(world['states']),'augmented_states':len(world['augmented']['keys']),
            'normalization_max':max(world['normalization_max'],correction)})
        print(json.dumps({'phase':'test','completed':number+1}),flush=True)
    save(root/'TEST_PMF_RECORDS.private.json.gz',records);save(root/'TEST_QUALIFICATIONS.private.json.gz',qualifications)
    metrics={law:{label:w.pool(rows,eta) for label,rows in groups.items()} for law,groups in outcomes.items()}
    gates={law:contracts.test_gates(groups,prefix,monotone) for law,groups in metrics.items()}
    component_gates={law:{label:contracts.components(metric,groups['e6'],prefix[label],monotone[label])
        for label,metric in groups.items()} for law,groups in metrics.items()}
    rollback=rollback_staging(root,mat,full_base,gates)
    result={'schema':'hepta-bias3-v5-result','completed':True,'seal_sha256':expected_seal,'materialization_sha256':expected_materialization,
        'metrics':{law:{label:w.summary.display(m) for label,m in groups.items()} for law,groups in metrics.items()},
        'test_semantic_qualification':{label:{'prefix':prefix[label],'score_monotone':monotone[label]} for label in actors},
        'finite_test_gates':gates,'component_gates_all_arms':component_gates,
        'rollback':rollback,'counts':dict(counts),'test_worlds':p['test_worlds'],
        'selected_labels':seal['selected_labels'],'world_audits':audits,'source_pins':source_pins(),'runtime':seal['runtime'],
        'parameter_fit_calls':0,'gradient_calls':0,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,
        'production_adoption':False,'new_market_data':False,
        'scope':'fixed three-bias programs; original Actor; strict versus original-J selection contracts; no fitting or same-objective Adam comparison; finite laws only'}
    save(root/'RESULT.json',result);print(json.dumps({'phase':'completed','CPU_seconds':result['CPU_seconds'],'rollback':rollback}),flush=True)

def rollback_staging(root,materialized,before,gates):
    results={}
    for label,stage in materialized['staging'].items():
        path=root/stage['file'];current=path.read_bytes();assert pin(current)=={k:stage[k] for k in ('bytes','sha256')}
        failures={law:[key for key,ok in group[label].items() if not ok] for law,group in gates.items()}
        if current==before:status='no_edit'
        elif any(failures.values()):
            inverse=edit.restore(current,before,stage['edit']);temporary=path.with_suffix(path.suffix+'.inverse.tmp')
            with temporary.open('xb') as stream:stream.write(inverse);stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,path);assert path.read_bytes()==before;status='rejected_and_restored_before_bytes'
        else:status='retained_research_candidate_no_production_adoption'
        results[label]={'status':status,'finite_test_failed_gates':failures,'before':pin(before),'staged_candidate':pin(current),
            'after':pin(path.read_bytes()),'immutable_evidence_retained':True}
    save(root/'RESEARCH_ROLLBACK_RECEIPT.json',results);return results
