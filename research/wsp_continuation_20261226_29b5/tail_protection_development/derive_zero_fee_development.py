"""Complete c=0 terminal-only counterfactual from saved actual nine-arm rows.

At c=0, charges+tick*2^-52 <= 0 allows only the initial zero-charge state.
If E6 already SUBMITs there, its complete PMF has N=1 and zero fees: a side
flip negates the two gross payoffs exactly. Otherwise the whole parent PMF
is unchanged. No new Actor, oracle, transition traversal or RNG is needed.
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse, gzip, hashlib, json, math, struct, time
import tail_preserving_math as core
from inspect_seen_tail_inputs import checked, wire, pin

PROPOSALS=('b17','ball_direct','ball_adam','full_mlp_adam')
COHORTS=('iid','ood')
LAWS=('learned','independent')
SCALE=1 << 60


def parse(value):
    assert set(value)=={'payoff','joint','mean','calls','fees','completion'}
    payoff={F(x):F(p) for x,p in value['payoff']}
    joint={(F(x),n):F(p) for x,n,p in value['joint']}
    assert len(payoff)==len(value['payoff']) and len(joint)==len(value['joint'])
    assert all(m>0 and -3<=x<=1 for x,m in payoff.items())
    assert all(type(n) is int and 1<=n<=7 and m>0 for (x,n),m in joint.items())
    assert sum(payoff.values(),F())==sum(joint.values(),F())==1
    marginal=defaultdict(F)
    for (x,n),m in joint.items():marginal[x]+=m
    assert dict(marginal)==payoff
    scalars={k:F(value[k]) for k in ('mean','calls','fees','completion')}
    assert scalars['mean']==sum((x*m for x,m in payoff.items()),F())
    assert scalars['calls']==sum((n*m for (x,n),m in joint.items()),F())
    return {'payoff':payoff,'joint':joint,**scalars}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);a=parser.parse_args()
    cpu,wall=time.process_time(),time.monotonic();counts=Counter()
    pp=Path(a.protocol);pr=pp.read_bytes();protocol=json.loads(pr);here=pp.parent
    assert protocol['schema']=='hepta.tail-guard.zero-fee-seen-counterfactual.v1'
    assert protocol['data_role']=='already_exposed_development_only' and protocol['fee_cap']=='0'
    for name,ident in protocol['sources'].items():checked(here/name,ident,counts)
    root=Path(protocol['old_root']);manifest=checked(root/'OUTPUT_MANIFEST.private.json',protocol['old_manifest'],counts)
    entries=json.loads(manifest)['files'];out=Path(protocol['output']);out.mkdir(exist_ok=False,parents=True)
    started=time.time_ns();assert started>protocol['frozen_unix_ns']
    (out/'STARTED.private.json').write_bytes(wire({'started_unix_ns':started,'protocol':pin(pr)}))
    def rows(name):
        b=checked(root/name,entries[name],counts);raw=gzip.decompress(b);assert len(raw)<=16<<20
        return [json.loads(line) for line in raw.splitlines()]
    gains=defaultdict(list);tails=defaultdict(lambda:[0,0]);events=Counter();observations=[]
    for index in range(512):
        for cohort in COHORTS:
            suffix=cohort+'/'+f'{index:04d}'+'.jsonl.gz'
            world=rows('worlds/'+suffix);assert len(world)==1;world=world[0]
            assert world['split']==cohort and world['index']==index
            state_rows=rows('states/'+suffix)
            roots=[r for r in state_rows if r['state']['tick']==0]
            assert len(roots)==1
            rootstate=roots[0];assert pin(wire(rootstate['state']))==rootstate['identity']
            assert type(rootstate['state']['charges']) is float and rootstate['state']['charges']==0
            key=rootstate['identity'];public=pin(wire(world['public']))
            original_rows=rows('actions/'+suffix)
            acts={r['label']:r for r in original_rows if r['state']==key}
            assert set(PROPOSALS+('e6',))<=set(acts)
            assert all(r['public']==public and r['tick']==0 for r in acts.values())
            parent=acts['e6']['action'];assert parent==acts['e6']['original_Actor_action'] and parent in acts['e6']['legal']
            # c=0 is exactly a root-only SUBMIT guard under the chosen fee upper.
            for r in state_rows:
                s=r['state'];upper=core.conservative_history_fee_upper(s['charges'],s['tick'])
                assert (upper<=0)==(r['identity']==key)
            sides={}
            for label in PROPOSALS:
                q=struct.unpack('<6d',bytes.fromhex(acts[label]['prediction_f64le_hex']['q6']))
                assert all(math.isfinite(x) for x in q)
                proposed=5 if q[5]>q[4] else 4 if q[4]>q[5] else (parent if parent in (4,5) else 4)
                side=core.guarded_side(parent,proposed,F(),F())
                sides[label]=side
                events[(cohort,label,'parent_initial_submit')]+=int(parent in (4,5))
                events[(cohort,label,'side_change_worlds')]+=int(side!=parent)
            saved={'cohort':cohort,'index':index,'original_world_file':entries['worlds/'+suffix],
                'original_action_file':entries['actions/'+suffix],'parent_initial_action':parent,
                'sides':sides,'law_gains':{}}
            for law in LAWS:
                base=parse(world['laws'][law]['e6'])
                if parent in (4,5):
                    assert base['fees']==0 and base['calls']==base['completion']==1
                    assert set(base['payoff'])<={F(-1),F(1)}
                    assert base['joint']=={(x,1):m for x,m in base['payoff'].items()}
                pmf_loss={-x:m for x,m in base['payoff'].items()}
                for strict in (False,True):
                    mass=core.tail_mass(pmf_loss,1,strict=strict)*SCALE
                    lower=mass.numerator//mass.denominator;upper=lower+int(mass.denominator!=1)
                    tails[(cohort,law,strict)][0]+=lower;tails[(cohort,law,strict)][1]+=upper
                saved['law_gains'][law]={}
                for label in PROPOSALS:
                    if sides[label]==parent:
                        child=base
                        counts['exact_parent_PMF_reuses']+=1
                    else:
                        assert parent in (4,5) and sides[label] in (4,5)
                        child={'payoff':{-x:m for x,m in base['payoff'].items()},
                            'joint':{(-x,n):m for (x,n),m in base['joint'].items()},
                            **{k:base[k] for k in ('calls','fees','completion')},'mean':-base['mean']}
                        counts['exact_root_payoff_sign_transforms']+=1
                    assert child['calls']==base['calls'] and child['fees']==base['fees'] and child['completion']==base['completion']
                    assert {x:m for x,m in base['payoff'].items() if x < -1}=={x:m for x,m in child['payoff'].items() if x < -1}
                    calls0=defaultdict(F);calls1=defaultdict(F)
                    for (x,n),m in base['joint'].items():calls0[n]+=m
                    for (x,n),m in child['joint'].items():calls1[n]+=m
                    assert calls0==calls1
                    gain=child['mean']-base['mean'];assert -2<=gain<=2
                    assert gain==sum((x*m for x,m in child['payoff'].items()),F())-base['mean']
                    gains[(cohort,law,label)].append(gain);saved['law_gains'][law][label]=str(gain)
                    counts['derived_conditional_candidate_PMFs']+=1
            observations.append(saved);counts['old_worlds_read']+=1
    report=[];tail_report=[]
    for cohort in COHORTS+('pooled',):
        parts=COHORTS if cohort=='pooled' else (cohort,)
        for law in LAWS:
            row={'cohort':cohort,'law':law}
            for strict in (False,True):
                pair=[tails[(c,law,strict)] for c in parts]
                low=F(sum(x[0] for x in pair),512*len(parts)*SCALE)
                high=F(sum(x[1] for x in pair),512*len(parts)*SCALE)
                name='strict' if strict else 'weak'
                row[name+'_empirical_tail_lower']=str(low);row[name+'_empirical_tail_upper']=str(high)
            lower_strict=F(row['strict_empirical_tail_lower'])
            row['empirical_mixture_risk_equal_by_theorem']=lower_strict>=F(1,20)
            row['population_tail_condition_verified']=False;tail_report.append(row)
            for label in PROPOSALS:
                values=[g for c in parts for g in gains[(c,law,label)]]
                mean=sum(values,F())/len(values);variance=sum((x*x for x in values),F())/len(values)-mean*mean
                assert variance>=0
                report.append({'cohort':cohort,'law':law,'proposal':label,'old_worlds':len(values),
                    'mean_gain':str(mean),'mean_gain_display':float(mean),
                    'empirical_sd_display':math.sqrt(float(variance)),
                    'positive_worlds':sum(x>0 for x in values),'negative_worlds':sum(x<0 for x in values),
                    'zero_worlds':sum(x==0 for x in values),'calls_reduction_exact':'0',
                    'risk_reduction_exact_if_empirical_tail_condition':'0',
                    'empirical_risk_equality_proved':row['empirical_mixture_risk_equal_by_theorem'],
                    'J_gain_exact':str(mean) if row['empirical_mixture_risk_equal_by_theorem'] else None,
                    'population_qualification':False})
    private=gzip.compress(wire({'protocol':pin(pr),'rows':observations}),mtime=0)
    (out/'COUNTERFACTUAL_RULES.private.json.gz').write_bytes(private)
    result={'schema':'hepta.tail-guard.zero-fee-seen-counterfactual-result.v1','completed':True,
        'data_role':'already_exposed_development_only','fee_cap':'0','eta':'1',
        'root_only_scope_derived_from_fee_upper':True,'new_worlds':0,'entropy_acquisitions':0,
        'new_Actor_predict_calls':0,'new_analytic_oracle_calls':0,'new_PMF_flow_executions':0,
        'derived_complete_candidate_PMFs':8192,'unchanged_full_calls_distributions':8192,
        'new_optimization_or_weight_changes':0,'population_qualification':False,
        'empirical_summaries':report,'shared_parent_tail_rows':tail_report,
        'events':[{'key':list(k),'count':v} for k,v in sorted(events.items())],
        'counts':dict(counts),'protocol':pin(pr),'old_manifest':protocol['old_manifest'],
        'derivation_records':pin(private),'sources':protocol['sources'],
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,
        'process_CPU_seconds_observed':time.process_time(),
        'CPU_seconds_scope':'main body; observed process includes imports, not exit'}
    (out/'RESULT.public.json').write_bytes(wire(result))
    print(json.dumps({'completed':True,'counts':dict(counts),'CPU_seconds':result['CPU_seconds'],
        'wall_seconds':result['wall_seconds'],'result':pin((out/'RESULT.public.json').read_bytes())},sort_keys=True),flush=True)

if __name__=='__main__':main()
