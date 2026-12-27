from fractions import Fraction as F
from pathlib import Path
import json, math, hashlib
root=Path(__file__).resolve().parent
data=json.loads((root/"RETAINED_TOOL_RESULT.json").read_text())
e={k:F(v) for k,v in data["exact"].items()}
P=e["candidate_half_squared_q_distance"]; D=e["scaled_dual_objective"]
gap=e["primal_dual_gap"]; stat=e["half_stationarity_squared"]; comp=e["complementarity"]
t=e["nonnegative_ray_scale"]
checks={
"retained_positive_dual":D>0,
"retained_positive_ray_scale":t>0,
"retained_primal_dual_gap_identity":P-D==gap,
"retained_gap_decomposition":gap==stat+comp,
"nonnegative_terms":stat>=0 and comp>=0,
"unscaled_filter_failed":e["unscaled_filtered_dual"]<0,
"candidate_norm_float_agrees":math.isclose(math.sqrt(float(2*P)),data["reported_floats"]["candidate_q_norm"],rel_tol=2e-15),
"lower_norm_float_agrees":math.isclose(math.sqrt(float(2*D)),data["reported_floats"]["necessary_polyhedron_lower_q_norm"],rel_tol=2e-15),
"squared_ratio_float_agrees":math.isclose(float(D/P),data["reported_floats"]["squared_lower_to_candidate_ratio"],rel_tol=2e-15),
"weaker_than_previous_bound":data["reported_floats"]["necessary_polyhedron_lower_q_norm"]<data["reported_floats"]["previous_single_group_lower_q_norm"],
"retained_row_counts":data["run"]["retained_dual_rows"]==data["run"]["singleton_rows"]+data["run"]["all_fixed_safe_rows"]
}
assert all(checks.values()), checks
out={"schema":"hepta.retained-global-dual-scalar-consistency.v1","checks":checks,"all_pass":True,"recomputed":{"dual_objective":float(D),"primal_objective":float(P),"gap":float(gap),"ray_scale":float(t),"lower_q_norm":math.sqrt(float(2*D))},"scope":"Checks consistency of retained exact scalars only; does not reconstruct or revalidate the lost private row witness or repeat the original scan.","record_sha256":hashlib.sha256((root/"RETAINED_TOOL_RESULT.json").read_bytes()).hexdigest(),"checker_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(root/"RETAINED_VALUE_CHECK.json").write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
print(json.dumps(out,sort_keys=True))

