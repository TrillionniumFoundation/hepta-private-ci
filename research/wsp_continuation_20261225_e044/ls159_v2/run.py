"""Price-conditioned readout experiment: new data, common ball, sealed evaluation."""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import json
import os
from pathlib import Path
import platform
import time
import numpy as np
import context
import worlds as w
import fit_core
import price_teacher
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
            'thread_environment':environment,'observed_pools':pools}


def freeze(root,checkpoint):
    raw=checkpoint.read_bytes()
    assert pin(raw)=={'bytes':172222,'sha256':CHECKPOINT_SHA}
    model=json.loads(gzip.decompress(raw))
    root.mkdir(parents=True,exist_ok=False)
    evaluation={'raw':model.pop('nominal_raw'),'n_grid':model['n_grid']}
    mp=save(root/'MODEL.private.json.gz',model);ep=save(root/'EVALUATION_LAW.private.json',evaluation)
    labels=['e6','zero159']+[f'{method}_l{k}_raw' for k in range(4) for method in ('direct','adam')]+['selected_direct','selected_adam','noprice_direct','noprice_adam']
    protocol={'schema':'hepta-ls159-call-price-e044-v2','sources':source_pins(),'checkpoint':pin(raw),'model':mp,'evaluation_law':ep,
        'domain':w.DOMAIN,'train_worlds':32,'selection_worlds':16,'test_worlds':64,
        'train_seed':int.from_bytes(os.urandom(16),'big'),'selection_seed':int.from_bytes(os.urandom(16),'big'),
        'eta':'1','ridge':'1/65536','radius':'708199901541993/1125899906842624',
        'shadow_prices':['0','1/64','1/16','1/4'],'alpha_menu':[.25,.5,1.0],'adam_steps':4096,
        'price_scope':'teacher per-action inclusive cost 1/100+lambda, all evaluation uses original J and original task fees',
        'method_scope':'finite price menu; not optimal dual multipliers or guaranteed feasibility; original frozen 159 residual support',
        'selection':'max learned-law pooled J among exact E6 mean/risk/calls noninferior candidates; otherwise E6; ties follow declared menu order',
        'primary_comparison':['selected_direct','noprice_direct'],'secondary_comparisons':[['selected_direct','selected_adam'],['selected_adam','noprice_adam']],
        'report_all':labels,'sampling':'new IID declared product domain; duplicates retained; no old-test reuse or disjoint-history claim',
        'environment':'fit records Python/Numpy and qualifies original Actor; test must match exact recorded versions; threads=1',
        'statistics':{'bootstrap_replicates':4000,'bootstrap_seed':20261225045,'bootstrap_unit':'paired entire world conditional PMF',
            'bootstrap_interval':'pointwise approximate percentile95; conditional on fitted models; multi-menu exploration, no simultaneous superiority claim',
            'exact_point':'equal-world pooled PMF CVaR, not mean of conditional CVaR',
            'contrasts':[['selected_direct','noprice_direct'],['selected_direct','selected_adam'],['selected_adam','noprice_adam'],['selected_direct','e6'],['selected_adam','e6'],['direct_l0_raw','adam_l0_raw']],
            'bounds':'distribution-free Hoeffding paired mean/calls; payoff[-3,1],calls[1,7]'},
        'caps':{'train_augmented_states':200000,'per_world_states':5461,'artifact_bytes':4<<20},
        'test_seed_creation':'after verified candidate seal; no independent law loaded during fit or selection','production_adoption':False}
    ident=save(root/'PROTOCOL.json',protocol)
    print(json.dumps({'phase':'freeze','protocol':ident}),flush=True)


def checked(root):
    p=load(root/'PROTOCOL.json')
    assert p['sources']==source_pins(),'source differs from frozen protocol'
    assert pin((root/'MODEL.private.json.gz').read_bytes())==p['model']
    model=load(root/'MODEL.private.json.gz');assert 'nominal_raw' not in model
    return p,model


def record(pmf):
    return {'calls':str(pmf['calls']),'mean':str(pmf['mean']),'fees':str(pmf['fees']),'completion':str(pmf['completion']),
            'payoff':[[str(r),str(p)] for r,p in sorted(pmf['payoff'].items())]}


def fit(root):
    started,cpu=time.monotonic(),time.process_time()
    p,model=checked(root);eta,ridge,radius=F(p['eta']),F(p['ridge']),F(p['radius'])
    prices=list(map(F,p['shadow_prices']));ctx,actor,own,enumeration=context.load_model_context(model)
    counts=Counter();gram=np.zeros((3,53,53));rhs=np.zeros((len(prices),3,53));constant=np.zeros(len(prices))
    publics=w.sample(p['train_seed'],p['train_worlds'],'train-v2');save(root/'TRAIN_PUBLICS.json',publics)
    teacher_records=[]
    for number,public in enumerate(publics):
        world=w.prepare(ctx,actor,own,enumeration,public,model,eta,counts,teacher=False)
        assert counts['augmented_states']<=p['caps']['train_augmented_states']
        legal=np.asarray([world['law']['masks'][i][1:4] for i,_ in world['augmented']['keys']])
        weight=1./(p['train_worlds']*int(legal.sum()));indices=[np.flatnonzero(legal[:,a]) for a in range(3)]
        x=[world['phi'][ix] for ix in indices]
        for a in range(3): gram[a]+=weight*(x[a].T@x[a])
        case={'world':number,'e6':record(w.evaluate(world,w.actions(world,None,'e6'))),'teacher':{}}
        previous_calls=None
        for k,price in enumerate(prices):
            actions,targets,value,pmf=price_teacher.verified_teacher(world,eta,price,counts)
            if number==0 and k==0:
                reference=w.restricted_teacher(world['law'],world['posterior'],world['augmented'],eta,world['phi'],Counter())
                assert (actions,targets,value)==reference[:3]
            assert previous_calls is None or pmf['calls']<=previous_calls,'optimal teacher calls must be nonincreasing in price'
            previous_calls=pmf['calls']
            case['teacher'][str(price)]={'penalized_root':str(value),'unpenalized_pmf':record(pmf)}
            for a,ix in enumerate(indices):
                y=np.asarray([float(targets[n][a]-F(float(world['out'][world['augmented']['keys'][n][0],a]))) for n in ix])
                rhs[k,a]+=weight*(x[a].T@y);constant[k]+=weight*float(y@y)
        teacher_records.append(case)
        print(json.dumps({'phase':'fit_graph','completed':number+1}),flush=True)
    gram=(gram+gram.transpose(0,2,1))/2
    for block in gram: block+=float(ridge)*np.eye(53)
    np.savez(root/'COMPILED_QUADRATICS.npz',gram=gram,rhs=rhs,constant=constant)
    proof_start=time.process_time();pivots=fit_core.exact_spd_margin(gram,ridge/2);proof_cpu=time.process_time()-proof_start
    proposals={};proofs={};solver_cpu={'direct':0.,'adam':0.};certificate_cpu=0.
    for k,price in enumerate(prices):
        now=time.process_time();direct,di=fit_core.direct(np,gram,rhs[k],radius);solver_cpu['direct']+=time.process_time()-now
        now=time.process_time();adam,ai=fit_core.adam(np,gram,rhs[k],radius,steps=p['adam_steps']);solver_cpu['adam']+=time.process_time()-now
        now=time.process_time()
        dc=fit_core.rational_certificate(gram,rhs[k],constant[k],radius,ridge/2,direct,di['multiplier'])
        ac=fit_core.rational_certificate(gram,rhs[k],constant[k],radius,ridge/2,adam,0.)
        lower=F(dc['lower_bound'])
        for cert in (dc,ac):
            cert['gap_to_direct_lower']=str(F(cert['objective'])-lower);assert F(cert['gap_to_direct_lower'])>=0
        certificate_cpu+=time.process_time()-now
        proofs[str(price)]={'direct':di,'adam':ai,'direct_certificate':dc,'adam_certificate':ac}
        for method,delta in [('direct',direct),('adam',adam)]:
            label=f'{method}_l{k}_raw';proposals[label]=delta
            assert sum((F(float(v))**2 for v in delta.flat),F(0))<=radius**2
            (root/(label+'.f64le')).write_bytes(np.asarray(delta,dtype='<f8').tobytes())
    save(root/'FIT_DETAILS.private.json.gz',{'prices':proofs,'teacher_worlds':teacher_records,'exact_LDL_pivots':pivots,
        'exact_LDL_CPU_seconds':proof_cpu,'solver_CPU_seconds':solver_cpu,'certificate_CPU_seconds':certificate_cpu})
    fit_cpu,fit_wall=time.process_time()-cpu,time.monotonic()-started
    select(root,p,model,ctx,actor,own,enumeration,eta,proposals,counts,started,cpu,fit_cpu,fit_wall)


def select(root,p,model,ctx,actor,own,enumeration,eta,proposals,counts,started,cpu,fit_cpu,fit_wall):
    menu={label.removesuffix('_raw')+'_a'+str(alpha):delta*alpha for label,delta in proposals.items() for alpha in p['alpha_menu']}
    pmfs={label:[] for label in ['e6',*menu]}
    publics=w.sample(p['selection_seed'],p['selection_worlds'],'selection-v2');save(root/'SELECTION_PUBLICS.json',publics)
    for number,public in enumerate(publics):
        world=w.prepare(ctx,actor,own,enumeration,public,model,eta,counts,teacher=False)
        for label in pmfs:
            actions=w.actions(world,None,'e6') if label=='e6' else w.actions(world,menu[label])
            pmfs[label].append(w.evaluate(world,actions))
        print(json.dumps({'phase':'selection','completed':number+1}),flush=True)
    metrics={label:w.pool(rows,eta) for label,rows in pmfs.items()};base=metrics['e6']
    gates={label:{'mean':m['mean']>=base['mean'],'risk':m['pooled_CVaR95']<=base['pooled_CVaR95'],'calls':m['calls']<=base['calls']} for label,m in metrics.items() if label!='e6'}
    chosen={}
    for method in ('direct','adam'):
        for only_zero in (False,True):
            key=('noprice_' if only_zero else 'selected_')+method;selected='e6'
            for label in menu:
                if not label.startswith(method+'_'): continue
                if only_zero and not label.startswith(method+'_l0_'): continue
                if all(gates[label].values()) and metrics[label]['J']>metrics[selected]['J']: selected=label
            chosen[key]=selected
            if selected!='e6':
                (root/(key+'.f64le')).write_bytes(np.asarray(menu[selected],dtype='<f8').tobytes())
    seal={'schema':'hepta-ls159-v2-candidates-sealed','selected':chosen,'decisions':gates,
        'selection_metrics':{k:w.summary.display(v) for k,v in metrics.items()},
        'candidate_files':{x.name:pin(x.read_bytes()) for x in sorted(root.glob('*.f64le'))},
        'fit_details':pin((root/'FIT_DETAILS.private.json.gz').read_bytes()),'quadratics':pin((root/'COMPILED_QUADRATICS.npz').read_bytes()),
        'runtime':runtime_record(),'counts':dict(counts),
        'fit_CPU_seconds':fit_cpu,'fit_wall_seconds':fit_wall,'total_CPU_seconds':time.process_time()-cpu,'total_wall_seconds':time.monotonic()-started,
        'gradient_calls':{'direct':0,'adam':len(p['shadow_prices'])*p['adam_steps'],'encoder':0},
        'independent_law_loaded':False,'test_worlds_generated':0,'production_adoption':False}
    ident=save(root/'CANDIDATES_SEALED.json',seal)
    print(json.dumps({'phase':'sealed','selected':chosen,'identity':ident,'runtime':seal['runtime'],'CPU_seconds':seal['total_CPU_seconds']}),flush=True)


def evaluate(root,expected_seal):
    started,cpu=time.monotonic(),time.process_time();p,model=checked(root)
    raw=(root/'CANDIDATES_SEALED.json').read_bytes();assert pin(raw)['sha256']==expected_seal
    seal=json.loads(raw);assert seal['runtime']==runtime_record(),'fit/evaluation runtime differs'
    delta={}
    for name,ident in seal['candidate_files'].items():
        payload=(root/name).read_bytes();assert pin(payload)==ident
        delta[name.removesuffix('.f64le')]=np.frombuffer(payload,dtype='<f8').reshape(3,53)
    for label,chosen in seal['selected'].items():
        assert chosen=='e6' or label in delta,'missing sealed selected candidate'
    ctx,actor,own,enumeration=context.load_model_context(model)
    assert pin((root/'EVALUATION_LAW.private.json').read_bytes())==p['evaluation_law']
    evaluation=load(root/'EVALUATION_LAW.private.json');independent=context.load_independent(evaluation['raw'],evaluation['n_grid'])
    seed=int.from_bytes(os.urandom(16),'big');save(root/'TEST_RANDOMNESS_AFTER_SEAL.json',{'seed':seed,'seal_sha256':expected_seal})
    publics=w.sample(seed,p['test_worlds'],'test-v2');save(root/'TEST_PUBLICS.json',publics)
    eta,counts=F(p['eta']),Counter();labels=p['report_all'];outcomes={law:{label:[] for label in labels} for law in ('learned','independent')}
    records,audits=[],[]
    for number,public in enumerate(publics):
        world=w.prepare(ctx,actor,own,enumeration,public,model,eta,counts,teacher=False)
        _,eval_law,eval_posterior,correction=w.graph(ctx,actor,independent,enumeration,public,model,world['states'])
        actions={}
        for label in labels:
            if label=='e6' or label in seal['selected'] and seal['selected'][label]=='e6': actions[label]=w.actions(world,None,'e6')
            elif label=='zero159': actions[label]=w.actions(world,np.zeros((3,53)))
            else:
                assert label in delta,'missing frozen raw candidate';actions[label]=w.actions(world,delta[label])
        case={'world':number,'laws':{},'actions':{k:pin(v) for k,v in actions.items()}}
        for law,evaluator in [('learned',None),('independent',(eval_law,eval_posterior))]:
            case['laws'][law]={}
            for label in labels:
                pmf=w.evaluate(world,actions[label],evaluator);outcomes[law][label].append(pmf);case['laws'][law][label]=record(pmf)
        records.append(case);audits.append({'world':number,'physical_states':len(world['states']),'augmented_states':len(world['phi']),'normalization_max':max(world['normalization_max'],correction)})
        print(json.dumps({'phase':'test','completed':number+1}),flush=True)
    save(root/'TEST_PMF_RECORDS.private.json.gz',records)
    result={'completed':True,'seal_sha256':expected_seal,'metrics':{law:{label:w.summary.display(w.pool(rows,eta)) for label,rows in groups.items()} for law,groups in outcomes.items()},
        'counts':dict(counts),'test_worlds':p['test_worlds'],'selected':seal['selected'],'world_audits':audits,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,
        'source_pins':source_pins(),'runtime':seal['runtime'],'new_market_data':False,'production_adoption':False,
        'scope':'new IID finite worlds with real E6 frozen encoder; finite shadow-price menu; independent nominal CTMC not market truth'}
    save(root/'RESULT.json',result);print(json.dumps({'phase':'completed','CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds']}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['freeze','fit','evaluate']);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--checkpoint',type=Path);parser.add_argument('--seal-sha256');args=parser.parse_args()
    {'freeze':lambda:freeze(args.root,args.checkpoint),'fit':lambda:fit(args.root),'evaluate':lambda:evaluate(args.root,args.seal_sha256)}[args.phase]()
