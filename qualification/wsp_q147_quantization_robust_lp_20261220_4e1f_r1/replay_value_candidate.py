"""One original Actor sweep and one original exact DAG sweep per fixed law."""
from fractions import Fraction as F
from event_io import need,read_json,write_json,save_npz,load_npz
def compare(values,baseline,root):
    delta=[a-b for a,b in zip(values,baseline)]
    return {'improved_states':sum(x>0 for x in delta),'unchanged_states':sum(x==0 for x in delta),'decreased_states':sum(x<0 for x in delta),'minimum_delta_exact':str(min(delta)),'maximum_delta_exact':str(max(delta)),'root_delta_exact':str(delta[root])}
def replay_once(np,r3,candidate,selected,centers,private,cost):
    from original import load_context
    from frozen_value_core import prepare_law,verify_baseline,evaluate
    source=r3/'inputs/base/private/source/original_sources';pins0=read_json(source/'ORIGINAL_SOURCE_PINS.json');pins={k:{'bytes':v['bytes'],'sha256':v['sha256']} for k,v in pins0.items()}
    _,Actor,*_=load_context(np,source,pins,cost);actor=Actor(candidate)
    choice=selected['selected'];target_gid=int(choice['group']);target_action=int(choice['action']);witness=choice['first_entry_witness']
    protected={int(g):int(a) for g,a in choice['protected_group_winners']};groups=[None]*13452;safe=[None]*13452
    for c in centers:
        for j in c['members']:
            need(groups[j] is None,'Overlapping replay group');groups[j]=int(c['group']);safe[j]=set(c['safe'])
    need(all(g is not None for g in groups),'Incomplete replay groups')
    prior=read_json(r3/'inputs/base/results/design33/PRE_SOLVER_RECEIPT.json');out=private/'replay';out.mkdir(exist_ok=False)
    summaries=[];violations={'unsafe_states':[],'target_group_states':[],'protected_group_states':[]};fixed_changed={k:0 for k in ('belief','logit','mass','bank','terminal_q')};path_checks=[];offset=0
    for wi,item in enumerate(prior['inputs']):
        short=f"{item['phase']}_{item['index']:02d}";prefix=f'{wi:02d}_{short}'
        world=read_json(r3/f'inputs/base/private/worlds/{short}_inputs.json.gz');n=len(world['states']);masks=np.asarray(world['masks'],dtype=bool);root=int(world['root'])
        base_forward=load_npz(np,r3/f'replay/{prefix}_forward.npz',('q','actions','belief','logit','mass','bank'))
        saved_values=read_json(r3/f'replay/{prefix}_values_PRIVATE.json.gz')
        predictions=[]
        for state in world['states']:
            need(cost['Actor_calls']<13452,'Original Actor cap');cost['Actor_calls']+=1
            predictions.append(actor.predict(world['public'],state))
        q=np.asarray([r['q'] for r in predictions],dtype=np.float64);need(q.shape==(n,6) and np.isfinite(q).all(),'Invalid original Actor output')
        actions=np.where(masks,q,-np.inf).argmax(1).astype(np.int64);channels={k:np.asarray([r[k] for r in predictions],dtype=np.float64) for k in ('belief','logit','mass','bank')}
        for k,a in channels.items():
            old=base_forward[k];need(a.shape==old.shape and np.isfinite(a).all(),'Fixed channel shape/domain: '+k)
            fixed_changed[k]+=int(np.count_nonzero(a.view(np.uint64)!=old.view(np.uint64)))
        fixed_changed['terminal_q']+=int(np.count_nonzero(q[:,[0,4,5]].view(np.uint64)!=base_forward['q'][:,[0,4,5]].view(np.uint64)))
        for i,a in enumerate(map(int,actions)):
            j=offset+i;gid=groups[j]
            if a not in safe[j]:violations['unsafe_states'].append(j)
            if gid==target_gid and a!=target_action:violations['target_group_states'].append(j)
            if gid in protected and a!=protected[gid]:violations['protected_group_states'].append(j)
        save_npz(np,out/(prefix+'_forward.private.npz'),q=q,actions=actions,**channels)
        law_summaries={};values_output={}
        for name in ('independent','learned'):
            law=prepare_law(world['raw_laws'][name],world['states'],world['masks'],cost)
            cached=saved_values[name];reference=list(map(F,cached['reference']));parent=list(map(F,cached['parent']));v1=list(map(F,cached['v1']))
            need(reference==list(map(F,cached['candidate'])) and len(reference)==len(parent)==len(v1)==n,'Saved R3/reference/baseline extent')
            verify_baseline(law,list(map(int,base_forward['actions'])),reference,cost)
            value=evaluate(law,list(map(int,actions)),cost,66,26904)
            law_summaries[name]={'vs_reference':compare(value,reference,root),'vs_parent':compare(value,parent,root),'vs_v1':compare(value,v1,root)}
            values_output[name]={'candidate':value,'reference':reference,'parent':parent,'v1':v1}
            if wi==int(witness['world']) and name==witness['law']:
                for edge in choice['path']:
                    state,action,index=int(edge['state']),int(edge['action']),int(edge['edge_index']);stored=law['edges'][state][action][index]
                    need(stored==(F(edge['probability']),int(edge['child']),F(edge['fee'])),'Selected path edge identity changed')
                    path_checks.append({'state':state,'expected_action':action,'actual_action':int(actions[state]),'retained':int(actions[state])==action,'edge_probability_exact':str(stored[0])})
        write_json(out/(prefix+'_values.private.json.gz'),values_output,True)
        summary={'world':wi,'phase':item['phase'],'index':int(item['index']),'states':n,'changed_actions_vs_R3_and_reference':int(np.count_nonzero(actions!=base_forward['actions'])),'laws':law_summaries};summaries.append(summary)
        write_json(out/(prefix+'_summary.private.json'),summary);offset+=n
        print(__import__('json').dumps({'stage':'original_Actor_and_DAG','worlds_completed':wi+1,'Actor_calls':cost['Actor_calls'],'candidate_DAG_passes':cost['fresh_value_passes']}),flush=True)
    need(offset==13452 and cost['Actor_calls']==13452 and cost['fresh_value_passes']==66 and cost['fresh_value_updates']==26904,'Incomplete unique Actor/DAG sweep')
    ref_safe=all(s['laws'][name]['vs_reference']['decreased_states']==0 for s in summaries for name in ('independent','learned'))
    selected_delta=F(summaries[int(witness['world'])]['laws'][witness['law']]['vs_reference']['root_delta_exact'])
    gates={'all_actual_actions_reference_safe':not violations['unsafe_states'],'target_group_actual_action':not violations['target_group_states'],'protected_groups_actual_actions':not violations['protected_group_states'],'selected_original_positive_path_retained':len(path_checks)==len(choice['path']) and all(x['retained'] for x in path_checks),'all_state_values_nondecreasing_vs_reference_both_laws':ref_safe,'selected_root_law_strictly_improved':selected_delta>0,'all_fixed_upstream_and_Belief_output_words_identical_R3':all(v==0 for v in fixed_changed.values())}
    write_json(private/'ACTOR_ACCEPTANCE_DETAILS.private.json',{'violations':violations,'path_checks':path_checks,'fixed_output_changed_words':fixed_changed,'gates':gates})
    totals={}
    for baseline in ('reference','parent','v1'):
        rows=[s['laws'][name]['vs_'+baseline] for s in summaries for name in ('independent','learned')]
        totals[baseline]={'improved_state_law_pairs':sum(r['improved_states'] for r in rows),'unchanged_state_law_pairs':sum(r['unchanged_states'] for r in rows),'decreased_state_law_pairs':sum(r['decreased_states'] for r in rows),'improved_roots':sum(F(r['root_delta_exact'])>0 for r in rows),'unchanged_roots':sum(F(r['root_delta_exact'])==0 for r in rows),'decreased_roots':sum(F(r['root_delta_exact'])<0 for r in rows)}
    return {'gates':gates,'all_gates_pass':all(gates.values()),'selected_root_delta_exact':str(selected_delta),'world_summaries':summaries,'comparisons':totals,'fixed_output_changed_words':fixed_changed,'violation_counts':{k:len(v) for k,v in violations.items()},'changed_actions_vs_R3_and_reference':sum(s['changed_actions_vs_R3_and_reference'] for s in summaries)}
