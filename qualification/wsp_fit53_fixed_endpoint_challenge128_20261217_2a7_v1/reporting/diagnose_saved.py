"""Post-outcome explanations of frozen policies; no new model or value DP."""
from pathlib import Path
from fractions import Fraction as F
import gzip,json,time,resource
import numpy as np
from saved_core import INPUT,LABELS,TERMINAL,action_value,canonical,decompose,exact,load_world,sha,unpack,visit,word
ROOT=Path(__file__).resolve().parent
ARMS=('parent','robust_f32','raw_autograd_f32','reachable_repair_f32')
REPAIR='reachable_repair_f32'
def save(path,x):
    b=canonical(x)+b'\n'
    if str(path).endswith('.gz'):b=gzip.compress(b,mtime=0)
    with path.open('xb') as f:f.write(b)
def first_difference(law,a,b,states,root,cost):
    _,frontier,updates=visit(law,a,root,lambda i:int(a[i])!=int(b[i]))
    cost['common_prefix_passes']+=1;cost['common_prefix_edge_updates']+=updates
    return {'first_tick':min((states[i]['tick'] for i,p in frontier if p>0),default=None),
        'probability_any_divergence':sum((p for _,p in frontier),F(0)),
        'frontier':[{'state':i,'tick':states[i]['tick'],'probability':p,
                     'repair_action':int(a[i]),'reference_action':int(b[i])} for i,p in frontier]}
def account(inputs,law,actions,values,cost):
    mass,_,edges=visit(law,actions,inputs['root'])
    cost['fee_occupancy_passes']+=1;cost['fee_occupancy_edge_updates']+=edges
    reward=F(0);fees=F(0);nominal={'read':F(0),'repair':F(0),'latency':F(0)}
    counts={str(a):F(0) for a in range(6)};events=[]
    for i,p in enumerate(mass):
        if not p:continue
        a=actions[i];counts[str(a)]+=p;st=inputs['states'][i];pub=inputs['public'];t=st['tick']
        if a in TERMINAL:reward+=p*law['rewards'][i][a]
        else:
            fees+=p*sum((pr*fee for pr,_ch,fee in law['edges'][i][a]),F(0))
            nominal['latency']+=p*word(pub['latency_price']*pub['duration'][t])
            if a==2:nominal['read']+=p*word(pub['read_price'][t])
            if a==3:nominal['repair']+=p*word(pub['repair_price'])
        if a in (2,3,4,5):
            ev={'state':i,'tick':t,'action':a,'probability':p}
            if a==2:ev.update({'nominal_read_fee':pub['read_price'][t],
                'due_tick':t+pub['read_delay'][t],'past_horizon':t+pub['read_delay'][t]>6})
            events.append(ev)
    assert reward-fees==values[inputs['root']]
    return {'root_value':values[inputs['root']],'terminal_reward':reward,'stored_total_fees':fees,
        'nominal_fees':nominal,'stored_fee_rounding_residual':fees-sum(nominal.values(),F(0)),
        'expected_action_counts':counts,'events':events}
def state_fact(inputs,forward,i):
    legal=[a for a,b in enumerate(inputs['masks'][i]) if b];scores={}
    for arm in ARMS:
        q=forward[arm+'__q'][i];a=int(forward[arm+'__actions'][i])
        margins=[word(float(q[a]))-word(float(q[b])) for b in legal if b!=a]
        scores[arm]={'action':a,'label':LABELS[a],'q':q.tolist(),'belief':float(forward[arm+'__belief'][i]),
            'logit':float(forward[arm+'__logit'][i]),'minimum_chosen_score_margin':min(margins) if margins else None}
    return {'index':i,'state':inputs['states'][i],'mask':inputs['masks'][i],
        'saved_mass33':forward['common_mass'][i].tolist(),'saved_bank9':forward['common_bank'][i].tolist(),
        'scores':scores,'stored_law_posterior':{l:r['posterior'][i] for l,r in inputs['raw_laws'].items()}}

def main():
    start=time.monotonic();cpu=time.process_time();p=json.loads((ROOT/'READ_ONLY_ANALYSIS_PROTOCOL.json').read_bytes())
    for path,pin in p['inputs'].items():assert sha((INPUT/path).read_bytes())==pin
    for path,pin in p['source'].items():assert sha((ROOT/path).read_bytes())==pin
    out=ROOT/'diagnostic';out.mkdir(exist_ok=False)
    result=json.loads((INPUT/'run/RESULT.json').read_bytes())
    world_reports=json.loads((INPUT/'run/WORLD_AGGREGATES.private.json').read_bytes())
    select={w['split']+'_'+str(w['index']).zfill(2) for w in world_reports
        if any(x['below_floor'] for x in w['repair_root_floor'].values()) or
        any(unpack(x['root_delta_exact'])<0 for x in w['pairwise']['repair_minus_raw_autograd']['laws'].values())}
    cost={'worlds_read':0,'states_read':0,'Bellman_substitution_rows':0,'saved_argmax_rows':0,
        'common_prefix_passes':0,'common_prefix_edge_updates':0,'fee_occupancy_passes':0,'fee_occupancy_edge_updates':0}
    ledger=[];cases=[];summary=[]
    for item in result['world_archives']:
        tag=Path(item['path']).name.removesuffix('.tar.gz')
        if tag not in select:continue
        inputs,forward,values,report,laws=load_world(item,ledger)
        n=len(inputs['states']);root=inputs['root'];states=inputs['states']
        actions={a:forward[a+'__actions'].astype(int).tolist() for a in ARMS}
        for arm in ARMS:
            q=forward[arm+'__q'];assert q.shape==(n,6) and np.isfinite(q).all()
            assert actions[arm]==np.where(np.asarray(inputs['masks'],bool),q,-np.inf).argmax(1).tolist()
            cost['saved_argmax_rows']+=n
            for name,law in laws.items():
                V=values[arm+'__'+name]
                for i,v in enumerate(V):
                    assert v==action_value(law,V,i,actions[arm][i]);cost['Bellman_substitution_rows']+=1
        case={'world':'challenge128.'+tag,'public':inputs['public'],'root':root,'laws':{},'state_facts':{}}
        compact={'world':'challenge128.'+tag,'states':n,'root_actions':{a:actions[a][root] for a in ARMS},'laws':{}}
        for name,law in laws.items():
            accounting={a:account(inputs,law,actions[a],values[a+'__'+name],cost) for a in ARMS}
            comparison={};facts=set()
            for ref in ARMS[:-1]:
                d=decompose(law,actions[REPAIR],actions[ref],values[ref+'__'+name],values[REPAIR+'__'+name],states,root,cost)
                first=first_difference(law,actions[REPAIR],actions[ref],states,root,cost)
                facts.update(x['state'] for x in first['frontier']);facts.update(x['state_index'] for x in d['contributions'])
                diff={k:accounting[REPAIR][k]-accounting[ref][k] for k in ('root_value','terminal_reward','stored_total_fees','stored_fee_rounding_residual')}
                assert diff['terminal_reward']-diff['stored_total_fees']==diff['root_value']==d['delta']['exact']
                comparison[ref]={'decomposition':d,'first_difference':first,'fee_and_reward_delta':diff}
            teacher='parent' if values['parent__'+name][root]>values['robust_f32__'+name][root] else 'robust_f32'
            floor=values[teacher+'__'+name][root];margin=values[REPAIR+'__'+name][root]-floor
            td=comparison[teacher]['decomposition']
            if margin<0:assert td['negative_contributions']['exact']<0
            case['laws'][name]={'fixed_root_selected_teacher':teacher,'repair_minus_root_floor':margin,
                'accounting':accounting,'repair_vs':comparison}
            compact['laws'][name]={'fixed_root_selected_teacher':teacher,'repair_minus_root_floor':exact(margin),
                'first_negative_teacher_advantage_tick':td['first_negative_advantage_tick'],
                'negative_teacher_contributions':td['negative_contributions'],
                'positive_teacher_contributions':td['positive_contributions'],
                'repair_vs':{ref:{'delta':r['decomposition']['delta'],'first_tick':r['first_difference']['first_tick'],
                    'first_actions':[[LABELS[x['reference_action']],LABELS[x['repair_action']],x['tick']] for x in r['first_difference']['frontier']],
                    'fee_and_reward_delta':{k:exact(v) for k,v in r['fee_and_reward_delta'].items()}}
                    for ref,r in comparison.items()}}
            for i in sorted(facts):
                if str(i) not in case['state_facts']:case['state_facts'][str(i)]=state_fact(inputs,forward,i)
        cases.append(case);summary.append(compact);cost['worlds_read']+=1;cost['states_read']+=n
        assert time.monotonic()-start<p['wall_seconds']
        assert resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024<p['rss_bytes']
    assert len(cases)==len(select)
    save(out/'DETAILS.private.json.gz',cases);save(out/'SUMMARY.json',{'schema':'post-challenge-saved-policy-diagnosis-v1',
        'post_outcome_selection_explicit':True,'worlds':summary,'cost':cost,'new_Actor':0,'new_model':0,
        'new_policy_value_DP':0,'new_solver':0,'new_training':0,'new_world_or_entropy':0,'new_alpha':'0',
        'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()-cpu,
        'scope':'Only stored exact values and fixed-policy occupancies. No checkpoint modification, counterfactual policy or generalization inference.'})
    save(out/'READ_LEDGER.json',ledger)
    print(json.dumps({'worlds':len(cases),'cost':cost,'new_Actor':0,'new_value_DP':0,'wall_seconds':time.monotonic()-start}))
if __name__=='__main__':main()
