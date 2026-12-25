"""One original-Actor forward at each protected row; no value DP."""
from pathlib import Path
import json
import numpy as np
import scipy
from scipy.linalg import expm  # original second BLAS image; never executed
from actor_capture import actor_factory
from numeric_profile import RoundingGuard,observe
from f32_codec import decode_f32
from expected_roots import build as build_expected_roots
from joint_inner import fr,TARGET,STRICT,NUMERICAL,EDITABLE
from io2241 import need,sha,canonical,stable_read,external,decl,parse,arrays,eq,save,save_arrays,recheck_inputs,Reader
import capture_hidden as prior_capture

LAWS=('independent','learned')

def manifest(raw,expected_count=None):
    rows=json.loads(raw)['files'];pins={r['path']:r for r in rows}
    need(len(pins)==len(rows) and (expected_count is None or len(rows)==expected_count),'complete unique manifest')
    return pins

def check_closed(world,labels,counts):
    """Local edge membership, not value recursion or a new policy search."""
    need(world['root'] in labels,'protected root included')
    for law in LAWS:
        raw=world['raw_laws'][law];counts['closed_set_invariance_law_passes']+=1
        for i,a in labels.items():
            counts['closed_set_action_rows_checked']+=1
            if a not in EDITABLE:continue
            edges=raw['edges'][i][a-1];need(isinstance(edges,list) and 0<len(edges)<=64,'bounded complete selected continuation')
            positive=False
            for mass,child,fee in edges:
                need(np.isfinite(mass) and mass>=0 and np.isfinite(fee) and fee>=0,'saved finite mass/fee')
                need(type(child) is int and i<child<len(world['states']) and world['states'][child]['tick']==world['states'][i]['tick']+1,'same strict DAG')
                counts['closed_set_edge_records_checked']+=1
                if mass>0:
                    need(child in labels,'all positive successors remain in frozen target set');positive=True
            need(positive,'positive continuation total')

def run(p,payload,out,counts,imports):
    counts.update(new_Actor_calls_started=0,new_Actor_calls_completed=0,observed_head_tanh_calls=0,
        old_rows_checked=0,new_rows_checked=0,worlds_completed=0,actual_editable_margin_checks=0,
        actual_fixed_terminal_comparisons=0,body_H_checks=0,fixed_output_field_checks=0,
        saved_baseline_action_checks=0,closed_set_invariance_law_passes=0,
        closed_set_action_rows_checked=0,closed_set_edge_records_checked=0)
    expected=json.loads(decl(p,payload,'original_numeric_profile'));guard=RoundingGuard()
    need(canonical(observe(np,scipy,guard))==canonical(expected),'exact original Actor numeric profile')
    save(out,'NUMERIC_PROFILE_BEFORE.json',observe(np,scipy,guard))
    need(imports['protocol_sha256']==p['_protocol_sha256'] and set(imports['files'])=={'candidate','candidate_freeze','plan_result'},'exact preceding planning imports')
    imported={k:stable_read(v['path'],v,'sole planning '+k) for k,v in imports['files'].items()}
    plan=json.loads(imported['plan_result']);freeze=json.loads(imported['candidate_freeze'])
    need(plan['protocol_sha256']==freeze['protocol_sha256']==p['_protocol_sha256'],'planning protocol binding')
    need(plan['stored_gate'] is True and plan['audit_eligible'] is True,'stored proof gate precedes Actor')
    blob=imported['candidate'];csha=sha(blob)
    need((len(blob),csha)==(freeze['candidate']['bytes'],freeze['candidate']['sha256']) and
         freeze['candidate']==plan['candidate'],'one frozen complete checkpoint')
    proof_pin=freeze['stored_proof']
    proof=parse(stable_read(Path(p['execution_root'])/'planning'/proof_pin['path'],proof_pin,'stored word proof'),proof_pin['path'])
    need(proof['stored_executable_geometry_gate'] is True and proof['all_stored_margin_lower_bounds_pass'] is True and
         proof['stored_historical_radius_pass'] is True,'independent actual stored word certificate')
    data=arrays(external(p,'combined2241'))
    bp4_raw=external(p,'BP4');bp4={k:np.asarray(v,np.float64) for k,v in decode_f32(bp4_raw).items()}
    net={k:np.asarray(v,np.float64) for k,v in decode_f32(blob).items()}
    need(all(eq(net[k],bp4[k]) for k in ('w1','b1')) and eq(net['w2'][3],bp4['w2'][3]) and
         eq(net['b2'][3],bp4['b2'][3]),'trunk and Belief actual F32 words unchanged')
    need(eq(np.column_stack((bp4['w2'],bp4['b2'])),data['reference_head']),'complete same BP4 reference')
    fresh_pins=manifest(decl(p,payload,'fresh_master'),353);old_pins=manifest(decl(p,payload,'old_master'))
    fresh=Reader(p['original_fresh_root'],fresh_pins);old=Reader(p['old_design_root'],old_pins)
    template=fresh.raw('inputs/parent_template.private.json.gz')
    need(template==old.raw('inputs/parent_template.private.json.gz'),'same physical model source on both cohorts')
    model=parse(template,'template.gz');physical=sha(canonical({k:v for k,v in model.items() if k!='network'}))
    capfreeze=json.loads(decl(p,payload,'capture_freeze'));capresult=json.loads(decl(p,payload,'capture_result'))
    cap_protocol_raw=decl(p,payload,'capture_protocol');cap_receipt=json.loads(decl(p,payload,'capture_execution_receipt'))
    need(capresult['protocol_sha256']==capfreeze['protocol_sha256']==cap_receipt['protocol_sha256']==sha(cap_protocol_raw)
         and cap_receipt['exit_code']==0,'original capture execution binding')
    need(physical==capfreeze['physical_template_identity'] and csha!=p['BP4_sha256'],'same physics and a nonbaseline repair')
    need(capfreeze['all_original_BP4_output_words_equal'] and capfreeze['exact_original_numeric_profile_pass'] and
         capresult['all_original_BP4_output_words_equal'],'qualified real baseline capture')
    need(capresult['combined2241_inputs']['sha256']==p['external_inputs']['combined2241']['sha256'],'combined capture binding')
    model['network']=net
    for name in ('joint_deploy.py','joint_task.py','legacy_task.py'):
        rel='inputs/original_sources/'+name
        need(old_pins[rel]==fresh_pins[rel],'same original Actor source pin across both cohorts')
    Actor,observer,ast_sha=actor_factory(fresh,need,sha)
    need(ast_sha==capfreeze['original_Actor_AST_sha256']==p['original_Actor_AST_sha256'],'same original full Actor AST')
    actor=Actor(model);prior_capture.np=np
    selector=json.loads(decl(p,payload,'selector'));selector_result=json.loads(decl(p,payload,'selector_result'))
    selector_protocol_raw=decl(p,payload,'selector_protocol')
    selector_receipt=json.loads(decl(p,payload,'selector_execution_receipt'))
    need(selector['protocol_sha256']==selector_result['protocol_sha256']==selector_receipt['protocol_sha256']==sha(selector_protocol_raw)
         and selector_receipt['exit_code']==0,'original selector execution binding')
    need(selector_result['status']=='COMPLETE_SAVED_SUPPORT_SELECTOR_FROZEN' and
         selector_result['selector']['sha256']==sha(decl(p,payload,'selector')),'same finished selector')
    need(selector['concatenated_world_order_uint8_policy_sha256']==p['fresh_target_policy_sha256'],'fixed fresh target policy')
    old_result=json.loads(decl(p,payload,'old_preflight_result'))
    need(old_result['status']=='COMPLETE_SAVED_CLOSURE_PREFLIGHT' and old_result['policy_star_sha256']==p['old_target_policy_sha256'],'same old closure')
    old_target=json.loads(decl(p,payload,'old_full161_target_result'))
    need(all(old_target[k] for k in ('all_protected_actions_equal_pi_star','all_roots_equal_predeclared_pi_star_values',
         'all161_two_law_roots_not_worse_than_BP4','all_original_parent_R_floors_pass')),'qualified saved old root values')
    expected_roots=json.loads(decl(p,payload,'expected_roots'))
    need(len(expected_roots['worlds'])==289 and expected_roots['all_target_roots_meet_original_floor'],'frozen saved value references')
    rebuilt=build_expected_roots({k:decl(p,payload,k) for k in ('old_full161_target_result','selector','fresh_world_aggregates','viability_result')})
    need(canonical(rebuilt)==canonical(expected_roots),'independent exact saved-value substitution')
    counts['saved_root_value_pairs_substituted']=578
    target_changed=set(np.flatnonzero(np.where(data['masks'],data['BP4_q'],-np.inf).argmax(1)!=data['desired_actions']).tolist())
    counts['saved_argmax_classification_rows']=2241
    need(len(target_changed)==20 and 703 in target_changed,'same changed labels')
    reports=[];seen=set()

    def check_row(domain,tag,world,i,j,baseline):
        need(j not in seen and int(data['domain'][j])==domain and int(data['local_states'][j])==i,'unique selected row')
        seen.add(j);mask=np.asarray(world['masks'][i],bool);winner=int(data['desired_actions'][j])
        need(np.array_equal(mask,data['masks'][j]) and mask[winner] and eq(data['BP4_q'][j],baseline['q']),'same original mask/q')
        need(eq(data['hidden49'][j],baseline['hidden49']),'same original captured H')
        oldaction=int(np.where(mask,baseline['q'],-np.inf).argmax())
        need((oldaction!=winner)==(j in target_changed),'same saved target-change predicate')
        counts['saved_baseline_action_checks']+=1
        need(counts['new_Actor_calls_started']<2241,'one Actor per protected row')
        observer.last_tanh=None;before=observer.tanh_calls;guard.check()
        counts['new_Actor_calls_started']+=1
        pred=actor.predict(world['public'],world['states'][i]);counts['new_Actor_calls_completed']+=1;counts['new_head_forward_completed']+=1;guard.check()
        h=observer.last_tanh;calls=observer.tanh_calls-before;counts['observed_head_tanh_calls']+=calls
        actual={k:np.asarray(pred[k],np.float64) for k in ('q','belief','logit','mass','bank')}
        try:
            need(calls==1 and isinstance(h,np.ndarray) and h.shape==(48,) and h.dtype==np.float64,'single passive original tanh')
            need(eq(h,baseline['hidden49'][:48]) and baseline['hidden49'][48]==1,'actual H remains bit identical')
            counts['body_H_checks']+=1
            need(all(np.isfinite(v).all() for v in actual.values()) and actual['q'].shape==(6,),'finite original Actor fields')
            for k in ('belief','logit','mass','bank'):
                need(eq(actual[k],np.asarray(baseline[k],np.float64)),'actual fixed '+k+' words')
                counts['fixed_output_field_checks']+=1
            need(eq(actual['q'][[0,4,5]],baseline['q'][[0,4,5]]),'actual terminal words')
            counts['fixed_output_field_checks']+=1
            action=int(np.where(mask,actual['q'],-np.inf).argmax())
            need(action==winner,'actual original first-legal action matches frozen target')
            for u in np.flatnonzero(mask).astype(int).tolist():
                if u==winner:continue
                gap=fr(actual['q'][winner])-fr(actual['q'][u])
                if winner not in EDITABLE and u not in EDITABLE:
                    passed=gap>0 if u<winner else gap>=0;counts['actual_fixed_terminal_comparisons']+=1
                else:
                    margin=TARGET if j in target_changed else STRICT if u<winner else 0
                    passed=gap>=margin+NUMERICAL;counts['actual_editable_margin_checks']+=1
                need(passed,'actual semantic and numerical margin')
        except BaseException:
            save(out,'FAILING_ROW.json',{'domain':domain,'world':tag,'state':i,'row':j,'winner':winner,
                'actual':actual,'captured_hidden':h,'baseline':baseline,'counts':counts.copy()})
            raise
        counts['old_rows_checked' if domain==0 else 'new_rows_checked']+=1
        return actual,action,np.r_[h,np.float64(1)]

    def record_world(domain,tag,positions,values):
        actuals,actions,hidden=zip(*values)
        pin=save_arrays(out,('old161/' if domain==0 else 'fresh128/')+tag+'.npz',
            q=np.asarray([x['q'] for x in actuals]),belief=np.asarray([x['belief'] for x in actuals]),
            logit=np.asarray([x['logit'] for x in actuals]),mass=np.asarray([x['mass'] for x in actuals]),
            bank=np.asarray([x['bank'] for x in actuals]),hidden49=np.asarray(hidden),
            actions=np.asarray(actions,np.uint8),combined_rows=np.asarray(positions,np.int32),
            local_states=data['local_states'][positions])
        reports.append({'domain':domain,'world':tag,'protected_rows':len(positions),'actual':pin})
        counts['worlds_completed']+=1
        save(out,'progress/'+str(domain)+'_'+tag+'.json',{'world':tag,'counts':counts.copy()})

    index=old.obj('SANITIZED_WORLD_INDEX.json')
    need(index['world_count']==len(index['worlds'])==161 and index['states']==71433,'same complete old index')
    for wi,item in enumerate(index['worlds']):
        tag=item['key'];world=old.obj('inputs/worlds/'+tag+'/WORLD.private.json.gz')
        need(len(world['states'])==len(world['masks'])==item['states'] and world['root']==item['root'],'old graph extent')
        need(sha(canonical({k:world[k] for k in ('public','states','masks','root','raw_laws')}))==item['state_mask_law_identity'],'exact old state/law identity')
        baseline=old.arrays('output/candidate_04/replay/'+tag+'.npz')
        migration=old.arrays('output/migration/'+tag+'.npz')
        positions=np.flatnonzero((data['domain']==0)&(data['world_indices']==wi)).astype(int).tolist()
        need(positions and len(set(data['local_states'][positions].tolist()))==len(positions),'old unique protected rows')
        target={int(data['local_states'][j]):int(data['desired_actions'][j]) for j in positions}
        check_closed(world,target,counts);values=[]
        for j in positions:
            i=int(data['local_states'][j]);need(int(data['global_ids'][j])==item['offset']+i,'old global identity')
            oldaction=int(baseline['actions'][i])
            if tag=='iid_45' and i==23:need(oldaction==2 and target[i]==1,'single old target READ to WAIT')
            else:need(target[i]==oldaction,'all other old target labels unchanged')
            ref={'q':baseline['q'][i],'belief':baseline['belief'][i],'logit':baseline['logit'][i],
                 'hidden49':migration['target_hidden49'][i],'mass':migration['mass'][i],'bank':migration['bank'][i]}
            values.append(check_row(0,tag,world,i,j,ref))
        record_world(0,tag,positions,values)
    need(counts['old_rows_checked']==1387,'all old rows exactly once')
    cap_by_world={w['world']:w for w in capfreeze['worlds']}
    need(len(cap_by_world)==len(capfreeze['worlds'])==128 and len(selector['worlds'])==128,'complete new world binding')
    fresh_offset=0
    for wi,item in enumerate(selector['worlds']):
        tag=item['world'];archive=item['world_archive']
        need(fresh_pins[archive['path']]==archive,'original fresh archive pin')
        world,old_forward=prior_capture.world_arrays(fresh.raw(archive['path']),item)
        cap_pin=cap_by_world[tag]['capture']
        cap=arrays(stable_read(Path(p['capture_output_root'])/cap_pin['path'],cap_pin,'real baseline854 capture '+tag))
        positions=np.flatnonzero((data['domain']==1)&(data['world_indices']==wi)).astype(int).tolist()
        ids=[int(data['local_states'][j]) for j in positions]
        need(ids==item['union_closure']==cap['local_states'].tolist() and
             len(positions)==cap_by_world[tag]['rows'],'same complete new protected subset')
        need(ids==sorted(set(item['separate_fixed_law_closures']['independent'])|
                         set(item['separate_fixed_law_closures']['learned'])),'two original fixed-law closures')
        target={int(row['state']):int(row['action']) for row in item['required_rows']}
        need(list(target)==ids and world['root'] in target,'exact predeclared new target')
        check_closed(world,target,counts);values=[]
        for local,j in enumerate(positions):
            i=ids[local]
            need(int(data['global_ids'][j])==fresh_offset+i and int(data['desired_actions'][j])==target[i]
                 and int(cap['desired_actions'][local])==target[i],'complete new row and target identity')
            need(eq(cap['BP4_q'][local],old_forward['matched_bp4_f32__q'][i]) and
                 eq(cap['belief'][local],old_forward['matched_bp4_f32__belief'][i]) and
                 eq(cap['logit'][local],old_forward['matched_bp4_f32__logit'][i]) and
                 eq(cap['mass'][local],old_forward['common_mass'][i]) and
                 eq(cap['bank'][local],old_forward['common_bank'][i]),'baseline capture matches original saved fields')
            need(np.array_equal(cap['masks'][local],old_forward['legal_masks'][i]),'new baseline masks')
            ref={'q':cap['BP4_q'][local],'belief':cap['belief'][local],'logit':cap['logit'][local],
                 'hidden49':cap['hidden49'][local],'mass':cap['mass'][local],'bank':cap['bank'][local]}
            values.append(check_row(1,tag,world,i,j,ref))
        record_world(1,tag,positions,values);fresh_offset+=item['states']
    need(fresh_offset==56392 and len(seen)==2241 and seen==set(range(2241)),'complete distinct cohort rows')
    need(counts['new_Actor_calls_started']==counts['new_Actor_calls_completed']==counts['observed_head_tanh_calls']==2241,'exact Actor budget')
    need(counts['old_rows_checked']==1387 and counts['new_rows_checked']==854 and counts['worlds_completed']==289,'full protected scope')
    need(counts['actual_editable_margin_checks']==5632 and counts['actual_fixed_terminal_comparisons']==1794,'all actual legal margin gates')
    need(counts['body_H_checks']==2241 and counts['fixed_output_field_checks']==11205,'all fixed fields and H checked')
    need({(r['domain'],r['world']) for r in reports}=={(r['domain'],r['world']) for r in expected_roots['worlds']},'exact inherited root world set')
    need(all(eq(actor.network[k],net[k]) for k in net) and
         sha(canonical({k:v for k,v in model.items() if k!='network'}))==physical,'model unchanged during audit')
    need(canonical(observe(np,scipy,guard))==canonical(expected),'original numeric profile after full closed audit')
    counts['input_final_rechecks']=recheck_inputs()
    save(out,'NUMERIC_PROFILE_AFTER.json',observe(np,scipy,guard))
    values_ref=save(out,'INHERITED_ROOT_VALUES.json',{'worlds':expected_roots['worlds'],
        'source_manifest_sha256':sha(decl(p,payload,'expected_roots')),'new_value_DP':0,
        'argument':'Each root is in its frozen set, every chosen positive successor remains in it, and the original Actor matches every prescribed action. For each original fixed law, path rewards and transitions therefore equal the already evaluated target policy.',
        'arbitrary_switching_law_payoff_claim':False,'off_closure_value_claim':False})
    save(out,'WORLD_REPORTS.json',{'worlds':reports})
    return {'status':'COMPLETE_ORIGINAL_ACTOR_CLOSED2241','candidate_sha256':csha,
        'all_original_Actor_protected_actions_match':True,'all_actual_semantic_and_numerical_margins_pass':True,
        'all_body_hidden_B_terminal_physics_words_match':True,'all_root_sets_closed_under_each_fixed_law':True,
        'all289_fixed_law_roots_inherit_frozen_values':True,'all289_target_roots_meet_original_P_R_floor':True,
        'inherited_root_values':values_ref,'original_Actor_AST_sha256':ast_sha,'counts':counts.copy(),
        'continuous_or_discrete_optimality_proved':False,'offline_policy_realization_qualified':True,
        'generalization_claim':False,'production_deployment':False,'live_model_mutated':False,
        'scope':'Original Actor on all2241 closed rows only. Previously computed289 fixed-law target values inherited by a checked closed-policy argument; zero new value DP and no off-closure value guarantee.'}
