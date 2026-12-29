"""Exact arithmetic on sealed intervals; no NDU solver or model execution."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json
root=Path(__file__).parent
raw=(root/'SEALED_INPUTS.json').read_bytes();data=json.loads(raw);scale=data['scale'];rows=[]
def ceiling(x):return -(-x.numerator//x.denominator)
for r in data['rows']:
 n,b=[[F.from_float(x) for x in r[k]] for k in ('native_generation','baseline_generation')]
 d=[n[0]-b[1],n[1]-b[0]];optimal_gain_upper=d[1]+F.from_float(r['native_policy_gap_upper']);net=[x-F(r['native_work'],scale) for x in d]
 assert net[1]<0 and r['full_difference'][1]<0
 rows.append({'budget':r['budget'],'baseline':r['baseline'],'generation_gain_exact':[str(x) for x in d],
 'generation_gain_approx':[float(x) for x in d],'strict_gain_necessary_work_upper_integer':ceiling(d[1]*scale)-1,
 'strict_gain_sufficient_work_upper_integer':ceiling(d[0]*scale)-1,'observed_native_work':r['native_work'],
 'any_policy_generation_gain_upper_exact':str(optimal_gain_upper),
 'any_policy_strict_gain_necessary_work_upper_integer':ceiling(optimal_gain_upper*scale)-1,
 'observed_gain_after_extra_setup_fee_exact':[str(x) for x in net]})
result={'schema':'hepta.holding-planning-threshold-derivation.v2','sealed_input_sha256':hashlib.sha256(raw).hexdigest(),
 'basis':'Strict monotonicity of the common setup inverse, already established in control_cost_bound_v1; exact rational arithmetic on recorded binary64 endpoints.',
 'ticks_per_cu':scale,'ticks_per_native_work':1,'rows':rows,'new_native_calls':0,'new_model_calls':0,
 'limits':['Path thresholds apply to recorded generation paths. The any-policy bound adds the qualified actual generation-policy gap under the same frozen feasible model and one-tick planning price.',
 'Does not establish the work, latency, or path of a new solver.',
 'Negative sufficient-work bounds mean the existing enclosures do not prove strict gain even at zero extra work.']}
payload=(json.dumps(result,indent=2)+'\n').encode();p=root/'DERIVED_THRESHOLDS.json'
if p.exists():assert p.read_bytes()==payload
else:p.write_bytes(payload)
print(json.dumps({'path':str(p),'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest(),'rows':rows}))
