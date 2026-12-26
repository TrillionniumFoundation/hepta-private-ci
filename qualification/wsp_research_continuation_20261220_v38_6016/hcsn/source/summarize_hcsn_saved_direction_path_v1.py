"""Exact scalar path from saved errors and direction; no new solver or model."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,time
P=Path('/tmp/wsp601614-hcsn-joint-direction-20261220-v1');O=Path('/tmp/wsp601614-hcsn-source-trace-review-20261220-v1/analysis/RESULT.json')
def val(x):return F(int(x['numerator']),int(x['denominator']))
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximation':float(x)}
start=time.process_time();a=(P/'actual/RESULT.json').read_bytes();b=O.read_bytes()
assert hashlib.sha256(a).hexdigest()=='01e9356bd73b6b58a256154c31914df1b56c52cc8258b65cb37a1d3748fbec1b'
assert hashlib.sha256(b).hexdigest()=='85e61c3020f499064376b6280633238ea207bc1a708698243536a6615f9eddf7'
r=json.loads(a);old=json.loads(b)['shadow'];assert r['exact_strict_direction_verified']and r['stored_pointwise_real_loss_pass']
e=[val(x['exact_base_error'])for x in old['all_rows']];d=list(map(val,r['direction_prediction_changes_exact']));v=list(map(val,r['direction_exact']))
assert len(e)==len(d)==48 and max(map(abs,v))==1 and all(x*y<0 for x,y in zip(e,d))
u=sum((x*y for x,y in zip(e,d)),F(0))/48;q=sum((x*x for x in d),F(0))/48;base=val(old['exact_real_base_MSE'])
limits=[-2*x/y for x,y in zip(e,d)];safe=min(limits);optimal=min(safe,-u/q);best=base+2*u*optimal+q*optimal*optimal
result={'schema':'hepta.hcsn.fixed-direction.exact-budget-path.v1','source_SHA256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'input_result_SHA256':[hashlib.sha256(a).hexdigest(),hashlib.sha256(b).hexdigest()],'base_MSE':rat(base),'linear_coefficient_2u':rat(2*u),'quadratic_coefficient_q':rat(q),'pointwise_no_worse_alpha_interval':[rat(F(0)),rat(safe)],'first_boundary_rows':[i for i,x in enumerate(limits)if x==safe],'unrestricted_exact_line_minimizer':rat(-u/q),'pointwise_constrained_exact_line_minimizer':rat(optimal),'exact_line_MSE_at_alpha1':rat(base+2*u+q),'exact_line_MSE_at_constrained_minimizer':rat(best),'exact_line_relative_improvement_at_constrained_minimizer':rat((base-best)/base),'all_alpha_positive_below_boundary_are_strictly_improving':True,'Linf_direction_norm':rat(max(map(abs,v))),'optimal_alpha_under_Linf_budget_rho':'min(rho,pointwise_alpha_upper,-u/q) for rho>=0','only_fixed_direction_not_all_weights_optimal':True,'new_stored_candidates':0,'new_model_or_head_replays':0,'new_optimizer_calls':0,'unrestricted_analytic_point_is_not_F64_or_NDU_qualified':True,'exact_cross_summands':48,'exact_square_summands':48,'analysis_CPU_seconds':time.process_time()-start}
out=P/'EXACT_SAVED_DIRECTION_PATH.json';data=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
with out.open('xb')as f:f.write(data)
print(json.dumps({'path':str(out),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'alpha_upper':float(safe),'alpha_optimal':float(optimal),'analytic_MSE':float(best),'relative_reduction':float((base-best)/base),'new_model_solver_calls':0}))
