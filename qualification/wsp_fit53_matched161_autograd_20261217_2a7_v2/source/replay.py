"""Profile-migration gate and full original Actor quality; no candidate search."""
from fractions import Fraction as F
import numpy as np
from evidence_io import LAWS,save,save_arrays,store_values,exact,sha,canonical
from fixed_value_core import evaluate

TOL=2**-40
def word_equal(a,b):
    a=np.asarray(a,dtype=np.float64);b=np.asarray(b,dtype=np.float64)
    return a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all() and a.tobytes()==b.tobytes()

def update_difference(stats,name,actual,saved):
    a=np.asarray(actual,np.float64);b=np.asarray(saved,np.float64)
    if a.shape!=b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError('finite migration field shape '+name)
    d=np.abs(a-b);m=float(d.max()) if d.size else 0.
    bits=int(np.sum(a.view(np.uint64)!=b.view(np.uint64)))
    if m<TOL:ok=True
    elif m>TOL:ok=False
    else:
        aa=a.reshape(-1);bb=b.reshape(-1);dd=d.reshape(-1)
        ok=all(abs(F(float(aa[i]))-F(float(bb[i])))<=F(1,2**40) for i in np.flatnonzero(dd==TOL))
    s=stats.setdefault(name,{'words':0,'different_words':0,'maximum_float_absolute_difference':0.,'pass':True})
    s['words']+=a.size;s['different_words']+=bits;s['maximum_float_absolute_difference']=max(s['maximum_float_absolute_difference'],m)
    s['pass']=bool(s['pass'] and ok)
    return bool(ok)

def migration(worlds,Actor,models,H,out,cost,limits,budget):
    if H.shape!=(71433,49) or not np.isfinite(H).all() or np.any(np.abs(H)>1) or not np.all(H[:,-1]==1):raise ValueError('source H49 identity')
    actors={k:Actor(models[k]) for k in ('parent','robust_f32')};stats={};records=[];mismatches={'parent':0,'robust_f32':0}
    d=out/'migration';d.mkdir(exist_ok=False)
    for w in worlds:
        fields={'parent_q':[],'robust_q':[],'belief':[],'logit':[],'mass':[],'bank':[],'target_hidden49':[]}
        for i,state in enumerate(w['states']):
            if i%64==0:budget()
            predictions={}
            for name in ('parent','robust_f32'):
                if cost['baseline_actor_calls']>=limits['baseline_actor_calls']:raise ValueError('migration Actor cap')
                cost['baseline_actor_calls']+=1;p=actors[name].predict(w['public'],state);predictions[name]=p
                update_difference(stats,name+'_q',p['q'],w['parent_q' if name=='parent' else 'robust_q'][i])
                fields['parent_q' if name=='parent' else 'robust_q'].append(p['q'])
            p=predictions['robust_f32']
            for field,source in [('belief','robust_belief'),('logit','robust_logit'),('mass','mass'),('bank','bank')]:
                update_difference(stats,'robust_'+field,np.asarray(p[field]),np.asarray(w[source][i]))
                fields[field].append(p[field])
            if cost['direct_representation_calls']>=limits['direct_representation_calls']:raise ValueError('direct representation cap')
            cost['direct_representation_calls']+=1;mass,bank,pub=actors['robust_f32'].represent(w['public'],state)
            update_difference(stats,'direct_mass',mass,w['mass'][i]);update_difference(stats,'direct_bank',bank,w['bank'][i])
            h=np.r_[np.tanh(actors['robust_f32'].network['w1']@np.r_[pub,mass,bank]+actors['robust_f32'].network['b1']),1.]
            cost['hidden_extractions']+=1;update_difference(stats,'hidden49',h,H[w['offset']+i]);fields['target_hidden49'].append(h)
        f={k:np.asarray(v,np.float64) for k,v in fields.items()}
        for name,qname in [('parent','parent_q'),('robust_f32','robust_q')]:
            a=np.where(w['mask'],f[qname],-np.inf).argmax(1).astype(np.uint8)
            f[name+'_actions']=a;mismatches[name]+=int(np.sum(a!=np.asarray(w['actions'][name],np.uint8)))
        w['target_mass']=f['mass'];w['target_bank']=f['bank']
        pin=save_arrays(d/(w['key']+'.npz'),**f)
        records.append({'world':w['key'],'states':w['n'],'offset':w['offset'],'saved_fields':pin,
            'teacher_names':w['teacher_names'],'root_floors':{l:exact(w['floor'][l]) for l in LAWS},
            'parent_value_provenance':w['parent_value_provenance']})
    passed=not any(mismatches.values()) and all(r['pass'] for r in stats.values())
    if cost['baseline_actor_calls']!=142866 or cost['direct_representation_calls']!=71433:raise ValueError('complete migration scope')
    result={'pass':bool(passed),'field_statistics':stats,'absolute_tolerance_exact':exact(F(1,2**40)),
        'complete_policy_action_mismatches':mismatches,'worlds':records,'cost':cost.copy(),
        'train_H49':'original source-platform frozen stored H49, not recomputed target H49',
        'cached_P_R_values_verified_by_full_exact_Bellman_substitution':True,'new_baseline_value_DP':0,
        'same_numerical_platform_as_direct_source_experiment':False,
        'root_had_seen_latest_challenge_results_before_approving_migration_gate':True,
        'BP_design_author_and_training_inputs_remain_blinded_to_that_challenge':True}
    save(out/'MIGRATION_RESULT.json',result);return result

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
            if cost['candidate_actor_calls']>=limits['candidate_actor_calls']:raise ValueError('candidate Actor cap')
            cost['candidate_actor_calls']+=1;p=actor.predict(w['public'],state)
            if not word_equal(p['mass'],w['target_mass'][i]) or not word_equal(p['bank'],w['target_bank'][i]):raise ValueError('candidate physical representation changed')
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

