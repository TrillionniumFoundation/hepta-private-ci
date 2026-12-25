"""Original Actor, two-law DP and complete payoff PMF; no fitting."""
import time
START=time.monotonic()
import argparse,json,resource,signal,traceback
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import qp_common_v1 as c

def main():
    ap=argparse.ArgumentParser();ap.add_argument('protocol');ap.add_argument('sha256');ap.add_argument('job');args=ap.parse_args()
    c.limits(45,60);p,np=c.protocol(args.protocol,args.sha256)
    root=Path(p['output_root']);job=c.load(args.job)
    result=dict(completed=False,phase='full_Actor_exact_PMF',batch=job['batch'],
        protocol_sha256=args.sha256,new_worlds=0,confirmation_worlds_read=0,parameter_updates=0)
    counts=Counter();records=[]
    try:
        dr,d,a=c.dataset(p,np)
        barrier=c.load(root/'TENTATIVE_BARRIER.json',job['barrier'])
        assert (barrier['all101_accounted'] or (p['mode']=='fixed_control_qualification' and not barrier['candidates']))
        assert len(job['indices'])<=p['evaluation']['worlds_per_batch']
        I,allmodels=c.interfaces(p,np)
        models={name:allmodels[name] for name in p['baselines']}
        expected={};targets={}
        for target in barrier['candidates']:
            name=target['id']
            models[name]=c.load(root/target['model']['file'],target['model'])
            expected[name]=c.read(root/target['actions']['file'],target['actions'])
            assert len(expected[name])==d['states']
            targets[name]=target
        actors={name:I.Actor(model) for name,model in models.items()}
        import value_core as core
        import exact_graph as graph
        import root_eval
        for index in job['indices']:
            case=d['cases'][index];world=c.load(dr/case['world']['file'],case['world'])
            n=case['states'];start=case['start'];end=start+n
            actions={};gates={}
            for name,actor in actors.items():
                action=bytes(int(np.argmax(np.where(mask,actor.predict(world['public'],state)['q'],-np.inf)))
                    for state,mask in zip(world['states'],world['masks']))
                counts['actual_full_Actor_predict_calls']+=n
                actions[name]=action
                if name=='e6':assert action==a['actions'][start:end].tobytes()
                if name in targets:
                    aa=np.frombuffer(action,dtype='u1')
                    bad={law:int(m[start:end][np.arange(n),aa].sum()) for law,m in a['bad'].items()}
                    counts['actual_full_state_BAD_classifications']+=2*n
                    target=targets[name]
                    gates[name]=dict(bad_counts=bad,cached_actions_equal=action==expected[name][start:end],
                        designated_root_checked=case['name']==target['name'],
                        designated_root_matches=(action[0]==target['target']) if case['name']==target['name'] else None)
            laws={};posterior={};optimum={};optimal_actions={}
            for lawname in ('learned','independent'):
                raw=world['raw_laws'][lawname];posterior[lawname]=[F(x) for x in raw['posterior']]
                law=graph.posterior_canonical(core.parse_law(raw,world['states'],world['masks']),posterior[lawname])
                laws[lawname]=law
                optimal_actions[lawname],details=graph.max_dp(law)
                optimum[lawname]=F(details['values'][0]);counts['optimal_DPs']+=1
            row=dict(name=case['name'],states=n,split=case['split'],gates=gates,actions={},laws={})
            unique_actions={}
            for name,action in actions.items():
                identity=c.pin(action);unique_actions.setdefault(identity['sha256'],dict(hex=action.hex(),**identity))
                row['actions'][name]=identity['sha256']
            row['unique_actions']=unique_actions
            for lawname,law in laws.items():
                old,_,_,_=core.evaluate_policy(law,actions['e6'],set());counts['parent_full_DPs']+=1
                candidates=dict(actions,C_own=optimal_actions['learned'])
                if lawname=='independent':candidates['C_independent']=optimal_actions[lawname]
                cache={};summaries={}
                for name,action in candidates.items():
                    if action in cache:
                        summary=cache[action];counts['complete_policy_reuses']+=1
                    else:
                        summary=root_eval.evaluate(law,action,actions['e6'],old,counts,core.bounded)
                        pmf=graph.complete_pmf(law,posterior[lawname],action,set())
                        assert F(summary['value'])==pmf['mean']<=optimum[lawname]
                        assert F(summary['calls'])==pmf['calls']==pmf['continuation']+1
                        assert all(-3<=v<=1 for v in pmf['payoff']) and 1<=pmf['calls']<=7
                        summary=dict(summary,cvar95=str(pmf['cvar95']),
                            pmf=[dict(payoff=str(v),mass=str(m)) for v,m in sorted(pmf['payoff'].items())])
                        cache[action]=summary;counts['binary_PMFs']+=1
                    summaries[name]=summary
                    if name in targets:
                        gate=gates[name];gate.setdefault('exact_law_gates',{})[lawname]=dict(
                            root_gain_nonnegative=F(summary['gain'])>=0,
                            designated_lower_bound_checked=case['name']==targets[name]['name'],
                            designated_lower_bound_passed=F(summary['gain'])>=F(targets[name]['exact_advantages'][lawname])
                                if case['name']==targets[name]['name'] else None,
                            reachable_bad_advantages=summary['reachable_negative_advantage_states'])
                row['laws'][lawname]=summaries
            records.append(c.save(root,'evaluation/'+case['name']+'.json.gz',row))
        result.update(completed=True,records=records,candidate_count=len(targets))
    except BaseException as error:result.update(error=repr(error),traceback=traceback.format_exc(),records=records)
    finally:
        signal.alarm(0)
        result.update(counts=dict(counts),CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-START,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(root,'evaluation_batches/batch_%03d.json'%job['batch'],result)
        print(c.encoded({k:result[k] for k in ('completed','phase','CPU_seconds','wall_seconds','counts')}).decode(),end='',flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())

