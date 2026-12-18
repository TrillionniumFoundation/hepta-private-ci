"""Freeze complete F32 endpoint, then separate actual region and inner diagnostics."""
import copy,traceback
from fractions import Fraction as F
import numpy as np
from evidence_io import save,save_bytes,sha,canonical,exact
from tensor_io import encode_f32,from_safetensors,physical_template

SM=F(1,2**14);DM=F(1,2**15)
def head(model):
    a=np.c_[np.asarray(model['network']['w2'],np.float64),np.asarray(model['network']['b2'],np.float64)].reshape(-1)
    if a.shape!=(196,) or not np.isfinite(a).all():raise ValueError('complete finite head')
    return a

def region(theta,R,payload):
    t=np.asarray(theta,np.float64).reshape(-1);r=np.asarray(R,np.float64).reshape(-1)
    if t.shape!=(196,) or r.shape!=(196,) or not np.isfinite(t).all() or not np.isfinite(r).all():raise ValueError('region dimensions')
    delta=[F(float(x))-F(float(y)) for x,y in zip(t,r)]
    squared=sum((x*x for x in delta),F(0));trust=[]
    for group in payload['choices']:
        h=payload['hidden'][int(group['members'][0])]
        trust.append(abs(sum((F(float(x))*y for x,y in zip(h,delta[147:])),F(0))))
    bound=max(trust) if trust else F(0)
    return {'squared_norm_from_R':exact(squared),'objective_half_squared_norm_from_R':exact(squared/2),
        'head_l2_from_R':float(squared)**.5,'maximum_selected_group_belief_trust':exact(bound),
        'groups':len(trust),'radius_squared':exact(F(16)),'trust_radius':exact(F(1)),
        'pass':bool(squared<=16 and bound<=1),'scope':'exact stored-word inequalities on this round selected alias groups'}

def freeze(out,carrier,theta,payload,cost):
    t=np.asarray(theta,np.float64)
    if t.shape!=(4,49) or not np.isfinite(t).all():raise ValueError('finite fixed 2048 endpoint')
    continuous=copy.deepcopy(carrier);continuous['network']['w2']=t[:,:48].tolist();continuous['network']['b2']=t[:,48].tolist()
    raw,mapping=encode_f32(continuous);cost['candidate_F32_roundings']+=1
    pin=save_bytes(out/'CANDIDATE_FROZEN.safetensors',raw)
    model=from_safetensors(carrier,out/'CANDIDATE_FROZEN.safetensors',pin['sha256'])
    for k in ('w1','b1'):
        if np.asarray(model['network'][k],np.float64).tobytes()!=np.asarray(carrier['network'][k],np.float64).tobytes():raise ValueError('fixed robust body changed')
    if canonical(physical_template(model))!=canonical(physical_template(carrier)):raise ValueError('physical template changed')
    rounded=head(model);errors=[abs(F(float(a))-F(float(b))) for a,b in zip(rounded,t.reshape(-1))]
    frozen={**pin,'path':'CANDIDATE_FROZEN.safetensors','tensors':4,'words':4324,'mapping':mapping,
        'physical_template_sha256':sha(canonical(physical_template(model))),
        'maximum_actual_rounding_error':exact(max(errors)),'storage_F32_arithmetic_original_F64':True,
        'candidate_Actor_calls_before_this_freeze':0,'total_previous_candidate_Actor_calls':cost['candidate_actor_calls']}
    save(out/'CANDIDATE_FREEZE.json',frozen)
    continuous_region=region(t.reshape(-1),head(carrier),payload);rounded_region=region(rounded,head(carrier),payload)
    save(out/'CONTINUOUS_REGION_EXACT.json',continuous_region);save(out/'ROUNDED_REGION_EXACT.json',rounded_region)
    return model,frozen,continuous_region,rounded_region

def compiler_diagnostic(out,carrier,theta,model,payload,cost):
    if not (out/'CANDIDATE_FREEZE.json').exists():raise ValueError('freeze before compiler diagnosis')
    try:
        from joint_curvature_compiler import compile_problem,save_problem,exact_check
        d=out/'inner_compiler_diagnostic';d.mkdir(exist_ok=False)
        r=head(carrier);problem=compile_problem(payload['hidden'],payload['masks'],payload['choices'],r,r,
            expected_states=len(payload['ids']),expected_groups=len(payload['choices']))
        if len(problem['rows'])!=payload['comparison_constraints']:raise ValueError('comparison identity')
        save_problem(d,problem)
        continuous=exact_check(problem,np.asarray(theta,np.float64).reshape(-1))
        rounded=dict(problem);rounded['rows']=[{**row,'margin':str(DM),'k_exact':str(F(row['k_exact'])+SM-DM)} for row in problem['rows']]
        rounded['k']=problem['k']+float(SM-DM)
        final=exact_check(rounded,head(model));save(d/'CONTINUOUS_PRIMAL_EXACT.json',continuous);save(d/'ROUNDED_PRIMAL_EXACT.json',final)
        cost['postfreeze_inner_problem_diagnostics']=cost.get('postfreeze_inner_problem_diagnostics',0)+1
        result={'status':'completed','continuous_inner_primal_pass':continuous['primal_pass'],
            'rounded_inner_primal_pass':final['primal_pass'],'solver_calls':0,
            'diagnostic_only_not_primary_training_or_acceptance_gate':True,
            'wider_actual_nonlinear_domain_not_claimed_identical_to_QCQP':True}
    except BaseException as e:
        result={'status':'diagnostic_failed','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),
            'diagnostic_only_not_primary_training_or_acceptance_gate':True,'raw_candidate_quality_still_required':True}
    save(out/'INNER_DIAGNOSTIC_RESULT.json',result);return result
