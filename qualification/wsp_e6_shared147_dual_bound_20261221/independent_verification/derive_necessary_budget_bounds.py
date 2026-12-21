"""Recorded arithmetic for NECESSARY_BUDGET_LOWER_BOUNDS.json.

The same statements ran in a single Python heredoc after the independent
certificate checker. Output is exclusive; no search, model, or row reanalysis.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,time

r=Path('/workspace/scratch/4f65de059a71/pocket4_audit/shared147_exact_certificate_review')
p=Path('/workspace/scratch/4f65de059a71/neuron_audit/e6_dual_bound/execution_v1/EXACT_WEIGHTED_ROW_AND_SUPPORT.private.json')
raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='54f1f0d43acb2a260d5c4ca57fe074c4107e72e2a76cb0f66a511da3d301e26e'
v=json.loads(raw)
t=time.process_time()
g=F(v['d'])-F(v['center_dot']);n1=F(v['c_l1']);n2=F(v['c_norm_squared'])
bd=F(v['fixed_B_parent_distance_squared']);eta=F(v['eta'])
assert g>0 and n1>0 and n2>0
eta_min=g/n1;q2_min=g*g/n2;full2_min=bd+q2_min
out={
 'schema':'hepta.fixed-certificate-necessary-budget-bound.v1',
 'source_witness_sha256':hashlib.sha256(raw).hexdigest(),
 'status':'EXACT_NECESSARY_BOUNDS_DERIVED_FROM_ALREADY_VERIFIED_CERTIFICATE',
 'proof':[
  'From c*q>=d and g=d-c*p>0, any exact-target point satisfies ||q-p||_infinity >= g/||c||_1.',
  'Cauchy-Schwarz gives ||q-p||_2^2 >= g^2/||c||_2^2; fixed B adds its original parent distance squared.'],
 'fixed_parent_box_halfside_original_exact':str(eta),
 'necessary_box_halfside_exact':str(eta_min),
 'necessary_box_expansion_factor_exact':str(eta_min/eta),
 'necessary_Q_L2_squared_exact':str(q2_min),
 'necessary_full196_L2_squared_exact':str(full2_min),
 'original_full196_radius_squared_exact':'16',
 'display_only_approximations':{
  'original_box_halfside':float(eta),'necessary_box_halfside':float(eta_min),
  'necessary_box_expansion_factor':float(eta_min/eta),
  'necessary_full196_radius_lower_bound':math.sqrt(float(full2_min)),
  'necessary_full196_squared_radius':float(full2_min),
  'full196_radius_factor_relative_to_4':math.sqrt(float(full2_min))/4},
 'limitations':[
  'Necessary lower bounds from this one fixed certificate; these radii are not sufficient for feasibility.',
  'Only the same exact comparison family, original center, fixed H/B49/terminal/mask and complete fixed target table.',
  'No exclusion claim for native-argmax-only semantics or changed body/target/budget.'],
 'new_solver_calls':0,'new_model_calls':0,'new_candidates':0,
 'new_complete_row_aggregations':0,'arithmetic_cpu_seconds':time.process_time()-t}
f=r/'NECESSARY_BUDGET_LOWER_BOUNDS.json'
with f.open('x') as h:h.write(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({'path':str(f),'bytes':len(f.read_bytes()),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),
 'display':out['display_only_approximations'],'arithmetic_cpu_seconds':out['arithmetic_cpu_seconds']},indent=2))
