from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D,localcontext
import hashlib,json,os,struct,sys
p=Path("/home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2/first_scoring_v1/science/scored/SCORING_RETURN.json")
raw=p.read_bytes()
assert len(raw)==1531342 and hashlib.sha256(raw).hexdigest()=="4622689348bd6477b0df96b1f96b6a830b1c181b314b2b266940f783fc82a081"
s=json.loads(raw)
def ar(x):
 b=bytes.fromhex(x["data_hex"]);assert hashlib.sha256(b).hexdigest()==x["sha256"] and x["dtype"]=="<f8"
 return struct.unpack("<"+"d"*(len(b)//8),b)
def f(x):return F(int(x["numerator"]),int(x["denominator"]))
def d(x):
 if type(x)is F:return D(x.numerator)/D(x.denominator)
 return D.from_float(x)
def ce(w,v):return -sum((a*(-4*b).exp() for a,b in zip(w,v)),D(0)).ln()/4
rows=[]
with localcontext() as ctx:
 ctx.prec=80
 for e,pair in s["objectives"].items():
  v=pair["joint"];o=v["objective"];fees=v["fees"];rs=v["hard_score_records"]
  nets=[f(x) for x in o["actual_external_net_fractions"]];logs=ar(o["routing_log_words"]);actions=ar(o["action_values"])
  w=[d(x).exp() for x in logs];total=sum(w,D(0));w=[x/total for x in w]
  ext=[d(nets[0])]
  for m in range(4):
   step=o["native_records"][m]["scalar_steps"][0];p0,q0=map(d,(step["probability_plus"],step["complement"]));mass=p0+q0
   ext.append(ce([q0/mass,p0/mass],list(map(d,nets[1+2*m:3+2*m]))))
  best_external=max(range(5),key=lambda k:ext[k]);best_ndu=max(range(5),key=lambda k:actions[k])
  row={"episode_id":e,"normalized_retained_log_action_weights":[str(x) for x in w],
   "conditional_external_CE":[str(x) for x in ext],"external_action_gain_over_Stop":[str(x-ext[0]) for x in ext],
   "retained_NDU_action_values":actions,"NDU_action_gain_over_Stop":[str(F.from_float(x)-F.from_float(actions[0])) for x in actions],
   "post_target_external_menu_best_action":best_external,"post_target_NDU_menu_best_action":best_ndu,
   "fixed_policy_external_normalized_real_reference":str(ce(w,ext)),
   "saved_external":o["machine_raw_log_external_ce"],"saved_NDU":o["recursive_ndu"]}
  if e=="P17_01":
   row["static15_per_modality"]=rs[15]["per_modality"]
   row["paid_text_per_modality"]=[rs[16]["per_modality"],rs[17]["per_modality"]]
   row["text_modality_quality_gain"]=[str(F(rs[k]["per_modality"][0])-F(rs[15]["per_modality"][0])) for k in (16,17)]
  rows.append(row)
 result={"schema":"ndu.new7.post-target-frozen-menu-explanation.v1","passed":True,"rows":rows,
  "all_retained_NDU_menus_prefer_Stop":all(x["post_target_NDU_menu_best_action"]==0 for x in rows),
  "primary_fixed_candidate_result_changed":False,"new_scientific_calls":0,
  "scope":"Post-target descriptive arithmetic on one frozen saved table. No new candidate, action deployment, training, quality replay, or native call. Decimal80 is not outward interval validation."}
out=Path(sys.argv[1]);out.mkdir(exist_ok=False)
b=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
with (out/"RESULT.json").open("xb") as z:z.write(b);z.flush();os.fsync(z.fileno())
print(json.dumps({"result":{"path":str(out/"RESULT.json"),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()},"summary":[{"episode":r["episode_id"],"external_best":r["post_target_external_menu_best_action"],"NDU_best":r["post_target_NDU_menu_best_action"],"action_weights":[float(x) for x in r["normalized_retained_log_action_weights"]],"external_gains":[float(x) for x in r["external_action_gain_over_Stop"]],"NDU_gains":[float(F(x)) for x in r["NDU_action_gain_over_Stop"]]} for r in rows],"text":rows[0].get("text_modality_quality_gain")}))
