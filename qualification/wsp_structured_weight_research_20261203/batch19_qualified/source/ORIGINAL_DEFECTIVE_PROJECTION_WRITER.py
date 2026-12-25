"""All twelve pre-fixed projections on all sixteen previously seen worlds.

Reuses the exact original data reader and policy_value function unchanged.
No fitting, new hidden forwards, new oracle solves, entropy or selection.
"""
import time
STARTED = time.monotonic()
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import sys
import types

ARMS = tuple(t+'__'+s for t in ('FULL_RAW','FIXED_B_RAW','FIXED_B_CALIBRATED')
             for s in ('DIRECT_KKT','PGD_FIXED'))
VARIANTS = ('COMMON_ONLY','CONTRAST_ONLY')
IDS = tuple(a+'___'+v for a in ARMS for v in VARIANTS)
GROUPS = {'TRAIN_SEEN':tuple(d+'_'+f'{i:03}' for d in ('IID','OOD') for i in range(6)),
          'DEV_SEEN':tuple(d+'_'+f'{i:03}' for d in ('IID','OOD') for i in (6,7)),
          'IID_SEEN':tuple('IID_'+f'{i:03}' for i in range(8)),
          'OOD_SEEN':tuple('OOD_'+f'{i:03}' for i in range(8))}
GROUPS['ALL16_SEEN'] = GROUPS['IID_SEEN']+GROUPS['OOD_SEEN']


def need(ok,message):
    if not ok: raise ValueError(message)


def file_pin(path):
    raw=Path(path).read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def read(spec):
    need(file_pin(spec['path'])==spec,'whole pinned file: '+spec['path'])
    return Path(spec['path']).read_bytes()


def module(spec,name):
    raw=read(spec)
    obj=types.ModuleType(name);obj.__file__=spec['path']
    exec(compile(raw,obj.__file__,'exec'),obj.__dict__)
    return obj


def costs():
    r=resource.getrusage(resource.RUSAGE_SELF)
    return {'whole_child_CPU_seconds':r.ru_utime+r.ru_stime,
            'child_entry_wall_seconds':time.monotonic()-STARTED,'maxrss_KiB':r.ru_maxrss}


def admit_previous(p,C):
    b=p['construction_binding']
    cp=json.loads(read(b['protocol'])); cr=json.loads(read(b['result'])); cc=json.loads(read(b['complete_cost']))
    need(cp['status']=='FROZEN_APPROVED_CONSTRUCTION_ONLY' and cp['scientific_execution_approved'] is True and
         cr['status']=='COMPLETE_TWELVE_FIXED_PROJECTED_MODELS_NO_QUALITY_EVALUATION' and
         cc['status']=='COMPLETE_WITHIN_BUDGET' and cc['error'] is None and cc['result']==b['result'] and
         cr['protocol_sha256']==cc['protocol_sha256']==b['protocol']['sha256'] and
         cc['CPU_seconds']<=5 and cc['wall_seconds']<=15 and cr['work']==cc['work'],
         'completed unique twelve-model construction')
    need(tuple(r['arm']+'___'+r['variant'] for r in cr['candidates'])==IDS and
         cr['fixed_before_quality_design']['sha256']=='0ef8c3696e66d5fb5864a60bbebb1afe9c205fc6a0c51d9dada2492e36ea95c9',
         'all prescribed variants, immutable pre-quality design')
    for spec in cr['artifacts'].values():read(spec)
    b=p['previous_validation_binding']
    vp=json.loads(read(b['protocol']));vr=json.loads(read(b['result']));vc=json.loads(read(b['complete_cost']))
    vo=json.loads(read(b['external_owner']))
    need(vr['status']==vc['status']=='COMPLETE_FIXED_SIX_ARM_SEEN16_VALIDATION' and vr['error'] is None and
         vo['status']=='COMPLETE_WITHIN_BUDGET' and vo['accepted_complete'] is True and
         all(v is True for v in vo['checks'].values()) and vo['result']==b['result'] and
         vo['complete_cost']==b['complete_cost'] and vc['result']==b['result'] and
         vr['protocol_sha256']==vc['protocol_sha256']==vo['protocol_sha256']==b['protocol']['sha256'],
         'full six already completed RN/DP validation')
    need(tuple(a['arm'] for a in vr['arms'])==ARMS and len(vr['artifacts'])==392 and
         vr['work']['actual_source49_readout_rows']==156384 and vr['work']['new_policy_DP']==96 and
         vr['work']['exact_policy_state_equations']==52128,'all fixed earlier validation extent')
    for spec in vr['artifacts'].values():read(spec)
    need(all(p[k]==vp[k] for k in ('input_root','original_manifest','original_model','exact_KEEP',
         'existing_oracle','source49_forward','source49_reader')),'same cce6 graph/words/numeric anchor')
    prior={a['arm']:a for a in vr['arms']}
    for r in cr['candidates']:
        need(r['original_endpoint']==prior[r['arm']]['model'] and r['quality_selected'] is False and
             r['stored_gate']['exact_original_ball_pass'] is True,'actual candidate ancestry and no filtering')
    return cr,vr


def load_covers(p,C,data,work):
    result=json.loads(read(p['stopping_cover_result']))
    need(result['status']=='COMPLETE_EXACT_NESTED_COVER_DIAGNOSTIC' and
         tuple(w['world'] for w in result['worlds'])==C.LABELS,'complete previous stopping relaxation')
    for world,row in zip(data['worlds'],result['worlds']):
        private=json.loads(gzip.decompress(read(row['vector_file'])))
        need(private['archive']==world['archive'] and private['model_sha256']==C.KEEP and
             private['states']==world['n'] and private['KEEP_actions']==world['KEEP_actions'] and
             private['terminal_winners']==world['tB'],'same frozen stop cover identity')
        winners=[]
        for s in range(world['n']):
            legal=[a for a in (1,2,3) if world['masks'][s][a]]
            winners.append(min(legal,key=lambda a:(-world['scores'][s][a],a)) if legal else None)
        need(winners==private['continuation_winners'],'original actual continuation winner')
        U=[C.unpacked(v) for v in private['restricted_oracle_values']]
        need(len(U)==world['n'] and U[world['root']]==C.unpacked(row['restricted_root_upper']),
             'all prior stopping-upper values')
        # Recheck the saved relaxation equations; no new max-value DP is performed.
        for s in range(world['n']):
            choices=[world['terminal'][s][world['tB'][s]]]
            if winners[s] is not None:
                choices.append(sum((pr*(U[t]-fee) for pr,t,fee in world['edges'][s][winners[s]-1]),F()))
            need(U[s]==max(choices) and world['KEEP_values'][s]<=U[s]<=world['UB'][s],
                 'exact original stopping-cover equation and nesting')
            work['stored_stopping_cover_equations']+=1
        world['stopping_U']=U;world['KEEP_continuation_winner']=winners


def summarize(rows,C):
    by={r['world']:r for r in rows};out={}
    for group,labels in GROUPS.items():
        rr=[by[w] for w in labels];g=[C.unpacked(r['root_gain']) for r in rr]
        out[group]={'worlds':list(labels),'world_count':len(labels),
            'mean_value':C.packed(sum((C.unpacked(r['root_value']) for r in rr),F())/len(rr)),
            'mean_gain':C.packed(sum(g,F())/len(rr)),
            'positive_roots':sum(v>0 for v in g),'zero_roots':sum(v==0 for v in g),'negative_roots':sum(v<0 for v in g),
            'minimum_root_gain':C.packed(min(g)),
            'negative_states':sum(r['negative_states'] for r in rr),'positive_states':sum(r['positive_states'] for r in rr),
            'equal_states':sum(r['equal_states'] for r in rr),'action_changes':sum(r['action_changes'] for r in rr),
            'continuation_winner_changes':sum(r['continuation_winner_changes'] for r in rr),
            'legal_pair_order_changes':sum(r['legal_pair_order_changes'] for r in rr),
            'minimum_state_gain':C.packed(min(C.unpacked(r['minimum_state_gain']) for r in rr)),
            'reference_transaction_accept_count':sum(r['reference_transaction_gate_pass'] for r in rr),
            'reference_transaction_mean_gain':C.packed(sum((v if r['reference_transaction_gate_pass'] else F() for r,v in zip(rr,g)),F())/len(rr)),
            'native_transactions':0}
    return out


def paired_interactions(out,arms,previous,data,C,work,artifacts,check):
    by={a['id']:a for a in arms};pp={a['arm']:a for a in previous['arms']};result=[]
    for aid in ARMS:
        check();rows=[]
        c={r['world']:r for r in by[aid+'___COMMON_ONLY']['worlds']}
        d={r['world']:r for r in by[aid+'___CONTRAST_ONLY']['worlds']}
        f={r['world']:r for r in pp[aid]['worlds']}
        for w in data['worlds']:
            label=w['world'];trip=[]
            for row in (f[label],c[label],d[label]):
                saved=json.loads(gzip.decompress(read(row['values_file'])))
                need(saved['world']==label and saved['archive']==w['archive'] and len(saved['values'])==w['n'],
                     'same complete graph for full/common/contrast/KEEP interaction')
                trip.append(saved)
            full,common,contrast=trip
            vv=[[C.unpacked(v) for v in r['values']] for r in trip]
            gg=[[C.unpacked(v) for v in r['gross']] for r in trip]
            ee=[[C.unpacked(v) for v in r['fees']] for r in trip]
            interaction=[a-b-c+k for a,b,c,k in zip(*vv,w['KEEP_values'])]
            root=w['root']
            gi=gg[0][root]-gg[1][root]-gg[2][root]+w['KEEP_root_gross']
            ei=ee[0][root]-ee[1][root]-ee[2][root]+w['KEEP_root_fees']
            need(interaction[root]==gi-ei,'root gross/fee factorial identity')
            diff=[s for s in range(w['n']) if full['actions'][s]!=common['actions'][s] or full['actions'][s]!=contrast['actions'][s]]
            record={'arm':aid,'world':label,'states':w['n'],'root':root,
                'root_interaction':C.packed(interaction[root]),'root_gross_interaction':C.packed(gi),'root_fee_interaction':C.packed(ei),
                'positive_states':sum(v>0 for v in interaction),'zero_states':sum(v==0 for v in interaction),
                'negative_states':sum(v<0 for v in interaction),'all_state_interactions':[C.packed(v) for v in interaction],
                'states_with_differing_component_actions':diff,
                'definition':'V_FULL - V_COMMON_ONLY - V_CONTRAST_ONLY + V_KEEP',
                'not_causal_share_or_additive_performance':True}
            path=out/'INTERACTIONS'/aid/(label+'.PRIVATE.json.gz');path.parent.mkdir(parents=True,exist_ok=True)
            spec=C.write_gzip(path,record);artifacts[aid+'_'+label+'_INTERACTION']=spec
            rows.append({k:v for k,v in record.items() if k not in ('all_state_interactions','states_with_differing_component_actions')}|{'full_file':spec})
            work['stored_full_policy_states_reused']+=w['n'];work['exact_factorial_state_combinations']+=w['n']
        summaries={}
        for group,labels in GROUPS.items():
            values=[C.unpacked(r['root_interaction']) for r in rows if r['world'] in labels]
            summaries[group]={'mean_root_interaction':C.packed(sum(values,F())/len(values)),
                              'positive':sum(v>0 for v in values),'zero':sum(v==0 for v in values),'negative':sum(v<0 for v in values)}
        result.append({'arm':aid,'worlds':rows,'groups':summaries})
    pairs=[]
    for teacher in C.TEACHERS:
        for variant in VARIANTS:
            left=teacher+'__DIRECT_KKT___'+variant;right=teacher+'__PGD_FIXED___'+variant
            ll={r['world']:C.unpacked(r['root_value']) for r in by[left]['worlds']}
            rr={r['world']:C.unpacked(r['root_value']) for r in by[right]['worlds']}
            diffs={w:ll[w]-rr[w] for w in C.LABELS}
            pairs.append({'left':left,'right':right,'per_world_difference':{w:C.packed(v) for w,v in diffs.items()},
                'groups':{g:{'mean_difference':C.packed(sum((diffs[w] for w in labels),F())/len(labels)),
                             'positive':sum(diffs[w]>0 for w in labels),'zero':sum(diffs[w]==0 for w in labels),
                             'negative':sum(diffs[w]<0 for w in labels)} for g,labels in GROUPS.items()}})
    return {'factorial_interactions':result,'same_teacher_component_direct_minus_PGD':pairs,
            'all_fixed_comparisons_reported':True,'model_selection':False}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();raw=Path(args.protocol).read_bytes();p=json.loads(raw)
    need(sys.flags.optimize==0 and p['review_status']=='APPROVED_FIXED_METHOD' and
         p['phase']=='VALIDATE_FIXED_TWELVE_PROJECTIONS','approved exact fixed phase')
    need(p['budgets']=={'complete_CPU_seconds':100,'complete_wall_seconds':150,
        'child_internal_CPU_seconds':90,'child_internal_wall_seconds':130,
        'child_CPU_soft':93,'child_CPU_hard':95,'child_wait_wall_seconds':140,'cleanup_wall_seconds':5},'fixed total budget')
    need(file_pin(__file__)==p['sources']['program'],'exact executed source')
    C=module(p['sources']['common'],'common');sys.modules['common']=C
    V=module(p['sources']['previous_validator'],'previous_six_validator_definitions')
    need(p['sources']['common']['sha256']=='250fb9dbe7782fe22db38c924f1b6277b04ed768c19c4ab85d31ae111159b1dd' and
         p['sources']['previous_validator']['sha256']=='d68d93fd791c95d5b58fd1aec851c70b0d6370232ff7308f58dab8a97a7b6f7e' and
         p['source49_reader']['sha256']=='96e48772b6d9577f46c7b210891091a66b8556b74e93d27bb372848d34fedfae',
         'unchanged exact helpers and original qualified source49 arithmetic')
    read(p['method_note']);out=Path(args.output);out.mkdir(exist_ok=False)
    work=C.empty_work();work.update({k:0 for k in ('fixed_models_checked','actual_source49_readout_rows','new_policy_DP',
        'exact_policy_state_equations','exact_G_C_state_equalities','policy_edge_terms','stored_stopping_cover_equations',
        'continuation_winner_state_checks','legal_continuation_pair_order_checks','conditional_stopping_upper_checks',
        'stored_full_policy_states_reused','exact_factorial_state_combinations','new_optimizer_steps','new_candidate_proposals')})
    rn_work={};artifacts={};arms=[];error=None;phase='INPUT_BINDING';status='FAILED_OR_INCOMPLETE'
    budget=C.Budget(90,130);check=budget.check;protocol_sha=hashlib.sha256(raw).hexdigest()
    try:
        construction,previous=admit_previous(p,C)
        data=C.load_original(p,work,check);load_covers(p,C,data,work)
        reader=module(p['source49_reader'],'original_integer_source49_reader')
        for w in data['worlds']:
            w['H_words']=[[C.word(v) for v in row] for row in w['H']]
            w['score_words']=[[C.word(v) for v in row] for row in w['scores']]
        artifacts['CLAIM']=C.write(out/'CLAIM.json',{'source':p['sources']['program'],'protocol_sha256':protocol_sha,
            'construction_binding':p['construction_binding'],'previous_validation_binding':p['previous_validation_binding'],
            'all_ids':list(IDS),'all_worlds':list(C.LABELS),'new_oracle_or_hidden':False,'seen_data_only':True})
        for candidate in construction['candidates']:
            check();aid=candidate['arm'];variant=candidate['variant'];cid=aid+'___'+variant;phase=cid
            arm_dir=out/cid;arm_dir.mkdir(exist_ok=False)
            modelraw=read(candidate['model']);q=C.heads(json.loads(modelraw))[:3]
            rebuilt,_,gate=C.emitted_model(data,q)
            need(rebuilt==modelraw and gate==candidate['stored_gate'] and gate['exact_original_ball_pass'],
                 'exact all-field candidate and original stored ball')
            work['fixed_models_checked']+=1;coeff=[[C.word(v) for v in row] for row in q];rows=[]
            for w in data['worlds']:
                check();dest=arm_dir/w['world'];dest.mkdir(exist_ok=False)
                actions=[];continuations=[];order_changes=[];qpath=dest/'Q3_WORDS.f64le';apath=dest/'ACTIONS.i64le'
                with qpath.open('xb') as qs,apath.open('xb') as ac:
                    for s in range(w['n']):
                        if not s%32:check()
                        outwords=[reader.full_row_score(coeff[j],w['H_words'][s],rn_work) for j in range(3)]
                        words=list(w['score_words'][s]);words[1:4]=outwords
                        mask=sum(1<<a for a in range(6) if w['masks'][s][a])
                        a=reader.first_index_argmax(words,mask);actions.append(a)
                        scores=[C.from_word(x) for x in words];legal=[a for a in (1,2,3) if w['masks'][s][a]]
                        continuations.append(min(legal,key=lambda a:(-scores[a],a)) if legal else None)
                        changed=[]
                        for i,a in enumerate(legal):
                            for b in legal[i+1:]:
                                old=(w['scores'][s][a]>w['scores'][s][b])-(w['scores'][s][a]<w['scores'][s][b])
                                new=(scores[a]>scores[b])-(scores[a]<scores[b])
                                if old!=new:changed.append([a,b,old,new])
                                work['legal_continuation_pair_order_checks']+=1
                        order_changes.append(changed);work['continuation_winner_state_checks']+=1
                        qs.write(struct.pack('<3Q',*outwords));ac.write(struct.pack('<q',a))
                        work['actual_source49_readout_rows']+=3
                need(qpath.stat().st_size==w['n']*24 and apath.stat().st_size==w['n']*8,'complete original-profile score/action arrays')
                artifacts[cid+'_'+w['world']+'_Q']=C.file_pin(qpath);artifacts[cid+'_'+w['world']+'_ACTIONS']=C.file_pin(apath)
                values,gross,fees=V.policy_value(w,actions,work,check)
                delta=[v-k for v,k in zip(values,w['KEEP_values'])];negative=[s for s,d in enumerate(delta) if d<0]
                changed_winners=[s for s,(a,b) in enumerate(zip(continuations,w['KEEP_continuation_winner'])) if a!=b]
                cover_applies=not changed_winners
                if cover_applies:
                    need(all(v<=u for v,u in zip(values,w['stopping_U'])),'actual policy in original stopping cover')
                    work['conditional_stopping_upper_checks']+=w['n']
                root=w['root']
                saved={'id':cid,'arm':aid,'variant':variant,'world':w['world'],'model':candidate['model'],'archive':w['archive'],
                    'Q_words':C.file_pin(qpath),'actions':actions,'values':[C.packed(v) for v in values],
                    'gross':[C.packed(v) for v in gross],'fees':[C.packed(v) for v in fees],
                    'deltas_from_KEEP':[C.packed(v) for v in delta],'continuation_winners':continuations,
                    'all_legal_pair_order_changes':order_changes,'continuation_winner_changed_state_ids':changed_winners}
                vspec=C.write_gzip(dest/'VALUES_PRIVATE.json.gz',saved);artifacts[cid+'_'+w['world']+'_VALUES']=vspec
                row={'world':w['world'],'states':w['n'],'root':root,'id':cid,
                    'root_value':C.packed(values[root]),'root_gain':C.packed(delta[root]),'KEEP_root_value':C.packed(w['KEEP_values'][root]),
                    'root_gross':C.packed(gross[root]),'root_fees':C.packed(fees[root]),
                    'root_gross_change':C.packed(gross[root]-w['KEEP_root_gross']),'root_fee_change':C.packed(fees[root]-w['KEEP_root_fees']),
                    'negative_states':len(negative),'positive_states':sum(d>0 for d in delta),'equal_states':sum(d==0 for d in delta),
                    'negative_state_ids':negative,'minimum_state_gain':C.packed(min(delta)),
                    'action_changes':sum(a!=b for a,b in zip(actions,w['KEEP_actions'])),
                    'continuation_winner_changes':len(changed_winners),'legal_pair_order_changes':sum(len(v) for v in order_changes),
                    'actual_first_index_continuation_winner_preserved':cover_applies,
                    'stopping_cover_bound_applied':cover_applies,'root_stopping_upper':C.packed(w['stopping_U'][root]),
                    'root_minus_stopping_upper':C.packed(values[root]-w['stopping_U'][root]),
                    'reference_transaction_gate_pass':delta[root]>0 and not negative,
                    'native_transaction_not_executed_in_this_phase':True,'values_file':vspec}
                rows.append(row);artifacts[cid+'_'+w['world']+'_RESULT']=C.write(dest/'WORLD_RESULT.json',row)
            arm={'id':cid,'arm':aid,'variant':variant,'model':candidate['model'],'construction_record':candidate,
                 'storage_gate':gate,'worlds':rows,'summaries':summarize(rows,C),'retained_without_selection':True}
            arms.append(arm);artifacts[cid+'_RESULT']=C.write(arm_dir/'ARM_RESULT.json',arm)
        phase='FULL_FACTORIAL_COMPARISON'
        comparisons=paired_interactions(out,arms,previous,data,C,work,artifacts,check)
        artifacts['PAIRED_COMPARISONS']=C.write(out/'PAIRED_COMPARISONS.json',comparisons)
        need(tuple(a['id'] for a in arms)==IDS and work['fixed_models_checked']==12 and
             work['actual_source49_readout_rows']==312768 and work['new_policy_DP']==192 and
             work['exact_policy_state_equations']==work['exact_G_C_state_equalities']==104256 and
             work['continuation_winner_state_checks']==104256 and work['stored_stopping_cover_equations']==8688 and
             work['stored_full_policy_states_reused']==work['exact_factorial_state_combinations']==52128,
             'all prescribed twelve-model comparison complete')
        need(rn_work['full_rows_completed']==312768 and
             rn_work['exact_mul_calls']==rn_work['exact_add_calls']==312768*49,'exact source49 arithmetic count')
        need(all(work[k]==0 for k in ('new_oracle_DP','new_backbone_forward','new_backbone_backpropagation',
             'new_worlds','entropy_draws','new_optimizer_steps','new_candidate_proposals')),'no additional scientific scope')
        check();status='COMPLETE_FIXED_TWELVE_PROJECTION_SEEN16_VALIDATION'
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'phase':phase,'all_prefixes_retained':True,'automatic_retry':False}
    result={'schema':'hepta.fixed-twelve-projection-seen16.v1','status':status,'error':error,
        'source':p['sources']['program'],'protocol_sha256':protocol_sha,'construction_binding':p['construction_binding'],
        'previous_validation_binding':p['previous_validation_binding'],'arms':arms,'artifacts':artifacts,'work':work,'RN_work':rn_work,
        'all_previously_seen':True,'selection':False,'new_entropy':0,'native_transactions':0,'production_authorized':False,
        'scope':'Complete fixed common/contrast RN head and exact stored-law value ablation. Unequal realized norm is reported; neither factorial interaction nor energy fraction is a causal share.'}
    rspec=C.write(out/'RESULT.json',result)
    C.write(out/'COMPLETE_COST.json',{'status':status,'source':p['sources']['program'],'protocol_sha256':protocol_sha,
        'result':rspec,'work':work,'RN_work':rn_work,**costs(),
        'scope':'Whole fixed child through RESULT; external owner includes complete hashes/retention/archive and child reaping.'})
    print(json.dumps({'status':status,'result':rspec,'error':error,'work':work}),flush=True)
    return 0 if status=='COMPLETE_FIXED_TWELVE_PROJECTION_SEEN16_VALIDATION' else 2


if __name__=='__main__':
    sys.exit(main())
