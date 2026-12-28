"""Substitute previously saved exact root values; no transition/value DP."""
from fractions import Fraction as F
import json
from io2241 import need,sha,canonical
LAWS=('independent','learned')
def value(x):
    if isinstance(x,list):return F(int(x[0],16),int(x[1],16))
    if 'exact' in x:return value(x['exact'])
    return F(int(x['numerator']),int(x['denominator']))
def build(raws):
    old,selector,agg,viability=(json.loads(raws[k]) for k in ('old_full161_target_result','selector','fresh_world_aggregates','viability_result'))
    need(len(old['worlds'])==161 and len(selector['worlds'])==128 and len(agg)==128,'complete source extents')
    need(all(old[k] for k in ('all_protected_actions_equal_pi_star','all_roots_equal_predeclared_pi_star_values',
         'all161_two_law_roots_not_worse_than_BP4','all_original_parent_R_floors_pass')),'qualified old root source')
    by_agg={r['split']+'_'+str(r['index']).zfill(2):r for r in agg}
    modes={r['world']:r for r in viability['mode_records'] if r['mode']=='SQ'}
    evals={r['evaluation_id']:r for r in viability['evaluations']}
    need(len(by_agg)==128 and len(modes)==17,'unique fixed source policies')
    worlds=[]
    for row in old['worlds']:
        laws={}
        for law in LAWS:
            r=row['laws'][law];v=value(r['root_value']);b=value(r['BP4_root_value']);floor=v-value(r['original_floor_delta'])
            need(v>=b and v>=floor and r['matches_exact_expected_root'],'saved old roots already qualified')
            laws[law]={'target_root_value':v,'BP4_root_value':b,'original_P_R_floor':floor,'target_minus_BP4':v-b,'target_minus_floor':v-floor}
        worlds.append({'domain':0,'world':row['world'],'source_policy':'old_pi_star','laws':laws})
    for item in selector['worlds']:
        tag=item['world'];a=by_agg[tag]
        need(a['signature_sha256']==item['signature_sha256'] and a['states']==item['states'] and a['root']==item['root'],'same fresh world')
        source=item['source_policy'];evaluation=None
        if source=='SQ':
            m=modes[tag];need(m['policy_file']['sha256']==item['policy_file']['sha256'] and m['union_closure']==item['union_closure'],'same frozen SQ')
            evaluation=evals[m['evaluation_id']]
        else:need(source=='BP4' and tag not in modes,'fixed other111 BP4')
        laws={}
        for law in LAWS:
            b=value(a['arms']['matched_bp4_f32']['laws'][law]['root_value_exact'])
            floor=max(value(a['arms'][n]['laws'][law]['root_value_exact']) for n in ('parent','robust_f32'))
            need(floor==value(a['fixed_endpoint_root_floors']['matched_bp4_f32'][law]['floor_exact']),'saved exact floor')
            if evaluation is None:v=b
            else:
                e=evaluation['laws'][law];v=value(e['root_value'])
                need(e['root_and_union_closure_envelope_pass'] and value(e['root_L'])==floor and
                     value(e['root_minus_original_BP4'])==v-b,'qualified existing SQ value')
            need(v>=b and v>=floor,'target fixed-law root guarantees')
            laws[law]={'target_root_value':v,'BP4_root_value':b,'original_P_R_floor':floor,'target_minus_BP4':v-b,'target_minus_floor':v-floor}
        worlds.append({'domain':1,'world':tag,'source_policy':source,'policy_sha256':item['policy_file']['sha256'],'laws':laws})
    summary={}
    for law in LAWS:
        ds=[r['laws'][law]['target_minus_BP4'] for r in worlds]
        summary[law]={'better':sum(x>0 for x in ds),'equal':sum(x==0 for x in ds),'worse':sum(x<0 for x in ds),
            'sum_delta':sum(ds,F(0)),'mean_delta':sum(ds,F(0))/289,'min_delta':min(ds),'max_delta':max(ds)}
    need(len(worlds)==len({(r['domain'],r['world']) for r in worlds})==289,'complete unique world mapping')
    return {'schema':'hepta.closed2241-previously-evaluated-root-targets.v1','sources':{k:{'bytes':len(v),'sha256':sha(v)} for k,v in raws.items()},
        'worlds':worlds,'summary':summary,'all_target_roots_meet_original_floor':True,'all_target_roots_not_worse_BP4':True,
        'saved_root_pairs_read':578,'new_Actor':0,'new_value_DP':0,'new_optimization':0,'new_policy_selection':0,
        'scope':'Previously evaluated fixed labels only. Numerical values are inherited only after all original-Actor closed-set checks pass. Two laws remain paired, all289 worlds exposed.'}
