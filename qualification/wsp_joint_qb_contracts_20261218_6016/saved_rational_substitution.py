"""Exact substitution of saved certificate constants; no model/graph/optimizer execution."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,resource,time
resource.setrlimit(resource.RLIMIT_CPU,(5,5))
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
ROOT=Path("/workspace/scratch/601614ff46a5/repos/wsp_delivery/qualification/wsp_closed2272_fixed99_diagnosis_20261218_6016/output")
OUT=Path("/tmp/wsp601614-joint_qb_contract_research-20261218-v1/TERMINAL_MOVEMENT_SUBSTITUTION.json")
PINS={"SUPPORT_MAP.json":"cf7ef53f3683571ae4f9eaebdd16b1ba11ec44363c30ddbe608388c9ac001757","NECESSARY_RADIUS_LOWER_BOUND.json":"669f0627c74862efebc9f438d1438edf3cf24552979c17379d40997929520716"}
def fr(d):return F(int(d["numerator"]),int(d["denominator"]))
def pack(x):
    if isinstance(x,F):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
    if isinstance(x,dict):return {k:pack(v) for k,v in x.items()}
    if isinstance(x,list):return [pack(v) for v in x]
    return x
t0=time.process_time();w0=time.monotonic();data={}
for name,pin in PINS.items():
    b=(ROOT/name).read_bytes();assert hashlib.sha256(b).hexdigest()==pin
    data[name]=json.loads(b)
m=data["SUPPORT_MAP.json"];r=data["NECESSARY_RADIUS_LOWER_BOUND.json"]
C,K=fr(r["C"]),fr(r["K_upper"]);D=C-4*K;assert D>0
hn={}
for row in m["records"]:
    if row["comparison_has_Belief_terminal"]:
        assert row["editable_action_count"]==1
        key=(row["domain"],row["world"],row["local_state"])
        h=fr(row["sqrt_m_times_Hnorm_upper"])
        assert key not in hn or hn[key]==h;hn[key]=h
sum_abs=F(0);L=F(0)
rows=m["same_lambda_C_sensitivity_to_terminal_t_changes"]
for row in rows:
    key=(row["domain"],row["world"],row["state"]);k=fr(row["same_lambda_terminal_t_coefficient"])
    assert key in hn;sum_abs+=abs(k);L+=abs(k)*hn[key]/2
assert L>0
out={"schema":"hepta.joint-qb-saved-fixed99-constant-substitution.v1",
"input_sha256":PINS,"D_actual_terminal_weighted_shift_required":D,"D_display":float(D),
"aggregated_terminal_states":len(rows),"sum_abs_kappa":sum_abs,"sum_abs_kappa_display":float(sum_abs),
"Belief_Lipschitz_L_upper":L,"Belief_Lipschitz_L_upper_display":float(L),
"conditional_zero_error_B_distance_ratio":D/L,"conditional_zero_error_B_distance_ratio_display":float(D/L),
"max_equal_each_terminal_error_for_positive_B_bound":D/(2*sum_abs),
"max_equal_each_terminal_error_for_positive_B_bound_display":float(D/(2*sum_abs)),
"unconditional_scope":"same2272 labels/H + full196 R4 + qualified Q-dot: sum(kappa*(actual t_new-actual t_BP4)) >= D",
"conditional_scope":"B-distance >= max(0,D-sum(abs(kappa)*(E_new+E_old)))/L requires separately verified baseline AND new terminal implementation error relative to tanh(hB/2). The displayed zero-error ratio is NOT an actual-np.exp theorem.",
"counts":{"constant_substitution":1,"saved_support_records_read":99,"saved_aggregated_kappa_read":len(rows),
"new_solver":0,"new_Actor":0,"new_head":0,"new_Boolean_DP":0,"new_value_DP":0,"new_native":0,"new_weights":0,"new_policy":0,"new_exp":0,"new_multiplier_search":0},
"CPU_seconds":time.process_time()-t0,"wall_seconds":time.monotonic()-w0,"maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
raw=(json.dumps(pack(out),sort_keys=True,indent=2)+"\n").encode()
with OUT.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({"path":str(OUT),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
"D":float(D),"L_upper":float(L),"sum_abs_kappa":float(sum_abs),"zero_error_conditional_ratio":float(D/L),
"equal_error_threshold":float(D/(2*sum_abs)),"CPU_seconds":out["CPU_seconds"],"wall_seconds":out["wall_seconds"]},sort_keys=True))
