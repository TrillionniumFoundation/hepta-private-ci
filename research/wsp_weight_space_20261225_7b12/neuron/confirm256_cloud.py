"""Full original confirmation under the reviewed private-input CPU600 profile."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
import copy,resource,signal,sys,time,traceback
from collections import Counter
from pathlib import Path
import io_tools as c
from cloud_evidence import Evidence,full_feature_qualification


def run(protocol_path,expected_sha256):
    started=time.monotonic();p=c.load(protocol_path)
    assert c.pin(c.read(protocol_path))['sha256']==expected_sha256
    counts=Counter();result=dict(schema='hepta-confirm256-private-cloud-result-v1',completed=False,
        protocol=c.pin(c.read(protocol_path)),counts=counts,new_worlds=0,parameter_updates=0,
        candidate_reselection=False,production_adoption=False,phase='setup')
    root=(Path.cwd()/'science').resolve();root.mkdir(exist_ok=False)
    evidence=Evidence(Path.cwd(),result)
    try:
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        def expired(*unused):raise TimeoutError('frozen private confirmation total budget')
        signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(570)
        from confirmation_environment import check
        result['environment']=check();evidence.flush_summary()
        assert result['environment']['completed'],'environment qualification failed before entropy'
        children=resource.getrusage(resource.RUSAGE_CHILDREN)
        hard=int(540-children.ru_utime-children.ru_stime)
        assert hard>time.process_time()+20
        resource.setrlimit(resource.RLIMIT_CPU,(hard-20,hard));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
        import numpy as np
        from threadpoolctl import threadpool_info
        assert np.__version__==p['runtime']['numpy'] and list(sys.version_info[:3]) in p['runtime']['python_accepted']
        pools=threadpool_info();assert pools and all(x['num_threads']==1 for x in pools)
        result['runtime']=dict(python=sys.version,numpy=np.__version__,threadpools=pools,
            affinity=sorted(os.sched_getaffinity(0)),CPU_self_hard=hard,CPU_children_charged=True)
        for path,identity in p['code_and_original_sources'].items():c.read(path,identity)
        family=c.load(p['family']['file'],p['family'])
        assert family['completed'] and family['no_more_candidate_selection_for_this_confirmation']
        assert all({k:item[k] for k in ('bytes','sha256')}=={k:family['models'][name][k] for k in ('bytes','sha256')} for name,item in p['models'].items())
        assert {k:p['history'][k] for k in ('bytes','sha256')}==family['history']
        models={name:c.load(item['file'],item) for name,item in p['models'].items()}
        assert set(models)=={'e6','target012','adam_matched','adam_old','r3'}
        for name in ('target012','adam_matched','adam_old'):
            old=copy.deepcopy(models[name]);old['network']['w2'][:3]=models['e6']['network']['w2'][:3]
            old['network']['b2'][:3]=models['e6']['network']['b2'][:3]
            assert c.encoded(old)==c.encoded(models['e6']),'write-domain mismatch before entropy'
        material=Path(p['materials']).resolve()
        program=Path(__file__).resolve().parent
        sys.path.insert(0,str(program/'reference/evaluation'));sys.path.insert(0,str(material/'evaluator'))
        import prospective_common as common
        import confirmation_worker as worker
        import confirmation_statistics as statistics
        import confirm256 as sampler
        evidence.bind_writes(root,common,c)
        c.save(root,'START.json',p)
        from model_identities import identify
        c.save(root,'MODEL_CANONICAL_IDENTITIES.json',identify(models,np))
        wrapper=c.module(material/'fresh_interfaces_4304.py','original_cloud_confirm256_interfaces')
        I=wrapper.load_interfaces(np,material/'source_closure')
        qualification=c.load(p['qualification']['file'],p['qualification'])
        result.update(phase='old177_full_original_qualification',unfinished_qualification_Actor_predict_count_bound=[0,76984],
            unfinished_qualification_representation_count_bound=[0,153968]);evidence.flush_summary()
        result['qualification']=full_feature_qualification(I,models['e6'],qualification['cases'],qualification['array_pins'],np)
        counts['qualification_Actor_predict_calls']=result['qualification']['full_Actor_predict_calls']
        counts['qualification_representation_calls']=2*result['qualification']['full_Actor_predict_calls']
        result.pop('unfinished_qualification_Actor_predict_count_bound');result.pop('unfinished_qualification_representation_count_bound')
        c.save(root,'FULL_ORIGINAL_QUALIFICATION.json',result['qualification'])
        result.update(phase='sampling_fixed_tape',entropy_call_bound=[0,1]);evidence.flush_summary()
        rows=sampler.sample(p,root,I,wrapper,np,counts)
        publics=c.save(root,'ALL_PUBLICS_BEFORE_GRAPHS.json',rows)
        c.save(root,'PROPOSALS_COMPLETE.json',dict(file='PROPOSALS.jsonl',**c.pin(c.read(root/'PROPOSALS.jsonl'))))
        evidence.add('PROPOSALS.jsonl',c.read(root/'PROPOSALS.jsonl'))
        c.save(root,'SAMPLING_RECEIPT.json',dict(counts,history_never_extended_during_sampling=True,peers_retained=True))
        result['new_worlds']=len(rows);cases=[];result['phase']='all_graphs_before_confirmation_Actor'
        for row in rows:
            result.update(current_world=row['name'],current_world_completed=False,unfinished_graph_call_bound=[0,2]);evidence.flush_summary()
            cases.extend(worker.generate(I,models,[row],root,counts,np,{}))
            result['current_world_completed']=True
        assert len(cases)==256
        barrier=c.save(root,'ALL_GRAPHS_BEFORE_ACTOR.json',dict(complete=True,cases=cases,
            confirmation_Actor_predict_calls_before_barrier=0,publics=publics,protocol=c.pin(c.read(protocol_path))))
        result.pop('unfinished_graph_call_bound',None)
        evaluated=[];result['phase']='full_original_Actor_and_exact_PMF'
        for case in cases:
            result.update(current_world=case['name'],current_world_completed=False,
                unfinished_world_Actor_predict_count_bound=[0,5*case['states']]);evidence.flush_summary()
            evaluated.extend(worker.evaluate(I,models,[case],root,counts,np,{}))
            result['current_world_completed']=True
        result.pop('unfinished_world_Actor_predict_count_bound',None)
        c.save(root,'ALL_EVALUATIONS.json',dict(complete=True,records=evaluated,graph_barrier=barrier))
        records=[c.load(root/item['file'],item) for item in evaluated]
        result['phase']='fixed_statistics';evidence.flush_summary()
        inference,bootstrap,draws=statistics.infer(records)
        stats=dict(schema='hepta-target012-confirm256-statistics-v1',completed=True,worlds=256,
            descriptive=statistics.describe(records),inference=inference,bootstrap=bootstrap,
            domain_descriptive={split:statistics.describe([row for row in records if row['split']==split]) for split in ('iid','ood')},
            production_adoption=False,empirical_budgets_are_not_population_guarantees=True)
        c.save(root,'BOOTSTRAP_DRAWS.f64le.gz',draws.astype('<f8').tobytes(),binary=True)
        result['statistics']=c.save(root,'STATISTICS_RESULT.json',stats)
        result.update(completed=True,phase='complete')
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        child=resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(CPU_seconds=time.process_time()+child.ru_utime+child.ru_stime,
            wall_seconds=time.monotonic()-started,new_worlds=counts['accepted_worlds'],
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        try:
            if 'START.json' in evidence.locations:c.save(root,'RESULT.json',result)
        except BaseException as error:
            result.update(completed=False,final_receipt_error=repr(error))
        finally:
            evidence.flush_summary()
    print(c.encoded(dict(completed=result['completed'],phase=result['phase'],counts=dict(counts))).decode(),end='')
    return result
