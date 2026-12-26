"""Original E6 147-word edits, actual checkpoint evaluation and byte rollback."""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import json
import os
from pathlib import Path
import platform
import time
import zlib
import numpy as np
import context
import worlds as w
import fit_core
import checkpoint_edit as edit
import terminal_teacher
import actual_certificate
import real_actor
from io_helpers import pin,save,load

HERE=Path(__file__).resolve().parent
CHECKPOINT_SHA='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'


def source_pins():
    return {str(p.relative_to(HERE)):pin(p.read_bytes()) for p in sorted(HERE.rglob('*.py'))}


def runtime_record():
    keys=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')
    environment={key:os.environ.get(key) for key in keys}
    assert all(value=='1' for value in environment.values()),'thread environment must be set before NumPy import'
    try:
        from threadpoolctl import threadpool_info
        pools=[{key:p.get(key) for key in ('internal_api','prefix','version','num_threads')} for p in threadpool_info()]
        assert all(p['num_threads']==1 for p in pools)
    except ImportError:
        pools=None
    return {'numpy':np.__version__,'python':platform.python_version(),'threads_requested':1,
            'thread_environment':environment,'observed_pools':pools,'zlib':zlib.ZLIB_RUNTIME_VERSION}


def checked(root):
    p=load(root/'PROTOCOL.json');assert p['sources']==source_pins()
    raw=(root/'MODEL.private.json.gz').read_bytes();assert pin(raw)==p['model']
    model=edit.decode(raw);assert 'nominal_raw' not in model
    return p,model,raw


def record(pmf):
    return {'calls':str(pmf['calls']),'mean':str(pmf['mean']),'fees':str(pmf['fees']),'completion':str(pmf['completion']),
            'payoff':[[str(r),str(p)] for r,p in sorted(pmf['payoff'].items())]}


def checkpoint(root,label,base,delta,radius):
    raw,receipt=edit.apply(base,delta,radius);name=label+'.private.json.gz';recipe=label+'.delta.f64le'
    with (root/name).open('xb') as stream:stream.write(raw)
    words=np.asarray(delta,dtype='<f8').tobytes()
    with (root/recipe).open('xb') as stream:stream.write(words)
    return raw,{'file':name,**pin(raw),'recipe':{'file':recipe,**pin(words)},
                'saved_head':pin(actual_certificate.heads(raw).astype('<f8').tobytes()),'edit':receipt}


def read_checkpoint(root,entry):
    raw=(root/entry['file']).read_bytes();assert pin(raw)=={k:entry[k] for k in ('bytes','sha256')}
    assert pin(actual_certificate.heads(raw).astype('<f8').tobytes())==entry['saved_head']
    word=(root/entry['recipe']['file']).read_bytes();assert pin(word)=={k:entry['recipe'][k] for k in ('bytes','sha256')}
    return raw,np.frombuffer(word,dtype='<f8').reshape(3,49)


def fit(root):
    started,cpu=time.monotonic(),time.process_time();p,model,base=checked(root)
    assert not (root/'EVALUATION_LAW.private.json').exists() and not (root/'FULL_BASE.private.json.gz').exists()
    eta,ridge,radius=F(p['eta']),F(p['ridge']),F(p['radius']);prices=list(map(F,p['shadow_prices']))
    ctx,actor,own,enumeration=context.load_model_context(model);counts=Counter()
    gram=np.zeros((3,49,49));rhs=np.zeros((4,3,49));constant=np.zeros(4);teachers=[]
    publics=w.sample(p['train_seed'],p['train_worlds'],'train-v3');save(root/'TRAIN_PUBLICS.json',publics)
    for number,public in enumerate(publics):
        world=w.prepare(ctx,actor,own,enumeration,public,model,eta,counts,teacher=False)
        assert counts['augmented_states']<=p['caps']['train_augmented_states']
        if number==0:
            ix=[0,len(world['states'])//2,len(world['states'])-1]
            save(root/'MATERIALIZATION_FIXTURE.private.json',{'public':public,'states':[world['states'][i] for i in ix]})
        physical=np.asarray([i for i,_ in world['augmented']['keys']]);features=world['hidden'][physical]
        legal=np.asarray([world['law']['masks'][i][1:4] for i in physical]);weight=1./(p['train_worlds']*int(legal.sum()))
        indices=[np.flatnonzero(legal[:,a]) for a in range(3)];x=[features[ix] for ix in indices]
        for a in range(3):gram[a]+=weight*(x[a].T@x[a])
        case={'world':number,'e6':record(w.evaluate(world,w.actions(world,None,'e6'))),'teacher':{}};previous=None
        for k,price in enumerate(prices):
            teacher=terminal_teacher.compile_teacher(world,actor.sigmoid,eta,price);pmf=w.evaluate(world,teacher['actions'])
            assert teacher['root']==w.risk.support_value(pmf,eta)-price*pmf['calls']
            assert previous is None or pmf['calls']<=previous;previous=pmf['calls']
            case['teacher'][str(price)]={'penalized_root':str(teacher['root']),'unpenalized_pmf':record(pmf)}
            counts['teacher_exact_argmax_checks']+=teacher['exact_argmax_checks']
            for a,ix in enumerate(indices):
                y=np.asarray([float(teacher['targets'][n][a]-F(float(world['out'][physical[n],a]))) for n in ix])
                rhs[k,a]+=weight*(x[a].T@y);constant[k]+=weight*float(y@y)
        teachers.append(case);print(json.dumps({'phase':'fit_graph','completed':number+1}),flush=True)
    gram=(gram+gram.transpose(0,2,1))/2
    for block in gram:block+=float(ridge)*np.eye(49)
    np.savez(root/'COMPILED_QUADRATICS.npz',gram=gram,rhs=rhs,constant=constant)
    now=time.process_time();pivots=fit_core.exact_spd_margin(gram,ridge/2);ldl_cpu=time.process_time()-now
    candidates={};proofs={};solver_cpu={'direct':0.,'adam':0.};cert_cpu=0.
    for k,price in enumerate(prices):
        now=time.process_time();direct,di=fit_core.direct(np,gram,rhs[k],radius);solver_cpu['direct']+=time.process_time()-now
        now=time.process_time();adam,ai=fit_core.adam(np,gram,rhs[k],radius,steps=p['adam_steps']);solver_cpu['adam']+=time.process_time()-now
        now=time.process_time();proof={}
        for method,delta,info,mu in [('direct',direct,di,di['multiplier']),('adam',adam,ai,0.)]:
            label=f'{method}_l{k}_raw';written,entry=checkpoint(root,label,base,delta,radius);candidates[label]=entry
            planned=fit_core.rational_certificate(gram,rhs[k],constant[k],radius,ridge/2,delta,mu)
            actual=actual_certificate.certificate(gram,rhs[k],constant[k],radius,ridge/2,actual_certificate.exact_delta(base,written),mu)
            assert actual['norm_squared']==entry['edit']['actual_norm_squared']
            proof[method]={'solver':info,'planned_certificate':planned,'realized_certificate':actual}
        lower=max(F(proof['direct'][kind]['lower_bound']) for kind in ('planned_certificate','realized_certificate'))
        for result in proof.values():
            for kind in ('planned_certificate','realized_certificate'):
                gap=F(result[kind]['objective'])-lower;assert gap>=0;result[kind]['gap_to_shared_lower_bound']=str(gap)
        proofs[str(price)]=proof;cert_cpu+=time.process_time()-now
    details=save(root/'FIT_DETAILS.private.json.gz',{'prices':proofs,'teacher_worlds':teachers,'exact_LDL_pivots':pivots,'solver_CPU_seconds':solver_cpu,'exact_LDL_CPU_seconds':ldl_cpu,'certificate_writeback_CPU_seconds':cert_cpu})
    receipt={'schema':'hepta-head147-v3-fit-complete','candidate_files':candidates,'runtime':runtime_record(),'counts':dict(counts),
        'fit_details':details,'quadratics':pin((root/'COMPILED_QUADRATICS.npz').read_bytes()),'source_pins':source_pins(),
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,'gradient_calls':{'direct':0,'adam':4*p['adam_steps'],'encoder':0},
        'independent_law_loaded':False,'test_worlds_generated':0,'production_adoption':False}
    ident=save(root/'FIT_COMPLETE.json',receipt);print(json.dumps({'phase':'fit_complete','receipt':ident,'CPU_seconds':receipt['CPU_seconds']}),flush=True)


def select(root,expected_fit):
    started,cpu=time.monotonic(),time.process_time();p,model,base=checked(root)
    assert not (root/'EVALUATION_LAW.private.json').exists() and not (root/'FULL_BASE.private.json.gz').exists()
    raw=(root/'FIT_COMPLETE.json').read_bytes();assert pin(raw)['sha256']==expected_fit;fitted=json.loads(raw)
    assert fitted['runtime']==runtime_record() and fitted['source_pins']==source_pins()
    radius,eta=F(p['radius']),F(p['eta']);ctx,_,own,enumeration=context.load_model_context(model)
    base_actor=real_actor.make_actor(ctx,base,base);own=own.__class__(base_actor,ctx);actors={'e6':base_actor};identities={'e6':pin(base)['sha256']}
    menu={};menu_bytes={};menu_edits={}
    for label,entry in fitted['candidate_files'].items():
        candidate,delta=read_checkpoint(root,entry)
        assert edit.apply(base,delta,radius)[0]==candidate
        for alpha in p['alpha_menu']:
            key=label.removesuffix('_raw')+'_a'+str(alpha);scaled=delta*alpha
            written,receipt=edit.apply(base,scaled,radius);menu[key]=scaled;menu_bytes[key]=written;menu_edits[key]=receipt
            actors[key]=real_actor.make_actor(ctx,base,written);identities[key]=pin(written)['sha256']
    counts=Counter();pmfs={label:[] for label in actors};publics=w.sample(p['selection_seed'],p['selection_worlds'],'selection-v3')
    save(root/'SELECTION_PUBLICS.json',publics)
    for number,public in enumerate(publics):
        world=w.prepare(ctx,base_actor,own,enumeration,public,model,eta,counts,teacher=False)
        actions=real_actor.family_actions(world,actors,identities,counts)
        for label in pmfs:pmfs[label].append(w.evaluate(world,actions[label]))
        print(json.dumps({'phase':'selection','completed':number+1}),flush=True)
    metrics={label:w.pool(rows,eta) for label,rows in pmfs.items()};baseline=metrics['e6']
    gates={label:{'mean':m['mean']>=baseline['mean'],'risk':m['pooled_CVaR95']<=baseline['pooled_CVaR95'],'calls':m['calls']<=baseline['calls']} for label,m in metrics.items() if label!='e6'}
    chosen={};candidates=dict(fitted['candidate_files'])
    for method in ('direct','adam'):
        for only_zero in (False,True):
            key=('noprice_' if only_zero else 'selected_')+method;selected='e6'
            for label in menu:
                if not label.startswith(method+'_'):continue
                if only_zero and not label.startswith(method+'_l0_'):continue
                if all(gates[label].values()) and metrics[label]['J']>metrics[selected]['J']:selected=label
            chosen[key]=selected
            if selected!='e6':
                written,entry=checkpoint(root,key,base,menu[selected],radius);assert written==menu_bytes[selected];candidates[key]=entry
    seal={'schema':'hepta-head147-v3-candidates-sealed','selected':chosen,'decisions':gates,'selection_metrics':{k:w.summary.display(v) for k,v in metrics.items()},
        'selection_checkpoint_edits':menu_edits,'candidate_files':candidates,'fit_receipt':pin(raw),'runtime':runtime_record(),'source_pins':source_pins(),
        'counts':dict(counts),'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,
        'independent_law_loaded':False,'test_worlds_generated':0,'production_adoption':False}
    ident=save(root/'CANDIDATES_SEALED.json',seal);print(json.dumps({'phase':'sealed','identity':ident,'selected':chosen,'CPU_seconds':seal['CPU_seconds']}),flush=True)


def materialize(root,expected_seal,original):
    started,cpu=time.monotonic(),time.process_time();p,model,base=checked(root)
    seal_raw=(root/'CANDIDATES_SEALED.json').read_bytes();assert pin(seal_raw)['sha256']==expected_seal;seal=json.loads(seal_raw)
    assert seal['runtime']==runtime_record() and not (root/'TEST_RANDOMNESS_AFTER_SEAL.json').exists()
    full_base=original.read_bytes();assert pin(full_base)==p['checkpoint'];full_model=edit.decode(full_base)
    evaluation={'raw':full_model.pop('nominal_raw'),'n_grid':full_model['n_grid']};assert edit.canonical(full_model)==edit.canonical(model)
    with (root/'FULL_BASE.private.json.gz').open('xb') as stream:stream.write(full_base)
    assert save(root/'EVALUATION_LAW.private.json',evaluation)==p['evaluation_law']
    folder=root/'full';folder.mkdir(exist_ok=False);staged=root/'staged';staged.mkdir(exist_ok=False)
    fixture=load(root/'MATERIALIZATION_FIXTURE.private.json');radius=F(p['radius']);ctx,_,_,_=context.load_model_context(model)
    entries={};predictions=0
    for label,entry in seal['candidate_files'].items():
        learner,delta=read_checkpoint(root,entry);full,receipt=edit.apply(full_base,delta,radius)
        assert real_actor.words_equal(actual_certificate.heads(full),actual_certificate.heads(learner))
        reduced=edit.decode(full);reduced.pop('nominal_raw');assert edit.canonical(reduced)==edit.canonical(edit.decode(learner))
        learner_actor=real_actor.make_actor(ctx,base,learner);full_actor=real_actor.make_actor(ctx,full_base,full)
        for state in fixture['states']:
            left=learner_actor.predict(fixture['public'],state);right=full_actor.predict(fixture['public'],state);predictions+=2
            for key in ('q','belief','mass','bank','logit'):assert real_actor.words_equal(left[key],right[key])
        name='full/'+label+'.private.json.gz'
        with (root/name).open('xb') as stream:stream.write(full)
        entries[label]={'file':name,**pin(full),'saved_head':pin(actual_certificate.heads(full).astype('<f8').tobytes()),'edit':receipt}
    noop,noop_receipt=edit.apply(full_base,np.zeros((3,49)),radius);assert noop==full_base
    baseline={'file':'FULL_BASE.private.json.gz',**pin(full_base),'saved_head':pin(actual_certificate.heads(full_base).astype('<f8').tobytes()),'edit':noop_receipt}
    all_entries={}
    for label in p['report_all']:
        if label in ('e6','zero147') or label in seal['selected'] and seal['selected'][label]=='e6':all_entries[label]=baseline
        else:
            assert label in entries;all_entries[label]=entries[label]
    staging={}
    for label in ('selected_direct','selected_adam'):
        entry=all_entries[label];payload=(root/entry['file']).read_bytes();name='staged/'+label+'.private.json.gz'
        with (root/name).open('xb') as stream:stream.write(payload)
        staging[label]={'file':name,'edit':entry['edit'],**pin(payload)}
    result={'schema':'hepta-head147-v3-full-materialization','seal_sha256':expected_seal,'full_checkpoints':all_entries,'staging':staging,
        'base':pin(full_base),'learner_base':pin(base),'zero_full_checkpoint_byte_identity':True,'actual_original_predict_calls':predictions,
        'all_saved147_words_match_sealed_learner':True,'runtime':runtime_record(),'source_pins':source_pins(),
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,'test_worlds_generated':0,'production_adoption':False}
    ident=save(root/'FULL_MATERIALIZATION.json',result);print(json.dumps({'phase':'materialized','receipt':ident,'CPU_seconds':result['CPU_seconds'],'Actor_calls':predictions}),flush=True)


def evaluate(root,expected_seal,expected_materialization):
    started,cpu=time.monotonic(),time.process_time();p,_,_=checked(root)
    seal_raw=(root/'CANDIDATES_SEALED.json').read_bytes();assert pin(seal_raw)['sha256']==expected_seal;seal=json.loads(seal_raw)
    mat_raw=(root/'FULL_MATERIALIZATION.json').read_bytes();assert pin(mat_raw)['sha256']==expected_materialization;mat=json.loads(mat_raw)
    assert mat['seal_sha256']==expected_seal and seal['runtime']==runtime_record()==mat['runtime']
    full_base=(root/'FULL_BASE.private.json.gz').read_bytes();assert pin(full_base)==p['checkpoint']==mat['base'];model=edit.decode(full_base)
    ctx,_,own,enumeration=context.load_model_context(model);actors={};identities={}
    for label in p['report_all']:
        entry=mat['full_checkpoints'][label];raw=(root/entry['file']).read_bytes();assert pin(raw)=={k:entry[k] for k in ('bytes','sha256')}
        assert pin(actual_certificate.heads(raw).astype('<f8').tobytes())==entry['saved_head']
        actors[label]=real_actor.make_actor(ctx,full_base,raw);identities[label]=pin(raw)['sha256']
    assert next(iter(actors))=='e6';own=own.__class__(actors['e6'],ctx)
    assert pin((root/'EVALUATION_LAW.private.json').read_bytes())==p['evaluation_law']
    ev=load(root/'EVALUATION_LAW.private.json');independent=context.load_independent(ev['raw'],ev['n_grid'])
    seed=int.from_bytes(os.urandom(16),'big');save(root/'TEST_RANDOMNESS_AFTER_SEAL.json',{'seed':seed,'seal_sha256':expected_seal,'materialization_sha256':expected_materialization})
    publics=w.sample(seed,p['test_worlds'],'test-v3');save(root/'TEST_PUBLICS.json',publics);eta=F(p['eta']);counts=Counter()
    outcomes={law:{label:[] for label in p['report_all']} for law in ('learned','independent')};records=[];audits=[]
    for number,public in enumerate(publics):
        world=w.prepare(ctx,actors['e6'],own,enumeration,public,model,eta,counts,teacher=False)
        _,eval_law,eval_posterior,correction=w.graph(ctx,actors['e6'],independent,enumeration,public,model,world['states'])
        actions=real_actor.family_actions(world,actors,identities,counts);assert actions['zero147']==actions['e6']
        case={'world':number,'laws':{},'actions':{k:pin(v) for k,v in actions.items()}}
        for law,evaluator in [('learned',None),('independent',(eval_law,eval_posterior))]:
            case['laws'][law]={}
            for label in p['report_all']:
                pmf=w.evaluate(world,actions[label],evaluator);outcomes[law][label].append(pmf);case['laws'][law][label]=record(pmf)
        records.append(case);audits.append({'world':number,'physical_states':len(world['states']),'augmented_states':len(world['phi']),'normalization_max':max(world['normalization_max'],correction)})
        print(json.dumps({'phase':'test','completed':number+1}),flush=True)
    save(root/'TEST_PMF_RECORDS.private.json.gz',records)
    metrics={law:{label:w.pool(rows,eta) for label,rows in groups.items()} for law,groups in outcomes.items()}
    gates={law:{label:{'mean':m['mean']>=groups['e6']['mean'],'risk':m['pooled_CVaR95']<=groups['e6']['pooled_CVaR95'],'calls':m['calls']<=groups['e6']['calls']} for label,m in groups.items() if label in ('selected_direct','selected_adam')} for law,groups in metrics.items()}
    rollback=rollback_staging(root,mat,full_base,gates)
    result={'schema':'hepta-original-head147-v3-result','completed':True,'seal_sha256':expected_seal,'materialization_sha256':expected_materialization,
        'metrics':{law:{label:w.summary.display(m) for label,m in groups.items()} for law,groups in metrics.items()},'finite_test_gates':gates,'rollback':rollback,
        'counts':dict(counts),'test_worlds':p['test_worlds'],'selected':seal['selected'],'world_audits':audits,'source_pins':source_pins(),'runtime':seal['runtime'],
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,'production_adoption':False,'new_market_data':False,
        'scope':'real original E6 147-parameter edits and full original Actor; independent nominal CTMC not market truth'}
    save(root/'RESULT.json',result);print(json.dumps({'phase':'completed','CPU_seconds':result['CPU_seconds'],'rollback':rollback}),flush=True)


def rollback_staging(root,materialized,before,gates):
    results={}
    for label,stage in materialized['staging'].items():
        path=root/stage['file'];current=path.read_bytes();assert pin(current)=={k:stage[k] for k in ('bytes','sha256')}
        failures={law:[k for k,ok in groups[label].items() if not ok] for law,groups in gates.items()}
        if current==before:status='no_edit'
        elif any(failures.values()):
            inverse=edit.restore(current,before,stage['edit']);temporary=path.with_suffix(path.suffix+'.inverse.tmp')
            with temporary.open('xb') as stream:stream.write(inverse);stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,path);assert path.read_bytes()==before;status='rejected_and_restored_before_bytes'
        else:status='retained_research_candidate_no_production_adoption'
        results[label]={'status':status,'finite_test_failed_gates':failures,'before':pin(before),'staged_candidate':pin(current),'after':pin(path.read_bytes()),'immutable_evidence_retained':True}
    save(root/'RESEARCH_ROLLBACK_RECEIPT.json',results);return results


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['fit','select','materialize','evaluate']);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--fit-sha256');parser.add_argument('--seal-sha256');parser.add_argument('--materialization-sha256');parser.add_argument('--original-checkpoint',type=Path);args=parser.parse_args()
    {'fit':lambda:fit(args.root),'select':lambda:select(args.root,args.fit_sha256),'materialize':lambda:materialize(args.root,args.seal_sha256,args.original_checkpoint),
     'evaluate':lambda:evaluate(args.root,args.seal_sha256,args.materialization_sha256)}[args.phase]()
