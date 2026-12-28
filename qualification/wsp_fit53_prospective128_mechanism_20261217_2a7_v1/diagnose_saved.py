"""Exposed evidence diagnosis only; never creates a new policy or checkpoint."""
from pathlib import Path
from fractions import Fraction as F
import datetime,gzip,json,os,resource,time
import numpy as np
from saved_core import (INPUT,LABELS,TERMINAL,action_value,canonical,decompose,exact,
                        feature_record,load_world,physical_summary,public_features_factory,sha,visit,unpack)
ROOT=Path(__file__).resolve().parent
ARMS=['parent','robust_f32','raw_autograd_f32','robust_duallaw_gate']
def save(path,value):
    raw=canonical(value)+b'\n'
    if str(path).endswith('.gz'):raw=gzip.compress(raw,mtime=0)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as handle:handle.write(raw)
    return {'path':str(path.relative_to(ROOT)),'bytes':len(raw),'sha256':sha(raw)}

def first_difference(law,first,second,states,root,cost):
    _,frontier,updates=visit(law,first,root,lambda i:int(first[i])!=int(second[i]))
    cost['common_prefix_passes']=cost.get('common_prefix_passes',0)+1
    cost['common_prefix_edge_updates']=cost.get('common_prefix_edge_updates',0)+updates
    return {'first_tick':min((states[i]['tick'] for i,p in frontier if p>0),default=None),
        'probability_of_any_divergence':sum((p for _,p in frontier),F(0)),
        'frontier':[{'state_index':i,'tick':states[i]['tick'],'probability':p,
                     'candidate_action':int(first[i]),'parent_action':int(second[i])} for i,p in frontier]}

def override_details(i,inputs,actions,values,laws):
    p,r,g=(int(actions[k][i]) for k in ['parent','robust_f32','robust_duallaw_gate'])
    perlaw={}
    for name,law in laws.items():
        P,R,G=(values[k+'__'+name] for k in ['parent','robust_f32','robust_duallaw_gate'])
        advantage=action_value(law,P,i,r)-P[i];raw_delta=R[i]-P[i]
        perlaw[name]={'proposal_advantage_using_parent_future':exact(advantage),
            'proposal_full_value_minus_parent':exact(raw_delta),
            'future_contribution_to_raw_improvement':exact(raw_delta-advantage),
            'gate_full_value_minus_parent':exact(G[i]-P[i]),'gate_minus_raw':exact(G[i]-R[i]),
            'parent_action_advantage_using_raw_future':exact(action_value(law,R,i,p)-R[i]),
            'negative_local_advantage_but_raw_future_compensates':advantage<0 and raw_delta>=0,
            'negative_local_advantage_but_raw_is_strictly_better':advantage<0 and raw_delta>0}
    for name,row in perlaw.items():
        other=next(k for k in laws if k!=name)
        row['own_one_step_pass_other_law_veto']=(row['proposal_advantage_using_parent_future']['exact']>=0 and
            perlaw[other]['proposal_advantage_using_parent_future']['exact']<0)
    return {'state_index':i,'tick':inputs['states'][i]['tick'],'parent_action':p,'proposal_action':r,
        'gate_action':g,'overridden_here':g!=r,'laws':perlaw}

def distribution(rows):
    if not rows:return {'worlds':0,'features':{}}
    keys=rows[0]['physical'].keys();out={}
    for key in keys:
        xs=[float(row['physical'][key]) for row in rows]
        out[key]={'mean':sum(xs)/len(xs),'minimum':min(xs),'maximum':max(xs)}
    return {'worlds':len(rows),'features':out,'descriptive_only_no_significance':True}

def main():
    began=time.monotonic();cpu=time.process_time()
    protocol=json.loads((ROOT/'READ_ONLY_PROTOCOL.json').read_bytes())
    for path,pin in protocol['source_sha256'].items():assert sha((ROOT/path).read_bytes())==pin
    for path,pin in protocol['input_sha256'].items():assert sha(Path(path).read_bytes())==pin
    out=ROOT/'output';out.mkdir(exist_ok=False)
    save(out/'CLAIM.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'protocol_sha256':sha((ROOT/'READ_ONLY_PROTOCOL.json').read_bytes()),'read_only_saved_evidence':True})
    result=json.loads((INPUT/'run/RESULT.json').read_bytes())
    assert result['status']=='COMPLETED' and len(result['world_archives'])==128
    feature_fn=public_features_factory();ledger=[];worlds=[];empty_all=[];gate_bad_all=[];root_cases=[]
    envelope_masks={};cost={'worlds_read':0,'states_read':0,'Bellman_substitution_rows':0,
        'saved_checkpoint_argmax_rows':0,'gate_rule_rows':0,'envelope_action_law_checks':0,'feature_records':0}
    for item in result['world_archives']:
        inputs,forward,values,report,laws=load_world(item,ledger)
        n=len(inputs['states']);root=inputs['root'];states=inputs['states'];masks=inputs['masks']
        tag=report['split']+'_'+format(report['index'],'02d')
        actions={arm:forward[arm+'__actions'].astype(int).tolist() for arm in ARMS}
        for arm in ARMS:
            assert len(actions[arm])==n
            if arm!='robust_duallaw_gate':
                q=forward[arm+'__q'];assert q.shape==(n,6) and np.isfinite(q).all()
                assert actions[arm]==np.where(np.asarray(masks,bool),q,-np.inf).argmax(1).tolist()
                cost['saved_checkpoint_argmax_rows']+=n
            for name,law in laws.items():
                V=values[arm+'__'+name];assert len(V)==n
                for i in range(n):
                    assert V[i]==action_value(law,V,i,actions[arm][i])
                    cost['Bellman_substitution_rows']+=1
        overrides=[]
        for i in range(n):
            p,r,g=(actions[k][i] for k in ['parent','robust_f32','robust_duallaw_gate'])
            advantages={name:action_value(law,values['parent__'+name],i,r)-values['parent__'+name][i] for name,law in laws.items()}
            assert g==(r if all(a>=0 for a in advantages.values()) else p)
            assert all(values['robust_duallaw_gate__'+name][i]>=values['parent__'+name][i] for name in laws)
            if g!=r:overrides.append(override_details(i,inputs,actions,values,laws))
            cost['gate_rule_rows']+=1
        bad_laws=[name for name in laws if values['robust_f32__'+name][root]<values['parent__'+name][root]]
        row={'world':tag,'split':report['split'],'index':report['index'],'states':n,'root':root,
            'bad_root_laws':bad_laws,'physical':physical_summary(inputs['public']),
            'root_actions':{k:actions[k][root] for k in ARMS},'root_decomposition':{},'overrides':len(overrides)}
        case={'world':tag,'public':inputs['public'],'root_cases':{},'saved_first_divergence_features':{}}
        for arm in ['robust_f32','raw_autograd_f32']:
            row['root_decomposition'][arm]={};case['root_cases'][arm]={}
            for name,law in laws.items():
                d=decompose(law,actions[arm],actions['parent'],values['parent__'+name],values[arm+'__'+name],states,root,cost)
                row['root_decomposition'][arm][name]={k:v for k,v in d.items() if k!='contributions'}
                if bad_laws:
                    first=first_difference(law,actions[arm],actions['parent'],states,root,cost)
                    case['root_cases'][arm][name]={'decomposition':d,'first_difference':first}
                    for f in first['frontier']:
                        key=str(f['state_index'])
                        if key not in case['saved_first_divergence_features']:
                            case['saved_first_divergence_features'][key]=feature_record(inputs,forward,f['state_index'],feature_fn)
                            cost['feature_records']+=1
        if bad_laws:root_cases.append(case)
        gate_bad=[]
        for name,law in laws.items():
            G=values['robust_duallaw_gate__'+name];R=values['robust_f32__'+name]
            for i in range(n):
                if G[i]>=R[i]:continue
                d=decompose(law,actions['robust_duallaw_gate'],actions['robust_f32'],R,G,states,i,cost)
                current=override_details(i,inputs,actions,values,laws);contributors=[]
                for entry in d['contributions']:
                    ci=entry['state_index'];assert actions['robust_duallaw_gate'][ci]!=actions['robust_f32'][ci]
                    contributors.append({**entry,'override':override_details(ci,inputs,actions,values,laws)})
                gate_bad.append({'world':tag,'law':name,'state_index':i,'current':current,
                    'current_feature':feature_record(inputs,forward,i,feature_fn),'decomposition':d,
                    'override_contributors':contributors})
                cost['feature_records']+=1
        gate_bad_all.extend(gate_bad)
        save(out/'worlds'/f'{tag}.private.json.gz',{'world':tag,'overrides':overrides,'gate_bad_states':gate_bad})
        envelope={name:[max(p,r) for p,r in zip(values['parent__'+name],values['robust_f32__'+name])] for name in laws}
        bitmask=[];empty=[]
        for i in range(n):
            legal=[a for a,b in enumerate(masks[i]) if b]
            margins={};safe={}
            for name,law in laws.items():
                W=envelope[name]
                margins[name]={a:action_value(law,W,i,a)-W[i] for a in legal}
                safe[name]={a for a,m in margins[name].items() if m>=0}
                assert safe[name]  # Single-law nonemptiness theorem.
                cost['envelope_action_law_checks']+=len(legal)
            common=set.intersection(*safe.values());bitmask.append(sum(1<<a for a in common))
            if not common:
                delta={name:values['robust_f32__'+name][i]-values['parent__'+name][i] for name in laws}
                assert delta['independent']*delta['learned']<0
                entry={'world':tag,'state_index':i,'state':states[i],'legal':legal,
                    'all_legal_actions_terminal':all(a in TERMINAL for a in legal),
                    'single_law_safe_actions':{name:sorted(s) for name,s in safe.items()},
                    'action_margins_exact':margins,'robust_minus_parent':delta,
                    'envelope':{name:envelope[name][i] for name in laws},
                    'posterior':{name:inputs['raw_laws'][name]['posterior'][i] for name in laws}}
                if entry['all_legal_actions_terminal']:
                    weights={'independent':abs(laws['learned']['rewards'][i][5]),
                             'learned':abs(laws['independent']['rewards'][i][5])}
                    weighted={a:sum((weights[name]*margins[name][a] for name in laws),F(0)) for a in legal}
                    entry['nonnegative_separating_certificate']={
                        'weights':weights,'weighted_action_margins':weighted,
                        'all_strictly_negative':all(v<0 for v in weighted.values()),
                        'if_valid_excludes_all_randomized_terminal_policies':all(v<0 for v in weighted.values())}
                empty.append(entry)
        empty_all.extend(empty);envelope_masks[tag]=np.asarray(bitmask,dtype=np.uint8)
        row['envelope_empty_states']=len(empty);row['envelope_empty_terminal_states']=sum(x['all_legal_actions_terminal'] for x in empty)
        save(out/'worlds'/f'{tag}.diagnostic.private.json.gz',{'summary':row,
            'root_case':case if bad_laws else None,'envelope_empty':empty,'envelope_sets':bitmask})
        worlds.append(row);cost['worlds_read']+=1;cost['states_read']+=n
        assert time.monotonic()-began<protocol['wall_seconds']
        assert resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024<protocol['rss_bytes']
        if cost['worlds_read']%16==0:print(json.dumps({'read_worlds':cost['worlds_read'],'envelope_empty_states':len(empty_all)}),flush=True)
    assert cost['worlds_read']==128 and cost['states_read']==57981
    assert cost['Bellman_substitution_rows']==463848 and cost['saved_checkpoint_argmax_rows']==173943
    assert len(root_cases)==11
    gate_summary={}
    for name in ['independent','learned']:
        subset=[x for x in gate_bad_all if x['law']==name]
        assert len(subset)==(16 if name=='independent' else 21)
        changed=[x for x in subset if x['current']['overridden_here']]
        assert all(x['current']['laws'][name]['proposal_full_value_minus_parent']['exact']>0 for x in subset)
        gate_summary[name]={'negative_states':len(subset),'overridden_here':len(changed),
            'same_current_action_downstream_loss':len(subset)-len(changed),
            'current_local_negative_fully_compensated_by_raw_future':sum(x['current']['laws'][name]['negative_local_advantage_but_raw_is_strictly_better'] for x in changed),
            'current_own_one_step_pass_other_law_veto':sum(x['current']['laws'][name]['own_one_step_pass_other_law_veto'] for x in changed),
            'all_raw_values_at_loss_states_strictly_above_parent':True}
    distributions={split:{label:distribution([w for w in worlds if w['split']==split and bool(w['bad_root_laws'])==flag])
        for label,flag in [('bad_root_worlds',True),('other_worlds',False)]} for split in ['iid','ood']}
    summary={'schema':'exposed-prospective128-mechanism-diagnostic-v1','status':'COMPLETED',
        'cost':cost,'root_loss_worlds':[r['world'] for r in root_cases],
        'root_actions_unchanged_in_all_loss_worlds':all(w['root_actions']['parent']==w['root_actions']['robust_f32'] for w in worlds if w['bad_root_laws']),
        'gate_loss_summary':gate_summary,'envelope':{'empty_states':len(empty_all),
            'worlds_with_empty_states':len({x['world'] for x in empty_all}),
            'empty_terminal_states':sum(x['all_legal_actions_terminal'] for x in empty_all),
            'terminal_randomized_impossibility_certificates':sum(x.get('nonnegative_separating_certificate',{}).get('all_strictly_negative',False) for x in empty_all),
            'all_single_law_sets_nonempty':True,'new_policy_chosen_or_evaluated':False,
            'nonterminal_empty_does_not_by_itself_prove_global_infeasibility':True},
        'physical_distributions':distributions,'input_result_sha256':sha((INPUT/'run/RESULT.json').read_bytes()),
        'source_sha256':protocol['source_sha256'],'new_actor_calls':0,'new_training_steps':0,
        'new_solver_calls':0,'new_worlds':0,'new_entropy':0,'new_alpha':'0',
        'new_policy_DP':0,'wall_seconds':time.monotonic()-began,'cpu_seconds':time.process_time()-cpu}
    save(out/'WORLD_DIAGNOSTICS.private.json.gz',worlds)
    save(out/'ROOT_LOSS_CASES.private.json.gz',root_cases)
    save(out/'GATE_LOSS_CASES.private.json.gz',gate_bad_all)
    save(out/'ENVELOPE_EMPTY_CASES.private.json.gz',empty_all)
    with (out/'ENVELOPE_ACTION_SETS.private.npz').open('xb') as handle:np.savez_compressed(handle,**envelope_masks)
    save(out/'READ_LEDGER.json',ledger);save(out/'SUMMARY.json',summary)
    print(json.dumps({'status':summary['status'],'cost':cost,'gate':gate_summary,'envelope':summary['envelope'],'wall_seconds':summary['wall_seconds']}),flush=True)

if __name__=='__main__':main()
