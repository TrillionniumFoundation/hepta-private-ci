"""Exact teacher advantages and finite candidate-owned reachability CEGAR."""
from fractions import Fraction as F
import hashlib
import numpy as np
from evidence_io import LAWS,action_value,exact

def reachable(law,actions,root,cost):
    if len(actions)!=law['n']:raise ValueError('complete action vector')
    seen=np.zeros(law['n'],bool);seen[root]=True
    cost['reachability_passes']=cost.get('reachability_passes',0)+1
    for i in range(root,law['n']):
        if not seen[i]:continue
        a=int(actions[i])
        if not law['masks'][i][a]:raise ValueError('illegal reachable action')
        if a in (0,4,5):continue
        for p,ch,_fee in law['edges'][i][a]:
            cost['reachability_edge_checks']=cost.get('reachability_edge_checks',0)+1
            if p>0:seen[ch]=True
    return seen

def counterexamples(worlds,actions,arm,cost):
    bad=[];reach_rows=[];law_counts={l:0 for l in LAWS};union_counts={l:0 for l in LAWS}
    for w in worlds:
        a=actions[w['key']];reach={l:reachable(w['laws'][l],a,w['root'],cost) for l in LAWS}
        union=reach[LAWS[0]]|reach[LAWS[1]]
        reach_rows.append({'world':w['key'],'per_law':{l:np.flatnonzero(reach[l]).tolist() for l in LAWS},'union':np.flatnonzero(union).tolist()})
        for i in map(int,np.flatnonzero(union)):
            adv={l:action_value(w['laws'][l],w['teachers'][arm][l],i,int(a[i]))-w['teachers'][arm][l][i] for l in LAWS}
            cost['teacher_current_action_law_checks']=cost.get('teacher_current_action_law_checks',0)+2
            for l in LAWS:
                union_counts[l]+=adv[l]<0;law_counts[l]+=bool(reach[l][i] and adv[l]<0)
            if any(v<0 for v in adv.values()):
                bad.append({'world':w['key'],'state':i,'global_state':w['offset']+i,'action':int(a[i]),
                    'reachable':{l:bool(reach[l][i]) for l in LAWS},'teacher_advantages':{l:exact(adv[l]) for l in LAWS}})
    return {'counterexamples':bad,'reachable':reach_rows,'negative_on_actual_law_reach':law_counts,
        'negative_on_union_reach':union_counts,'new_policy_value_evaluations':0}

def safe_at(w,i,arm,cost):
    rows=[];safe=[]
    for a in map(int,np.flatnonzero(w['mask'][i])):
        adv={l:action_value(w['laws'][l],w['teachers'][arm][l],i,a)-w['teachers'][arm][l][i] for l in LAWS}
        cost['safe_action_law_checks']=cost.get('safe_action_law_checks',0)+2
        if all(v>=0 for v in adv.values()):safe.append(a)
        rows.append({'action':a,'advantage':{l:exact(adv[l]) for l in LAWS}})
    return safe,rows

def compile_choices(worlds,H,selected,arm,cost,limits,previous):
    ids=sorted(selected)
    if len(ids)>limits['accumulated_states_per_arm']:return None,{'status':'accumulated_state_limit','states':len(ids)}
    lookup={w['offset']+i:(w,i) for w in worlds for i in range(w['n']) if w['offset']+i in selected}
    if set(lookup)!=selected:raise ValueError('selected frozen state identity')
    groups={};state_rows=[]
    for local,g in enumerate(ids):
        w,i=lookup[g];safe,advantages=safe_at(w,i,arm,cost)
        row={'global_state':g,'world':w['key'],'state':i,'safe':safe,'advantages':advantages}
        state_rows.append(row)
        if not safe:return None,{'status':'fixed_teacher_common_safe_empty','state':row,'scope':'sufficient state-action restriction only; no root infeasibility theorem'}
        key=H[g].tobytes()+w['mask'][i].tobytes()
        if key not in groups:groups[key]={'members':[],'global_members':[],'safe':set(safe),'q':w['robust_q'][i].copy(),'key_sha256':hashlib.sha256(key).hexdigest()}
        group=groups[key];group['members'].append(local);group['global_members'].append(g);group['safe']&=set(safe)
        if group['q'].tobytes()!=w['robust_q'][i].tobytes():raise ValueError('same hidden and mask but initial score bytes differ')
    choices=[];changed=[];comparisons=0;witness_map={}
    for group in groups.values():
        members=group['members'];safe=sorted(group['safe']);g=group['global_members'][0];w,i=lookup[g]
        if not safe:return None,{'status':'exact_hidden_mask_safe_intersection_empty','group':{'key_sha256':group['key_sha256'],
            'global_members':group['global_members'],'members':[row for row in state_rows if row['global_state'] in group['global_members']]},
            'scope':'impossible accumulated identical-score-input/mask restriction; a new root-feasible policy could avoid these states'}
        eligible=safe.copy()
        # q0=0 and q4+q5=0: STOP cannot strictly beat both terminal signs.
        if 0 in eligible and w['mask'][i][4] and w['mask'][i][5] and 4 not in safe and 5 not in safe:
            eligible.remove(0)
        if not eligible:return None,{'status':'positive_margin_terminal_zero_sum_obstruction',
            'group_key':group['key_sha256'],'global_members':group['global_members'],'safe':safe,
            'exact_upper_bound_on_common_score_margin':'0',
            'proof':'q0=0, q4+q5=0; q0-q4>=m and q0-q5>=m imply 0>=2m',
            'scope':'positive-margin inner problem only; a zero-logit first-legal STOP tie can be feasible'}
        witness=min(eligible,key=lambda a:(-float(group['q'][a]),a));key=group['key_sha256'];witness_map[key]=witness
        if key in previous and previous[key]!=witness:changed.append({'key':key,'from':previous[key],'to':witness})
        comparisons+=int(w['mask'][i].sum())-len(safe)
        choices.append({'group':len(choices),'members':members,'global_members':group['global_members'],
            'safe':safe,'witness':witness,'key_sha256':key})
    total=comparisons+2*len(choices)+1
    if len(choices)>limits['groups_per_problem'] or comparisons>limits['comparison_constraints'] or total>limits['total_constraints']:
        return None,{'status':'constraint_limit','groups':len(choices),'comparisons':comparisons,'total':total}
    masks=np.asarray([lookup[g][0]['mask'][lookup[g][1]] for g in ids],bool)
    payload={'ids':ids,'hidden':H[ids].copy(),'masks':masks,'choices':choices,'states':state_rows,
        'comparison_constraints':comparisons,'total_constraints':total,'witness_map':witness_map,'witness_changes':changed}
    return payload,{'status':'compiled_semantic_choices','states':len(ids),'groups':len(choices),'comparisons':comparisons,
        'total_constraints':total,'witness_changes':changed,'semantic_constraints_accumulate':True,'numerical_rows_nested':False}

def actual_margin(world_q,worlds,payload,minimum,cost):
    selected=set(payload['ids'])
    byglobal={w['offset']+i:(w,i) for w in worlds for i in range(w['n']) if w['offset']+i in selected}
    margins=[];unsafe_winners=[]
    for group in payload['choices']:
        safe=set(group['safe']);witness=group['witness']
        for g in group['global_members']:
            w,i=byglobal[g];q=world_q[w['key']][i];legal=np.flatnonzero(w['mask'][i]).astype(int).tolist()
            chosen=min(legal,key=lambda a:(-float(q[a]),a))
            if chosen not in safe:unsafe_winners.append(g)
            for u in legal:
                if u in safe:continue
                margins.append(F(float(q[witness]))-F(float(q[u])));cost['actual_margin_checks']=cost.get('actual_margin_checks',0)+1
    result={'minimum_exact':min(margins) if margins else None,'comparisons':len(margins),'unsafe_selected_states':unsafe_winners,
        'pass':bool(margins) and min(margins)>=minimum and not unsafe_winners}
    return result
