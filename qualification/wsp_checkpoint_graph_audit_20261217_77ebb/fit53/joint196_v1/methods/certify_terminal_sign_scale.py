"""Exact positive rescaling of an existing strict-sign LP witness, not a policy."""
from pathlib import Path
from fractions import Fraction as F
import datetime,hashlib,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
d=ROOT/"diagnostics_v1"
protocol={"schema":"mandatory-terminal-sign-rescaling-v1","created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
"input_lp_sha256":hashlib.sha256((d/"TERMINAL_STRICT_SEPARATION_LP.npz").read_bytes()).hexdigest(),
"rule":"Exact scale tau=2*(2^-20)/min_i(s_i*h_i dot b_sep). This only proves terminal-sign necessary conditions feasible in the original radius4 ball; no complete head or policy candidate is generated/evaluated.",
"candidate_forward_calls":0,"new_seed_draws":0,"test_worlds_read":0}
with (d/"SIGN_RESCALING_FROZEN.json").open("x") as f:json.dump(protocol,f,indent=2);f.write("\n")
H=np.load(d/"MANDATORY_TERMINAL_SIGNED_H.npy")
w=tuple(F(float(x)) for x in np.load(d/"TERMINAL_STRICT_SEPARATION_LP.npz")["belief"])
center=tuple(F(float(x)) for x in np.load(d/"TERMINAL_FIXED_MARGIN_LP.npz")["center"])
values=[sum((F(float(a))*b for a,b in zip(h,w)),F(0)) for h in H]
assert min(values)>0
margin=F(1,1<<20);tau=2*margin/min(values);exact=tuple(tau*x for x in w)
norm2=sum(((x-c)**2 for x,c in zip(exact,center)),F(0))
rounded=np.array([float(x) for x in exact])
rounded_values=[sum((F(float(a))*F(float(b)) for a,b in zip(h,rounded)),F(0)) for h in H]
rounded_norm2=sum(((F(float(x))-c)**2 for x,c in zip(rounded,center)),F(0))
assert norm2<16 and min(rounded_values)>margin and rounded_norm2<16
np.save(d/"TERMINAL_SIGN_WITNESS_ONLY.npy",rounded)
with (d/"TERMINAL_SIGN_WITNESS_EXACT_PRIVATE.json").open("x") as f:json.dump({"scale_exact":str(tau),"coordinates_exact":[str(x) for x in exact]},f);f.write("\n")
result={"schema":"mandatory-terminal-sign-feasibility-proof-v1","rows":len(H),
"required_margin_exact":str(margin),"exact_rescaled_minimum":str(tau*min(values)),
"exact_rescaled_distance_squared":str(norm2),"binary64_witness_minimum_exact":str(min(rounded_values)),
"binary64_witness_distance_squared_exact":str(rounded_norm2),"binary64_witness_distance":float(rounded_norm2)**.5,
"certified_all_required_margins":min(rounded_values)>=margin,"certified_original_radius4":rounded_norm2<=16,
"witness_sha256":hashlib.sha256((d/"TERMINAL_SIGN_WITNESS_ONLY.npy").read_bytes()).hexdigest(),
"scope":"Necessary terminal sign conditions only. Does not preserve continuation decisions, other state values, or qualify a model.",
"candidate_forward_calls":0,"new_seed_draws":0,"test_worlds_read":0}
with (d/"TERMINAL_SIGN_FEASIBILITY_PROOF.json").open("x") as f:json.dump(result,f,indent=2);f.write("\n")
print(json.dumps(result))

