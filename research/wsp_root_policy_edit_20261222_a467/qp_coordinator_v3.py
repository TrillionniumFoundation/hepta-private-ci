"""One durable bounded QP epoch; independent children, no automatic retries."""
import time
START=time.monotonic()
import argparse,json,os,resource,signal,subprocess,sys,traceback
from collections import Counter
from pathlib import Path
import qp_common_v1 as c
import qp_dual_v1 as original_dual
from fractions import Fraction as F

def run_child(root,p,argv,tag,cpu,wall,ledger,total_cpu):
    spent=time.process_time()+total_cpu
    if spent+cpu+2>p['budget']['CPU_seconds'] or time.monotonic()-START+wall+5>p['budget']['wall_seconds']:
        raise RuntimeError('fixed global budget admission failed')
    before=dict(tag=tag,argv=argv,CPU_soft=cpu,CPU_hard=cpu+1,wall=wall,
        admitted_CPU_used=spent,admitted_wall_used=time.monotonic()-START,
        no_retry=True)
    c.save(root,'control/'+tag+'_START.json',before)
    out=root/'control'/ (tag+'_stdout.log');err=root/'control'/(tag+'_stderr.log')
    started=time.monotonic();timed_out=False
    with out.open('xb') as stdout,err.open('xb') as stderr:
        child=subprocess.Popen(argv,stdout=stdout,stderr=stderr,start_new_session=True,
            env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
        while True:
            pid,status,usage=os.wait4(child.pid,os.WNOHANG)
            if pid:break
            if time.monotonic()-started>wall+5:
                timed_out=True;os.killpg(child.pid,signal.SIGKILL)
                pid,status,usage=os.wait4(child.pid,0);break
            time.sleep(.05)
        child.returncode=os.waitstatus_to_exitcode(status)
    record=dict(before,returncode=child.returncode,supervisor_kill=timed_out,
        wall_seconds=time.monotonic()-started,CPU_seconds=usage.ru_utime+usage.ru_stime,
        user_CPU_seconds=usage.ru_utime,system_CPU_seconds=usage.ru_stime,
        peak_rss_kib=usage.ru_maxrss,stdout=c.pin(c.read(out)),stderr=c.pin(c.read(err)))
    c.save(root,'control/'+tag+'_RESULT.json',record);ledger.append(record)
    print(c.encoded(dict(stage=tag,returncode=child.returncode,CPU=record['CPU_seconds'],
        wall=record['wall_seconds'])).decode(),end='',flush=True)
    return record

def main():
    ap=argparse.ArgumentParser();ap.add_argument('protocol');ap.add_argument('sha256');ap.add_argument('review');args=ap.parse_args()
    os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(300,301))
    p,np=c.protocol(args.protocol,args.sha256)
    review=c.load(args.review);assert review['approved'] is True and review['protocol_sha256']==args.sha256
    root=Path(p['output_root']);root.mkdir(mode=0o700,exist_ok=False)
    c.save(root,'START.json',dict(protocol=p,protocol_sha256=args.sha256,review=review,
        original_development_only=True,confirmation_data_read=False))
    result=dict(completed=False,protocol_sha256=args.sha256,new_worlds=0,confirmation_worlds_read=0,
        production_adoption=False,neural_gradient_steps=0)
    ledger=[];results=[];total_cpu=0.;counts=Counter();all_evaluated=False
    here=Path(__file__).parent
    try:
        dr,d,a=c.dataset(p,np,features=True)
        prior_root=Path(p['prior_epoch_root']);prior=c.load(prior_root/'EPOCH_RESULT.json',p['prior_epoch'])
        previous={item['id']:item for item in prior['search_results']}
        frozen=c.load(Path(p['constraint_freeze_root'])/p['constraint_freeze']['file'],p['constraint_freeze'])
        candidates=[]
        for target in frozen['targets']:
            ordinal=target['ordinal'];name=target['id']
            if target['constant_certificates']:
                results.append(dict(id=name,classification='EXACT_CONSTANT_ROOT_CONFLICT',
                    target=target,result=None));counts['constant_exclusions']+=1;continue
            if ordinal not in p['active_ordinals']:
                old=previous[name];assert old['classification']=='EXACT_AFFINE_RADIUS_EXCLUSION'
                saved=c.load(prior_root/old['result']['file'],old['result'])['bounded_dual_certificate']
                support=saved['sparse_lambda_support'];specs=[tuple(x['spec']) for x in support]
                weights=[F(x['lambda_exact']) for x in support]
                checked=original_dual.from_specs(specs,a['H'],a['scores'],weights,F(p['radius_exact']),F(p['epsilon_exact']),F(p['tie_margin_exact']))
                assert checked['verified_exclusion'] and checked['lower_exact']==saved['lower_exact']
                assert checked['dual_vector_exact']==saved['dual_vector_exact']
                proof=c.save(root,'inherited_certificates/'+name+'.json',dict(original=old['result'],recomputed=checked,reason='Stronger constraints imply the verified original weaker system'))
                results.append(dict(id=name,classification='INHERITED_EXACT_WEAKER_SYSTEM_EXCLUSION',target=target,result=proof))
                counts['INHERITED_EXACT_WEAKER_SYSTEM_EXCLUSION']+=1
                result['inherited_exact_products']=result.get('inherited_exact_products',0)+checked['exact_products'];continue
            tag='solve_'+name
            assert previous[name]['classification']=='NUMERICAL_OR_BUDGET_UNRESOLVED'
            argv=[sys.executable,str(here/'qp_solver_v3.py'),args.protocol,args.sha256,str(ordinal)]
            record=run_child(root,p,argv,tag,20,30,ledger,total_cpu);total_cpu+=record['CPU_seconds']
            path=root/'solve'/name/'RESULT.json'
            if path.exists():
                identity=c.pin(c.read(path));value=c.load(path,identity)
                results.append(dict(id=name,classification=value['classification'],target=target,
                    result=dict(file=str(path.relative_to(root)),**identity),returncode=record['returncode']))
                if record['returncode']==0 and value['completed'] and value['classification']=='TENTATIVE_ACTUAL_CACHED_SAFE':
                    for key in ('model','actions','delta'):c.read(root/value[key]['file'],value[key])
                    candidates.append(dict(target,model=value['model'],actions=value['actions'],
                        norm_squared_exact=value['cached_F64_gate']['norm_squared_exact']))
                counts[value['classification']]+=1
            else:
                results.append(dict(id=name,classification='RESOURCE_OR_PROCESS_UNRESOLVED',
                    target=target,result=None,returncode=record['returncode']))
                counts['RESOURCE_OR_PROCESS_UNRESOLVED']+=1
        assert len(results)==101
        barrier=c.save(root,'TENTATIVE_BARRIER.json',dict(all101_accounted=True,candidates=candidates,
            results=results,constraint_freeze=p['constraint_freeze'],no_candidate_retraining=True))
        if candidates:
            records=[]
            for batch,start in enumerate(range(0,177,p['evaluation']['worlds_per_batch'])):
                indices=list(range(start,min(177,start+p['evaluation']['worlds_per_batch'])))
                job=c.save(root,'jobs/evaluate_%03d.json'%batch,dict(batch=batch,indices=indices,barrier=barrier))
                tag='evaluate_%03d'%batch
                argv=[sys.executable,str(here/'qp_evaluate_v1.py'),args.protocol,args.sha256,str(root/job['file'])]
                record=run_child(root,p,argv,tag,45,60,ledger,total_cpu);total_cpu+=record['CPU_seconds']
                batch_result=c.load(root/'evaluation_batches'/('batch_%03d.json'%batch))
                if record['returncode'] or not batch_result['completed']:raise RuntimeError('evaluation batch failed; no replay')
                records.extend(batch_result['records'])
            assert len(records)==177
            c.save(root,'EVALUATION_COMPLETE.json',dict(worlds=177,all_batches_complete=True,records=records))
            argv=[sys.executable,str(here/'qp_statistics_v1.py'),args.protocol,args.sha256]
            record=run_child(root,p,argv,'statistics',90,120,ledger,total_cpu);total_cpu+=record['CPU_seconds']
            statistics=c.load(root/'STATISTICS_RESULT.json')
            if record['returncode'] or not statistics['completed']:raise RuntimeError('statistics failed; no replay')
            result['statistics']=statistics;all_evaluated=True
        result.update(completed=True,search_results=results,classification_counts=dict(counts),
            tentative_count=len(candidates),full_evaluation_complete=all_evaluated,
            no_tentative_candidate=not candidates)
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),search_results=results,
            classification_counts=dict(counts))
    finally:
        result.update(control_ledger=ledger,child_CPU_seconds=sum(x['CPU_seconds'] for x in ledger),
            coordinator_CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-START,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            historical_cloud_unknown_cost_excluded_not_zero=True)
        c.save(root,'EPOCH_RESULT.json',result)
        print(c.encoded(dict(completed=result['completed'],CPU=result['child_CPU_seconds']+result['coordinator_CPU_seconds'],
            wall=result['wall_seconds'],classification_counts=result['classification_counts'])).decode(),end='',flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())

