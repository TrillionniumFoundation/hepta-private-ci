"""Full original Actor verification and exact all-state finite-model values."""
from fractions import Fraction as F
import numpy as np
from evidence_io import LAWS,save,save_arrays,store_values,exact,sha,canonical
from fixed_value_core import evaluate

def word_equal(a,b):
    a=np.asarray(a,dtype=np.float64);b=np.asarray(b,dtype=np.float64)
    return a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all() and a.tobytes()==b.tobytes()

def baseline_hidden(worlds,Actor,model,out,cost,budget):
    actor=Actor(model);H=[];records=[]
    for w in worlds:
        for i,state in enumerate(w['states']):
            if i%64==0:budget()
            p=actor.predict(w['public'],state);cost['baseline_actor_calls']+=1
            for a,b in [(p['q'],w['robust_q'][i]),([p['belief']],[w['robust_belief'][i]]),([p['logit']],[w['robust_logit'][i]]),
                        (p['mass'],w['mass'][i]),(p['bank'],w['bank'][i])]:
                if not word_equal(a,b):raise ValueError('full initial robust original Actor cache identity: '+w['key']+':'+str(i))
            mass,bank,pub=actor.represent(w['public'],state);cost['direct_representation_calls']+=1
            if not word_equal(mass,w['mass'][i]) or not word_equal(bank,w['bank'][i]):raise ValueError('fixed representation identity')
            h=np.tanh(actor.network['w1'] @ np.r_[pub,mass,bank]+actor.network['b1'])
            cost['hidden_extractions']+=1
            if h.shape!=(48,) or not np.isfinite(h).all() or np.any(np.abs(h)>1):raise ValueError('actual original bounded hidden')
            H.append(np.r_[h,1.])
        records.append({'world':w['key'],'states':w['n'],'offset':w['offset'],
            'state_mask_law_identity':sha(canonical({k:w[k] for k in ('public','states','masks','root','raw_laws')})),
            'teacher_names':w['teacher_names'],'root_floors':{l:exact(w['floor'][l]) for l in LAWS},
            'old_parent_fp64_f32_action_equivalence':w.get('old_parent_actions_fp64_equal_f32'),
            'old_parent_value_provenance':'Originally saved FP64 policy values; same F32 actions and complete exact Bellman substitution establish F32 policy values' if w['stratum']=='old33' else 'Saved prospective F32-policy exact values'})
    H=np.asarray(H,np.float64)
    if H.shape!=(71433,49) or cost['baseline_actor_calls']!=71433 or cost['direct_representation_calls']!=71433:raise ValueError('full baseline scope')
    save_arrays(out/'FIXED_HIDDEN49.private.npz',hidden49=H)
    save(out/'BASELINE_VERIFICATION.private.json',{'worlds':records,'cost':cost.copy(),
        'all_initial_robust_prediction_words_identical':True,'parent_values_bound_to_saved_parent_f32_actions':True,
        'no_new_baseline_value_DP':True})
    return H

def delta_summary(v,b,root):
    ds=[x-y for x,y in zip(v,b)]
    return {'negative_states':sum(d<0 for d in ds),'positive_states':sum(d>0 for d in ds),
        'minimum_delta':exact(min(ds)),'root_delta':exact(ds[root])}

def replay_candidate(worlds,Actor,model,out,cost,limits,budget):
    actor=Actor(model);actions={};world_q={};reports=[];passed=True
    stats={s:{l:{'root_below_floor':0,'root_below_parent':0,'root_below_initial_robust':0,
        'states_below_parent':0,'states_below_initial_robust':0,'worlds':0,'root_delta_parent_sum':F(0),
        'root_delta_robust_sum':F(0)} for l in LAWS} for s in ('new128','old33')}
    for w in worlds:
        q=[];belief=[];logit=[]
        for i,state in enumerate(w['states']):
            if i%64==0:budget()
            p=actor.predict(w['public'],state);cost['candidate_actor_calls']+=1
            if cost['candidate_actor_calls']>limits['candidate_actor_calls']:raise ValueError('candidate Actor cap')
            if not word_equal(p['mass'],w['mass'][i]) or not word_equal(p['bank'],w['bank'][i]):raise ValueError('candidate physical representation changed')
            q.append(p['q']);belief.append(p['belief']);logit.append(p['logit'])
        q=np.asarray(q,np.float64);belief=np.asarray(belief,np.float64);logit=np.asarray(logit,np.float64)
        if q.shape!=(w['n'],6) or belief.shape!=(w['n'],) or not all(np.isfinite(x).all() for x in (q,belief,logit)):raise ValueError('finite complete prediction')
        if not np.all(q[:,0]==0) or not np.all((belief>=0)&(belief<=1)):raise ValueError('original terminal score domain')
        a=np.where(w['mask'],q,-np.inf).argmax(1).astype(int).tolist();actions[w['key']]=a;world_q[w['key']]=q
        save_arrays(out/(w['key']+'.npz'),q=q,belief=belief,logit=logit,actions=np.asarray(a,np.uint8))
        values={};perlaw={}
        for l in LAWS:
            v=evaluate(w['laws'][l],a,cost,limits['value_passes'],limits['value_updates']);values[l]=v
            d=v[w['root']]-w['floor'][l];passed &= d>=0
            summaries={name:delta_summary(v,b,w['root']) for name,b in w['values'][l].items()}
            perlaw[l]={'root_floor_delta':exact(d),'root_value':exact(v[w['root']]),'baselines':summaries}
            s=stats[w['stratum']][l];s['root_below_floor']+=d<0;s['worlds']+=1
            for base,k in [('parent','parent'),('robust_f32','initial_robust')]:
                s['root_below_'+k]+=summaries[base]['root_delta']['exact']<0
                s['states_below_'+k]+=summaries[base]['negative_states']
            s['root_delta_parent_sum']+=summaries['parent']['root_delta']['exact']
            s['root_delta_robust_sum']+=summaries['robust_f32']['root_delta']['exact']
        store_values(out/(w['key']+'.values.private.json.gz'),values)
        reports.append({'world':w['key'],'stratum':w['stratum'],'states':w['n'],'laws':perlaw,
            'action_changes_from_initial_robust':sum(x!=y for x,y in zip(a,w['actions']['robust_f32']))})
    for bylaw in stats.values():
        for s in bylaw.values():
            s['mean_root_delta_parent']=exact(s.pop('root_delta_parent_sum')/s['worlds'])
            s['mean_root_delta_initial_robust']=exact(s.pop('root_delta_robust_sum')/s['worlds'])
    result={'all_161_by_2_root_floors_pass':bool(passed),'strata':stats,'worlds':reports,
        'old33_nonroot_regressions_are_reported_not_suppressed':True}
    save(out/'FULL_REPLAY_RESULT.json',result)
    return actions,world_q,result
