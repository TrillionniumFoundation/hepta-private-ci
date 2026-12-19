import hashlib,json
from fractions import Fraction as F
from pathlib import Path
p=Path("/tmp/hepta_ndu_722d298732ac/margin_stratified_analysis_v1/actual_490_v1")
raw=(p/"STRATIFIED_RESULTS.json").read_bytes()
assert hashlib.sha256(raw).hexdigest()=="8a23ba55a82b59d750d9ec15f9df53adcd245da4094cbb971d8f113bd8ade4e0"
o=json.loads(raw); rows=[]
def check(name,ok):
 rows.append({"name":name,"passed":bool(ok)})
 if not ok: raise ValueError(name)
values=[]
for arm in o["heldout_contexts"]:
 per=arm["per_context"]
 check(arm["arm"]+" eight unique contexts",len(per)==8 and len({x["video_id"] for x in per})==8)
 check(arm["arm"]+" single known duplicate",sum(x["exact_duplicate_caption"] for x in per)==1 and next(x["video_id"] for x in per if x["exact_duplicate_caption"])=="P07_18")
 seven=[x for x in per if not x["exact_duplicate_caption"]]
 mean=sum((F(x["after"][0]["exact"]) for x in seven),F())/7
 check(arm["arm"]+" seven exact mean",mean==F(1857511427,7930466544))
 check(arm["arm"]+" seven positive changes",all(F(x["gain"][0]["exact"])>0 for x in seven))
 check(arm["arm"]+" full eight exact mean",sum((F(x["after"][0]["exact"]) for x in per),F())/8==F(54839038931,226584758400))
 check(arm["arm"]+" all initial text zero",all(F(x["before"][0]["exact"])==0 for x in per))
 values.append({x["video_id"]:F(x["after"][0]["exact"]) for x in per})
check("all arm text context means equal",all(x==values[0] for x in values))
for arm in o["training_round01_to_02"]:
 changed=arm["changed_paths"]
 if arm["arm"]=="factorized_gated":
  check("factorized all152 identities",arm["all_152_text_slots_same_sha_size"] and arm["emission_identity_counts"]["same_sha_size"]==152 and not changed)
 else:
  check(arm["arm"]+" exactly two concrete paths",len(changed)==2 and {x["canonical_index"] for x in changed}=={39,48} and all(x["video_id"]=="P16_02" for x in changed))
  check(arm["arm"]+" quality5/21 to4/21",all(F(x["old"]["quality"]["exact"])==F(5,21) and F(x["new"]["quality"]["exact"])==F(4,21) for x in changed))
  check(arm["arm"]+" actual positive policy counts",all(x["old_policy_count"]==x["new_policy_count"]==9 for x in changed))
  check(arm["arm"]+" global exact loss",sum((F(x["contribution_to_584_mu"]["exact"]) for x in changed),F())==F(-1,6132))
report={"schema":"hepta.margin.stratified.root-arithmetic.v1","checks":rows,"all_passed":all(x["passed"] for x in rows),"count":len(rows),"scope":"existing result identity and rational aggregation only; no scorer, decoder, model or interval"}
out=p/"ROOT_ARITHMETIC.json"
out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps({"path":str(out),"checks":len(rows),"all_passed":report["all_passed"]}))
