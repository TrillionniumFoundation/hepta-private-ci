"""One frozen new confirmation after complete development selection."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
import argparse,copy,hashlib,json,resource,signal,sys,time,traceback
from collections import Counter
from pathlib import Path
import io_tools as c
HERE=Path(__file__).resolve().parent
MATERIALS=HERE.parent/'root/transfer/qp_originals/materials'

def freeze():
    import numpy as np
    completed=c.load(HERE/'matched_development_evaluation_v1/RESULT.json')
    assert completed['completed'] and completed['all44_verified']
    history=c.load(HERE/'history/HISTORY_UNION_RECEIPT.json');assert history['union_unique']==6224
    models={name:HERE/'inputs'/(name+'.json.gz') for name in ('e6','target012','adam_old','r3')}
    models['adam_matched']=HERE/'matched_development_evaluation_v1'/completed['selected_model']['file']
    files=[HERE/name for name in ('confirm256.py','confirmation_worker.py','confirmation_statistics.py','io_tools.py')]
    files += list((HERE/'reference/evaluation').glob('*.py'))+list((MATERIALS/'evaluator').glob('*.py'))
    files += [MATERIALS/'fresh_interfaces_4304.py',MATERIALS/'source_closure/SOURCE_IDENTITY.json']
    identity=c.load(MATERIALS/'source_closure/SOURCE_IDENTITY.json')
    files += [MATERIALS/'source_closure'/name for name in identity['files']]
    p=dict(schema='hepta-target012-confirm256-v1',namespace='hepta-target012-confirm256-20261225-7b12-v1',
        output_root=str(HERE/'confirmation256_v1'),materials=str(MATERIALS),
        code_and_original_sources={str(path):c.pin(c.read(path)) for path in files},
        models={name:dict(file=str(path),**c.pin(c.read(path))) for name,path in models.items()},
        matched_development_result=dict(file=str(HERE/'matched_development_evaluation_v1/RESULT.json'),**c.pin(c.read(HERE/'matched_development_evaluation_v1/RESULT.json'))),
        history=dict(file=str(HERE/'history'/history['union']['file']),**{k:history['union'][k] for k in ('bytes','sha256')}),
        history_count=6224,worlds=256,per_domain=128,slots_per_domain=4096,entropy_bytes=131072,
        entropy_calls=1,seed_bits=128,seed_byteorder='big',peers_retained=True,
        all_publics_before_graphs=True,all_graphs_before_Actor=True,
        original_sampling_target='PCG64 pushforward of independent128-bit seeds conditioned on fixed6224 exclusion; equal IID/OOD mixture',
        runtime=dict(python=sys.version,numpy=np.__version__),budget=dict(CPU_seconds=880,wall_seconds=1200,AS_bytes=2*1024**3,single_core=True,storage_bytes=64*1024**2),
        research_NDU=dict(gamma='1/4',c='1/100',amortized_edit_cost='0',physical_compute_price='UNKNOWN'),
        hard_budgets_vs_E6=dict(mean_delta_min='0',pooled_CVaR_delta_max='0',calls_delta_max='0'),
        inference=dict(scalar_family=12,family_alpha=.05,bootstrap_replicates=20000,bootstrap_seed=202612250901,
            paired=True,stratified=True,both_laws_share_indices=True,MC_family_alpha=.01,bootstrap_coverage='approximate',
            exact_sample_metrics=True,Hoeffding_mean_calls=True,CVaR_population_bound='deterministic range only'),
        failure_rule='preserve incomplete evidence; no redraw, sample replacement, optional stopping, model change or outcome-dependent threshold change',
        fresh_confirmation_not_existing128=True,production_adoption=False)
    receipt=c.save(HERE,'CONFIRMATION256_PROTOCOL.json',p);print(c.encoded(receipt).decode(),end='')

def sample(p,root,I,wrapper,np,counts):
    raw=c.read(p['history']['file'],p['history'])
    known=frozenset(raw[i:i+32] for i in range(0,len(raw),32));assert len(known)==p['history_count']
    c.save(root,'BEFORE_ENTROPY.json',dict(confirmation_Actor_predict_calls=0,confirmation_graphs=0,
        qualification_Actor_predict_calls=counts['qualification_Actor_predict_calls'],history=p['history'],models=p['models']))
    c.save(root,'ENTROPY_INTENT.json',dict(entropy_call_bound=[0,1],bytes=p['entropy_bytes'],
        exactly_one_call_permitted=True,redraw_forbidden_even_if_tape_write_is_interrupted=True))
    tape=os.urandom(p['entropy_bytes']);counts['entropy_calls']+=1
    c.save(root,'ENTROPY_TAPE.bin',tape,binary=True)
    c.save(root,'ENTROPY_RECEIPT.json',dict(entropy_calls=1,tape=c.pin(tape)))
    rows=[];definition=dict(namespace=p['namespace'],prior_distances=I.ctx.protocol['prior_distances'])
    with (root/'PROPOSALS.jsonl').open('xb') as log:
        for domain_index,split in enumerate(('iid','ood')):
            domain=I.ctx.protocol['train_domain' if split=='iid' else 'ood_domain'];accepted=0
            for slot in range(p['slots_per_domain']):
                offset=16*(domain_index*p['slots_per_domain']+slot)
                rng=np.random.default_rng(int.from_bytes(tape[offset:offset+16],'big'))
                counts['default_rng_calls']+=1
                assert type(rng.bit_generator) is np.random.PCG64
                before=counts['rng_choice_calls']
                public=I.draw(definition,I.ctx,domain,wrapper._CountedRng(rng,counts),split,slot)
                assert counts['rng_choice_calls']-before==6
                signature=I.signature(public);digest=hashlib.sha256(signature.encode()).digest();old=digest in known
                proposal=dict(split=split,slot=slot,historical_match=old,signature=signature,public=public)
                c.save(root,'proposals/'+split+'_%04d.json'%slot,proposal)
                data=c.encoded(proposal);assert log.tell()+len(data)<=4*1024**2
                log.write(data);log.flush();os.fsync(log.fileno());counts['public_proposals']+=1
                if old:counts['historical_rejections']+=1;continue
                rows.append(dict(name='confirmation_%04d'%len(rows),split=split,index=accepted,slot=slot,signature=signature,public=public))
                accepted+=1;counts['accepted_worlds']+=1
                if accepted==p['per_domain']:break
            assert accepted==p['per_domain'],'one fixed tape exhausted; no redraw'
    assert len(rows)==p['worlds']
    new={hashlib.sha256(row['signature'].encode()).digest() for row in rows}
    counts['retained_peer_duplicates']=len(rows)-len(new)
    c.save(root,'NEXT_KNOWN_UNION.sha256.bin',b''.join(sorted(known|new)),binary=True)
    return rows

def run(path,digest):
    p=c.load(path);assert c.pin(c.read(path))['sha256']==digest
    for name,identity in p['code_and_original_sources'].items():c.read(name,identity)
    development=c.load(p['matched_development_result']['file'],p['matched_development_result'])
    assert development['completed'] and development['all44_verified']
    models={name:c.load(p['models'][name]['file'],p['models'][name]) for name in ('e6','target012','adam_matched','adam_old','r3')}
    for name in ('target012','adam_matched','adam_old'):
        restored=copy.deepcopy(models[name]);restored['network']['w2'][:3]=models['e6']['network']['w2'][:3]
        restored['network']['b2'][:3]=models['e6']['network']['b2'][:3]
        assert c.encoded(restored)==c.encoded(models['e6']),'outside-Q147 change'
    root=Path(p['output_root']).resolve();root.mkdir(exist_ok=False)
    counts=Counter();started,cpu=time.monotonic(),time.process_time()
    result=dict(schema='hepta-target012-confirm256-result-v1',completed=False,protocol=c.pin(c.read(path)),
        parameter_updates=0,candidate_reselection=False,production_adoption=False)
    c.save(root,'START.json',p)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(860,880));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    def expired(*args):raise TimeoutError('fixed confirmation resource budget')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(1200)
    try:
        import numpy as np
        assert p['runtime']==dict(python=sys.version,numpy=np.__version__)
        material=Path(p['materials'])
        sys.path.insert(0,str(HERE/'reference/evaluation'));sys.path.insert(0,str(material/'evaluator'))
        import confirmation_worker as worker
        import confirmation_statistics as analysis
        wrapper=c.module(material/'fresh_interfaces_4304.py','fresh_confirm256_interfaces')
        I=wrapper.load_interfaces(np,material/'source_closure')
        rows=sample(p,root,I,wrapper,np,counts)
        public_identity=c.save(root,'ALL_PUBLICS_BEFORE_GRAPHS.json',rows)
        c.save(root,'SAMPLING_RECEIPT.json',dict(counts))
        cases=[]
        for start in range(0,len(rows),16):
            cases.extend(worker.generate(I,models,rows[start:start+16],root,counts,np,{}))
            print(json.dumps(dict(phase='graphs',worlds=len(cases))),flush=True)
        assert len(cases)==256
        barrier=c.save(root,'ALL_GRAPHS_BEFORE_ACTOR.json',dict(complete=True,cases=cases,
            original_Actor_predict_calls_before_barrier=0,publics=public_identity,protocol=c.pin(c.read(path))))
        evaluated=[]
        for start in range(0,len(cases),16):
            evaluated.extend(worker.evaluate(I,models,cases[start:start+16],root,counts,np,{}))
            print(json.dumps(dict(phase='evaluation',worlds=len(evaluated))),flush=True)
        c.save(root,'ALL_EVALUATIONS.json',dict(complete=True,records=evaluated,graph_barrier=barrier))
        records=[c.load(root/item['file'],item) for item in evaluated]
        inference,bootstrap,draws=analysis.infer(records)
        stats=dict(schema='hepta-target012-confirm256-statistics-v1',completed=True,
            worlds=256,descriptive=analysis.describe(records),inference=inference,bootstrap=bootstrap,
            domain_descriptive={split:analysis.describe([row for row in records if row['split']==split]) for split in ('iid','ood')},
            production_adoption=False,empirical_budgets_are_not_population_guarantees=True)
        c.save(root,'BOOTSTRAP_DRAWS.f64le.gz',draws.astype('<f8').tobytes(),binary=True)
        result['statistics']=c.save(root,'STATISTICS_RESULT.json',stats)
        result['completed']=True
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(counts=dict(counts),new_worlds=counts['accepted_worlds'],
            CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(root,'RESULT.json',result)
    print(c.encoded({k:result[k] for k in ('completed','new_worlds','CPU_seconds','wall_seconds')}).decode(),end='')
    return 0 if result['completed'] else 1

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--freeze',action='store_true');ap.add_argument('--protocol',type=Path);ap.add_argument('--sha256');args=ap.parse_args()
    if args.freeze:freeze()
    else:raise SystemExit(run(args.protocol,args.sha256))
