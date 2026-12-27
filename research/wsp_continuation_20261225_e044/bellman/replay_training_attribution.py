"""Read-only attribution of every existing training world; no test or selection."""
import argparse, gzip, hashlib, json, sys, time
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import bellman_gap as bg

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def load(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--ls159-root',type=Path,required=True)
    p.add_argument('--run-root',type=Path,required=True)
    args=p.parse_args()
    wall,cpu=time.monotonic(),time.process_time()
    protocol,seal=load(args.run_root/'PROTOCOL.json'),load(args.run_root/'CANDIDATES_SEALED.json')
    for name,expected in protocol['sources'].items():
        assert pin((args.ls159_root/name).read_bytes())==expected
    model_file=args.run_root/'MODEL.private.json.gz'
    assert pin(model_file.read_bytes())==protocol['model']
    model=load(model_file)
    assert 'nominal_raw' not in model
    publics=load(args.run_root/'TRAIN_PUBLICS.json')
    assert len(publics)==protocol['train_worlds']
    deltas,pins={'zero159':np.zeros((3,53))},{}
    for name in ('direct_raw','adam_raw','direct49_raw'):
        raw=(args.run_root/(name+'.f64le')).read_bytes()
        assert pin(raw)==seal['candidate_files'][name+'.f64le']
        deltas[name]=np.frombuffer(raw,dtype='<f8').reshape(3,53)
        pins[name]=pin(raw)
    sys.path.insert(0,str(args.ls159_root))
    import context, worlds
    ctx,actor,own,enumeration=context.load_model_context(model)
    eta,counts=F(protocol['eta']),Counter()
    labels=['e6',*deltas,'teacher']
    aggregate={name:dict(payoff=defaultdict(F),calls=F(0),gap=F(0),
        gap_by_action=defaultdict(F),gap_by_tick=defaultdict(F),calls_by_action=defaultdict(F),
        worlds_over_E6_calls=0,positive_gap_states=0,top=[]) for name in labels}
    records,terminal_gaps=[],[]
    for number,public in enumerate(publics):
        world=worlds.prepare(ctx,actor,own,enumeration,public,model,eta,counts)
        problem=bg.make_problem(world,[(0,4,5)]*len(world['phi']),eta)
        reference=bg.teacher(problem)
        assert reference['actions']==world['unrestricted']
        assert reference['values'][0]==world['unrestricted_value']
        terminal_gaps.append(world['unrestricted_value']-world['restricted_value'])
        policies={'e6':worlds.actions(world,None,'e6'),
            **{name:worlds.actions(world,d) for name,d in deltas.items()},'teacher':reference['actions']}
        results={name:bg.analyze(problem,actions,reference) for name,actions in policies.items()}
        record={'world':number,'physical':len(world['states']),'augmented':len(world['phi']),'policies':{}}
        for name,r in results.items():
            a,m,w=aggregate[name],r['metrics'],F(1,len(publics))
            for reward,mass in r['payoff'].items(): a['payoff'][reward]+=mass*w
            a['calls']+=m['calls']*w
            a['gap']+=r['root_support_gap']*w
            for action,gap in r['gap_by_action'].items(): a['gap_by_action'][action]+=gap*w
            for tick,gap in r['gap_by_tick'].items(): a['gap_by_tick'][tick]+=gap*w
            for mass,action in zip(r['occupancy'],policies[name]): a['calls_by_action'][action]+=mass*w
            a['worlds_over_E6_calls']+=m['calls']>results['e6']['metrics']['calls']
            a['positive_gap_states']+=len(r['positive_gap_states'])
            entries=[dict(x,world=number,mixture_contribution=x['weighted_Bellman_gap']*w)
                for x in r['positive_gap_states']]
            a['top']=sorted(a['top']+entries,key=lambda x:(-x['mixture_contribution'],x['world'],x['node']))[:20]
            record['policies'][name]={'metrics':m,'Bellman_gap':r['root_support_gap'],
                'root_action':policies[name][0],'positive_gap_states':len(r['positive_gap_states']),
                'telescoping_residual':r['telescoping_residual']}
        records.append(record)
        print(json.dumps({'phase':'existing_train_attribution','completed':number+1}),flush=True)
    metrics={name:bg.pmf_metrics(problem,a['payoff'],a['calls']) for name,a in aggregate.items()}
    base,teacher=metrics['e6'],metrics['teacher']
    summaries={}
    for name,a in aggregate.items():
        m=metrics[name]
        assert teacher['support']-m['support']==a['gap']
        potential,approximation=aggregate['e6']['gap'],a['gap']
        eta_difference=m['eta_gap']-base['eta_gap']
        assert m['J']-base['J']==potential-approximation+eta_difference
        s={k:v for k,v in a.items() if k not in ('payoff','calls')}
        s.update(metrics=m,teacher_potential_vs_E6=potential,
            approximation_loss_to_teacher=approximation,eta_gap_minus_E6=eta_difference,
            J_minus_E6=m['J']-base['J'],J_decomposition_residual=F(0),
            budget_margins={'mean_minus_E6':m['mean']-base['mean'],
                'risk_minus_E6':m['pooled_CVaR95']-base['pooled_CVaR95'],
                'calls_minus_E6':m['calls']-base['calls']},
            E6_gates={'mean':m['mean']>=base['mean'],'risk':m['pooled_CVaR95']<=base['pooled_CVaR95'],
                'calls':m['calls']<=base['calls']})
        summaries[name]=s
    result={'schema':'hepta-readonly-existing-train-attribution-v1','passed':True,
        'worlds':len(publics),'counts':dict(counts),'source_pins_checked':True,
        'checkpoint':protocol['checkpoint'],'sealed_candidates':pins,
        'seal':pin((args.run_root/'CANDIDATES_SEALED.json').read_bytes()),
        'training_publics':pin((args.run_root/'TRAIN_PUBLICS.json').read_bytes()),
        'unrestricted_minus_restricted_root':terminal_gaps,'summaries':summaries,'world_records':records,
        'new_worlds':0,'gradient_calls':0,'parameter_writes':0,'new_training_candidates':0,
        'test_records_loaded':False,'used_for_selection':False,
        'scope':'learned-law training-world action/state attribution; no population or weight-localization claim',
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,
        'helper_sources':{p.name:pin(p.read_bytes()) for p in [Path(bg.__file__),Path(__file__)]}}
    target=Path(__file__).resolve().parent/'TRAINING_BELLMAN_ATTRIBUTION.json'
    with target.open('x') as stream:
        json.dump(bg._json_value(result),stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write('\n')
    compact={name:{'metrics':{k:float(v) for k,v in s['metrics'].items()},
        'J_minus_E6':float(s['J_minus_E6']),'teacher_potential_vs_E6':float(s['teacher_potential_vs_E6']),
        'approximation_loss_to_teacher':float(s['approximation_loss_to_teacher']),
        'gap_by_action':{str(k):float(v) for k,v in s['gap_by_action'].items()},
        'calls_by_action':{str(k):float(v) for k,v in s['calls_by_action'].items()},
        'worlds_over_E6_calls':s['worlds_over_E6_calls'],'E6_gates':s['E6_gates']}
        for name,s in summaries.items()}
    print(json.dumps({'passed':True,'summaries':compact,'CPU_seconds':result['CPU_seconds'],
        'result':str(target)}),flush=True)

if __name__=='__main__': main()
