"""One independent exact check of saved aggregate scalar relations only."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,time,resource
start=time.process_time();wall=time.monotonic()
ROOT=Path('/workspace/scratch/601614ff46a5/research_resume21')
BASE=ROOT/'b49_savedlambda_outer_execution_v1'
OUT=ROOT/'b49_savedlambda_outer_preparation_v1/ROOT_EXACT_OUTER_SCALAR_REVIEW.json'
assert not OUT.exists()
def read(path,digest):
    raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==digest
    return json.loads(raw)
def rat(x):return F(int(x['numerator']),int(x['denominator']))
def enc(q):return {'numerator':str(q.numerator),'denominator':str(q.denominator)}
r=read(BASE/'scientific/RESULT.json','bde586464bcd02a0383501c840c54b602488d36500c9a07c37577ba358b9a2a7')
s=read(BASE/'SUPERVISOR_RESULT.json','24084cda2e07a4cc5a64844c6c43e5e69d8d04e21f531da442584799d9460fb9')
old=read(ROOT/'protected_belief49_qp_continuation_preparation_v1/ROOT_EXACT_SAVED_DUAL_REVIEW.json','bb5cff5a84b67f8acb2bdbff2ddacf21dab6f2ca40bb12133f5868326af63070')
assert r['diagnostic_completed'] and r['input_pins_unchanged'] and not r['Python_denial_attempts']
assert s['child_exit_code']==0 and s['diagnostic_completed'] and not s['timed_out']
checked=[]
for item in s['outputs']:
    raw=(BASE/item['path']).read_bytes()
    assert len(raw)==item['bytes'] and hashlib.sha256(raw).hexdigest()==item['sha256']
    checked.append(item)
a=r['answer'];g=rat(a['reused_original_g']);radius=rat(a['reused_available_B49_radius_squared'])
assert g==rat(old['dual']) and radius==rat(old['available_B49_radius_squared'])
R=rat(a['weighted_original_reserve']);lam=rat(a['logit_row_lambda_sum'])
S=rat(a['candidate_uniform_L1_bound_S']);alpha=rat(a['saved_endpoint_edge_distance_alpha'])
assert R>=0 and lam>=0 and S<700 and 0<alpha<=F(1,2)
u=F(1,2**53);Ez=(97*u*S+97*F(1,2**1075))/(1-97*u)
d=F(1,2**47)+Ez/4
assert 0<d<alpha
K=d/((alpha-d)*(1-alpha+d))
assert Ez==rat(a['native_gamma97_head_error_bound']) and d==rat(a['native_terminal_probability_relaxation_d']) and K==rat(a['native_inverse_logit_relaxation_K'])
extra=[F(0),F(1,2**64),F(1,2**64)+F(1,65536),F(1,2**64)+F(1,65536)+K]
assert len(a['domains'])==4
rows=[]
for item,e in zip(a['domains'],extra):
    loss=R+e*lam;bound=g-loss;gap=2*bound-radius
    assert e==rat(item['common_extra']) and loss==rat(item['lambda_dot_RHS_relaxation'])
    assert bound==rat(item['dual_lower_bound']) and gap==rat(item['strict_radius_exclusion_gap']) and gap>0
    assert item['computed'] and item['stated_target_necessary_inclusion_established'] and item['stated_target_domain_excluded']
    rows.append({'name':item['name'],'exact_saved_scalar_relations_match':True,'strict_gap_positive':True,'gap_display':float(gap)})
assert not r['actual_FP_exclusion_admitted'] and not r['NumPy_Actor_exclusion_admitted']
result={'schema':'hepta.root.saved-outer-scalar-review.v1','passed':True,'result_sha256':'bde586464bcd02a0383501c840c54b602488d36500c9a07c37577ba358b9a2a7','saved_output_pins':checked,'same_previous_independent_g_and_radius':True,'scalar_equations':rows,'exact_clip_and_inverse_domain_conditions':True,'scope':'Independent saved aggregate relations and complete output bytes; does not re-sum original lambda/reserve terms, endpoints or B49 norm, and does not repeat original dual. Necessary-domain inclusion reviewed separately from full source.','original_lambda_H_endpoint_norm_solver_model_DP_candidate_calls':0,'CPU_seconds':time.process_time()-start,'wall_seconds':time.monotonic()-wall,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
with OUT.open('x') as f:f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'passed':True,'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds'],'root_review_bytes':OUT.stat().st_size,'root_review_sha256':hashlib.sha256(OUT.read_bytes()).hexdigest()}))
