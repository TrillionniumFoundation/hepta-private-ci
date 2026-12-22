"""Reuse a published original-problem dual bound; no model or solver."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math

B=Path(__file__).resolve().parent
M=B.parent/'latest_main_165/sources/research'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(p):return json.loads(p.read_bytes())
a=load(B/'actual_v1/RESULT.json')
protocol=load(B/'PROTOCOL.json')
accepted=load(B/'producer_frozen_v2/actual_producer_v2/RESULT.json')
old=load(M/'wsp_b49_exact_active_repair_20261222_0b80/results/real/actual/RESULT.json')['analysis']
lower_raw=(M/'wsp_b49_saved_optimality_bound_20261222_0b80/completed/RESULT.json').read_bytes()
assert sha(lower_raw)=='90a497110ac79c74afcefba3480411831ad692f63b268256a29a591adc329ce7'
lower=json.loads(lower_raw)
inputs=old['prior_binding']['prepared']['files']
for own,theirs in [('PARENT','parent'),('H48','hidden'),('SYSTEM','system')]:
    assert all(protocol['inputs'][own][k]==inputs[theirs][k] for k in ('bytes','sha256'))
assert a['completed'] and a['robust']['all1977_original_rows_pass']
assert a['robust']['protected147_exact'] and a['robust']['original_radius_pass']
assert accepted['completed'] and accepted['robust_accepted']
assert lower['complete'] and lower['original_stored_gap_valid'] and lower['guarded_unique_optimum']
assert lower['multiplier_nonnegative_count']==lower['multiplier_strict_positive_count']==23
e=lower['exact']
dual=F(e['original_dual_lower_bound'])
assert dual==F(e['guarded_unique_minimum_objective'])-F(e['uniform_guard'])*F(e['nonnegative_multiplier_sum'])
objective=F(a['robust']['norm2_original_parent'])/2
gap=objective-dual
assert gap>=0
scale=10**12
square=2*gap*scale**2
n=math.isqrt(square.numerator//square.denominator)
if n*n*square.denominator<square.numerator:n+=1
distance=F(n,scale)
assert distance*distance>=2*gap
assert gap<F(1145055,10**12)
result={
    'schema':'root-b49-RN32-saved-original-dual-bound-v95','passed':True,
    'source_main':'165ac3ef22db5f4d60fed6b3eede3c0c153dc70e',
    'original_lower_bound_result_sha256':sha(lower_raw),
    'parent_H48_and_1977_row_system_identities_match':True,
    'accepted_RN32_body196_sha256':a['robust']['body']['sha256'],
    'stored_objective_exact':str(objective),'reused_original_dual_lower_bound':str(dual),
    'objective_gap_upper_bound_exact':str(gap),'objective_gap_display':float(gap),
    'outward_objective_gap_upper_bound':'0.000001145055',
    'distance_to_continuous_optimizer_upper_exact':str(distance),
    'distance_to_continuous_optimizer_display':float(distance),
    'also_bounds_objective_gap_to_best_feasible_RN32_point':True,
    'lower_bound_origin_scope':'Reuses main saved KKT/dual result and checks matching input identities and arithmetic. Does not reopen its full private active matrix or multipliers.',
    'feasible_domain':'Original1977 sufficient affine action-realization rows and original radius;49 mutable words,147 protected. RN32 family is a subset.',
    'all_program_argmax_equivalent_weights_or_NDU_optimum_claimed':False,
    'new_candidate_model_solver_gradient_PMF_calls':0,
}
path=B/'STORAGE32_OPTIMALITY_BOUND.json'
with path.open('x') as f:
    json.dump(result,f,sort_keys=True,indent=2)
    f.write('\n')
print(json.dumps({'passed':True,'gap':float(gap),'distance_upper':float(distance),
    'result_bytes':path.stat().st_size,'result_sha256':sha(path.read_bytes())}))
