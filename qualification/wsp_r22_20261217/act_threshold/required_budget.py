"""Pure rational necessary-budget bound from already published exact intervals."""
from fractions import Fraction as F
import hashlib,json,math,sys,time
S=time.monotonic();c=json.loads(sys.argv[1]);H=lambda t:hashlib.sha256(t.encode()).hexdigest()
assert H(c["box"])=="0f13d879cfccc4df9b83dcd3ba76766d1e34ad50e95e59ba8a850afb1dc97bb5"
assert H(c["metadata"])=="679728178fa97b04494532056d6c2acee4b27f4444b23c22022df1647bad61ee"
box=json.loads(c["box"]);meta=json.loads(c["metadata"]);T=F(meta["action_profile"]["action_temperature_training_only"])
assert T>0 and meta["action_profile"]["action_optimizer_admitted"] is True
q={k:F(int(v),1<<298) for k,v in box["exact_integer_norm_denominators"].items()}
rA2=q["act_head.2"]/40000;rG2=sum(q.values())/160000
x=F(8,5);term=F(1);total=term
for n in range(1,17):term=term*x/n;total+=term
t17=term*x/17
tail=t17/(1-x/18)
E=total+tail
assert E<5
def item(v):return {"numerator":str(v.numerator),"denominator":str(v.denominator),"display_only":float(v)}
def read(v):return F(int(v["numerator"]),int(v["denominator"]))
out=[]
for row in box["exact_rational_outer_rows"]:
 U0=read(row["parent_effective_margin_interval"][1])
 H2=read(row["hidden_prefix_norm_squared_upper"])
 gap=max(T*x-U0,F(0))
 assert H2>0 and gap>0
 necessary=gap*gap/(2*H2)
 upper=read(row["all_probability_and_ACT_budget_margin_interval"][1])
 lower=read(row["all_probability_and_ACT_budget_margin_interval"][0])
 out.append({"state":row["state_index"],"base_effective_margin_upper":item(U0),
 "prefix_hidden_squared_norm_upper":item(H2),"strictly_required_margin_increase_lower":item(gap),
 "necessary_ACT_effective_radius_squared_strict_lower":item(necessary),
 "necessary_over_per_ACT_allowed_squared_ratio_lower":item(necessary/rA2),
 "necessary_over_global_allowed_squared_ratio_lower":item(necessary/rG2),
 "necessary_over_effective_original_allowed_squared_ratio_lower":item(necessary/min(rA2,rG2)),
 "strictly_exceeds_original_per_ACT_budget":bool(necessary>rA2),
 "strictly_exceeds_whole_global_budget_even_with_other_cost_zero":bool(necessary>rG2),
 "required_ACT_relative_norm_lower_display_only":math.sqrt(float(necessary/q["act_head.2"])),
 "required_over_original_ACT_radius_factor_lower_display_only":math.sqrt(float(necessary/rA2)),
 "current_margin_over_T_upper":item(upper/T),
 "strict_upper_below_four_thirds":bool(3*upper<4*T),
 "entire_current_interval_inside_ten_T_OOD_limit":bool(max(abs(lower),abs(upper))<=10*T)})
r={"schema":"wsp.r22.ACT-threshold-necessary-budget-result.v1","protocol_sha256":H(c["protocol"]),
 "source_sha256":c["source_sha256"],"temperature_exact":item(T),
 "actual_candidate_sha256":meta["input_pins"]["candidate"]["sha256"],
 "source_adapter_sha256":meta["adapter_sha256"],"profile_id":meta["action_profile"]["profile_id"],
 "input_exact_box_sha256":H(c["box"]),"input_actual_metadata_sha256":H(c["metadata"]),
 "proof_exp_eight_fifths_upper_lt_five":{"argument":item(x),"Taylor_degree":16,"partial_sum":item(total),
 "first_omitted_term":item(t17),"geometric_tail_upper":item(tail),"exp_upper":item(E),"strict_upper_less_than_five":True,
 "tail_reason":"All positive subsequent term ratios are at most (8/5)/18<1, giving a geometric majorant."},
 "original_per_ACT_radius_squared":item(rA2),"whole_global_radius_squared_with_zero_other_cost":item(rG2),
 "rows":out,"new_model_forward_count":0,"new_encoder_forward_count":0,"gradient_steps":0,
 "new_data_or_labels":False,"physical_FP32_family_certificate":False,
 "meaning":"Strict necessary real effective norm lower bound for recommending ACT; no assertion ESCALATE is wrong, no quality/NDU result.",
 "seconds":time.monotonic()-S}
print(json.dumps(r,sort_keys=True,indent=2))
