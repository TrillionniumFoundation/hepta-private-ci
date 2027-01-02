"""Read saved chain evidence with Fraction/hash arithmetic; no solver imports."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,sys

ROOT=Path(sys.argv[1]); OUT=Path(sys.argv[2])
raw=(ROOT/"actual_62ddb740/RESULT.json").read_bytes()
r=json.loads(raw); checks=[]
def ck(name,ok):
    checks.append({"name":name,"passed":bool(ok)})
    if not ok: raise AssertionError(name)
def frac(x): return F(int(x["numerator"]),int(x["denominator"]))
def box(x): return F(x["lower"]),F(x["upper"])
def contains(x,y):
    lo,hi=box(x); return lo<=y<=hi
def pin(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
ck("original_result_identity",pin(raw)=={"bytes":129365,"sha256":"72c117c800d1f5bd298f0de03f51ca8665eae98c8c44a72bbb0b5e627433d67c"})
fraw=(ROOT/"SOURCE_FREEZE.json").read_bytes(); freeze=json.loads(fraw)
ck("freeze_identity",pin(fraw)["sha256"]=="62ddb7402d116187cde92337af206cb7d0dd120bf45b39b86fc86a0ff5f63d50")
ck("source_before_after_and_freeze",r["source_before"]==r["source_after"]==freeze["files"])
ck("current_source_identity",all(pin((ROOT/name).read_bytes())==value for name,value in freeze["files"].items()))
ck("original_inputs_before_after",r["input_before"]==r["input_after"])
ck("reported_pass_and_no_fatal",r["passed"] is True and r["fatal"] is None)
cases={x["name"]:x for x in r["enclosure_cases"]}
chain=cases["fixed_original_chain"]
progress=chain["progress"]; previous=progress["leaves"]; gates=[]
def gate(name,rec):
    ck(name+":accepted",rec["accepted"] is True)
    p=F.from_float(rec["point_value"]); z=F.from_float(rec["point_jvp"])
    ulo,uhi=box(rec["root_interval"]); zlo,zhi=box(rec["jvp_interval"])
    eu=max(abs(p-ulo),abs(p-uhi)); ez=max(abs(z-zlo),abs(z-zhi))
    ck(name+":value_gate",eu<=F(rec["value_error_upper"])<=F(rec["value_tolerance_lower"])<=F(1,2**45)*(1+abs(p)))
    ck(name+":jvp_gate",ez<=F(rec["jvp_error_upper"])<=F(rec["jvp_tolerance_lower"])<=F(1,2**42)*(1+abs(z)))
    ck(name+":domain_denominator",ulo<=uhi<=0 and F(rec["denominator_interval"]["lower"])>0)
    ck(name+":scope",rec["child_midpoints_used_for_moments"] is False and rec["policy_argmax_derivative_claimed"] is False)
    gates.append({"name":name,"value_error":str(eu),"jvp_error":str(ez)})
for stage in progress["stages"]:
    k=stage["stage"]; children=stage["children"]
    ck("stage"+str(k)+":exact_child_connection",children==previous)
    for state,node in enumerate(stage["nodes"]):
        gate("stage"+str(k)+":state"+str(state),node)
        law=node["law"]
        for m,j in enumerate(law["destination_ids"]):
            lo,hi=box(children[j]["value"]); dlo,dhi=box(children[j]["tangent"])
            fee=frac(law["fees"][m]); df=frac(law["fee_direction"][m])
            ylo,yhi=box(law["net_atoms"][m]); dylo,dyhi=box(law["net_tangents"][m])
            ck("stage"+str(k)+":state"+str(state)+":mark"+str(m),
               ylo<=lo-fee<=hi-fee<=yhi and dylo<=dlo-df<=dhi-df<=dyhi)
    previous=[{"state":i,"value":x["root_interval"],"tangent":x["jvp_interval"]} for i,x in enumerate(stage["nodes"])]
ck("root_is_final_propagated_intervals",chain["result"]["value_interval"]==previous[0]["value"] and chain["result"]["jvp_interval"]==previous[0]["tangent"])
ck("three_stages_two_states",len(progress["stages"])==3 and all(len(x["nodes"])==2 for x in progress["stages"]))
zero=cases["zero_rate_boundary"]["result"]; gate("zero_rate",zero["record"])
y0,y1,fee,h,beta=map(F.from_float,(-.7,-.2,.1,.25,.5))
delta=y1-fee-y0; dv=h*delta*delta; dz=h*delta-beta*dv/2
ck("zero_rate_closed_form",frac(zero["exact_value"])==y0 and frac(zero["exact_jvp"])==dz and contains(zero["record"]["root_interval"],y0) and contains(zero["record"]["jvp_interval"],dz))
law=zero["record"]["law"]
ck("zero_rate_derivative_not_deleted",frac(law["probabilities"][1])==0 and frac(law["probability_jvp"][1])==h and dv>0 and contains(law["variance_jvp"],dv) and box(law["variance"])==(F(0),F(0)))
wide=cases["wide_input_rejection"]; wr=wide["result"]
ck("wide_rejection_before_jvp",wr["expected_rejection"] is True and wr["reason"]=="parent_value_error_gate" and wr["record"]["accepted"] is False and wide["work"]["guard_h_evaluations"]==1 and wide["work"]["guard_jvp_evaluations"]==0 and "jvp_interval" not in wr["record"])
ck("wide_value_gate_actually_failed",F(wr["record"]["value_error_upper"])>F(wr["record"]["value_tolerance_lower"]))
algebra={x["name"]:x for x in r["algebraic_cases"]}
ck("cross_zero_square",box(algebra["crossing_zero_square"]["law"]["variance"])==(F(0),F(1,16)))
same=algebra["same_child_random_fee"]; h,q,fee,df=map(F.from_float,(.4,.5,.23,.1)); p=h*q
v=p*(1-p)*fee*fee; dv=2*p*(1-p)*fee*df
ck("same_child_fee_closed_form",frac(same["exact_variance"])==v and frac(same["exact_variance_jvp"])==dv and contains(same["law"]["variance"],v) and contains(same["law"]["variance_jvp"],dv) and same["work"]["same_child_cancellations"]==1)
workrows=[x["work"] for x in r["enclosure_cases"]+r["algebraic_cases"]]
ck("all_integer_work_totals",all(sum(x[k] for x in workrows)==v for k,v in r["work"].items() if type(v) is int))
ck("predeclared_work_exact",all(r["work"][k]==v for k,v in r["predeclared_work"].items()))
ck("no_hidden_decline_or_interruption",all(r["work"][k]==0 for k in ("law_admission_rejections","law_numeric_failures","law_interruptions","interrupted_node_enclosures")))
ck("fixed_policy_scope",r["chain_certificate_scope"]=="fixed_declared_policy_and_leaf_enclosures" and not r["bellman_optimality_claimed"] and not r["policy_argmax_derivative_claimed"] and not r["conditional_law_calibration_claimed"])
ck("no_new_inverse_model_or_effect_calls",all(r[k]==0 for k in ("new_point_proposal_inverse_solves","new_reference_inverse_solves","new_model_calls","native_calls","owner_calls","hia_calls")))
ck("finite_nonnegative_recorded_times",all(math.isfinite(v) and v>=0 for k,v in r["work"].items() if k.endswith("_seconds")))
out={"schema":"hepta.chain-interval-independent-readback.v1","passed":True,"original_result_identity":pin(raw),"source_freeze_identity":pin(fraw),"checks":checks,"check_count":len(checks),"retained_node_gates":gates,"root_value_interval":chain["result"]["value_interval"],"root_jvp_interval":chain["result"]["jvp_interval"],"work":r["work"],"original_elapsed_seconds":r["elapsed_seconds"],"new_solver_imports":0,"new_H_or_JVP_evaluations":0,"new_inverse_solves":0,"new_models":0,"scope":"retained interval connections, arithmetic inequalities, exact boundary identities and work only"}
body=(json.dumps(out,sort_keys=True,indent=2)+"\n").encode()
with OUT.open("xb") as f: f.write(body)
print(json.dumps({"passed":True,"checks":len(checks),"identity":pin(body),"root_value":out["root_value_interval"],"root_jvp":out["root_jvp_interval"]},sort_keys=True))
