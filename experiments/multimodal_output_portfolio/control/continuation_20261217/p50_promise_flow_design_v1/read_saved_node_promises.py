"""Read only fixed saved leaf laws; no controller/model/optimizer imports."""
import json,resource,signal,hashlib,time
from pathlib import Path
from fractions import Fraction as F
B=Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/p50_promise_flow_design_v1")
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
signal.alarm(20)
start=time.monotonic()
def q(x): return F(int(x[0]),int(x[1]))
def v(x): return [[str(a.numerator),str(a.denominator)] for a in x]
def get(name,pin):
 raw=(B/"inputs"/name).read_bytes()
 assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==pin
 return json.loads(raw)
m=get("mapping.json","65a2eaf2c33de1966550cf7c0e3637001e1339d6")
p=get("controller.json","703268c42b2cae528abc9b04e54d344ea3ff3476")
c=get("catalog.json","ef1c745680997e0a0c9cd32179e5259553114438")
a=get("audit.json","774065ddba5940e3f8d9421e685e135869d20758")
assert p["generator_checkpoint_sha256"]=="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
rows=[];differences=[];public_differences=[];checks=0
for meta in a["roots"]:
 domain=meta["domain"];ctx=meta["context_for_audit_only"];key=meta["root_public_key"]
 pr=p["domains"][domain][key];leaves=m["leaves"][73*ctx:73*(ctx+1)]
 catalog=next(x for x in c["roots"] if x["domain"]==domain and x["context"]==ctx)
 pub=p["domains"]["public_history"][key]["observations"];feat=p["domains"]["actor_feature"][key]["observations"]
 members=[]
 for col in pr["columns"]:
  counts=col["counts"];u=[F(k,16) for k in counts[0]]
  for n in range(1,9): u.extend(F(counts[0][(n-1)//2]*k,512) for k in counts[n])
  prob=[q(l["chance"])*u[l["variable"]-45*ctx] for l in leaves]
  assert sum(prob,F())==1;checks+=1
  nodes=[]
  for n in range(9):
   ids=list(range(73)) if n==0 else [i for i,l in enumerate(leaves) if len(l["path"])>1 and l["path"][0]==(n-1)//2 and l["path"][1]==(-1 if n%2 else 1)]
   reach=sum((prob[i] for i in ids),F())
   assert reach==(1 if n==0 else F(counts[0][(n-1)//2],32));checks+=1
   beta=[sum((prob[i]*q(leaves[i]["quality"][j]) for i in ids),F())/reach for j in range(4)]
   nodes.append({"audit_node":n,"reach":v([reach])[0],"promise":v(beta)})
  old=next(x for x in catalog["columns"] if x["id"]==col["id"])
  assert nodes[0]["promise"]==old["quality"];checks+=1
  groupdata={}
  for label,keys in [("full_public",pub),("actor_feature",feat)]:
   groups={}
   for n,k in enumerate(keys): groups.setdefault(k,[]).append(n)
   selected=[]
   for ns in groups.values():
    mass=sum((q(nodes[n]["reach"]) for n in ns),F())
    beta=[sum((q(nodes[n]["reach"])*q(nodes[n]["promise"][j]) for n in ns),F())/mass for j in range(4)]
    same=all(nodes[n]["promise"]==nodes[ns[0]]["promise"] for n in ns)
    rec={"node_indices_in_existing_plan":ns,"promise":v(beta),"canonical_promises_equal":same,"action_counts_equal":all(counts[n]==counts[ns[0]] for n in ns)}
    selected.append(rec)
    if not same:
     detail={"domain":domain,"context":ctx,"column":col["id"],"nodes":ns,"canonical_promises":[nodes[n]["promise"] for n in ns],"conditional_mean":v(beta)}
     (public_differences if label=="full_public" else differences).append(detail)
   groupdata[label]=selected
  members.append({"column_id":col["id"],"nodes":nodes,"groups":groupdata})
 weights=[F(int(w),int(pr["denominator"])) for w in pr["integer_weights"]]
 mixed=[sum((w*q(member["nodes"][0]["promise"][j]) for w,member in zip(weights,members)),F()) for j in range(4)]
 assert v(mixed)==meta["quality"] and all(mixed[j]>=q(meta["original_kappa"][j]) for j in range(4));checks+=1
 rows.append({"domain":domain,"context_for_audit_only":ctx,"root_key_reference":key,"original_kappa":meta["original_kappa"],"weights":v(weights),"postdraw_mean":v(mixed),"members":members})
result={"schema":"hepta.fixed677d.saved-node-promise-review.v1","passed":True,"status":"SAVED_DATA_ARITHMETIC_ONLY","checks":checks,"roots":rows,"public_alias_unequal_canonical_budgets":public_differences,"feature_alias_unequal_canonical_budgets":differences,"current_checkpoint":p["generator_checkpoint_sha256"],"floor_checkpoint":p["original_floor_checkpoint_sha256"],"original_controller_id":p["controller_id"],"new_model_controller_DP_LP_exp_log_sampling_calls":0,"terminal_full_public_aliases_rechecked":False,"target_quality_rescored":False,"wall_before_publication":time.monotonic()-start}
raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode();assert len(raw)<1<<20
with (B/"NODE_PROMISE_REVIEW.json").open("xb") as out:out.write(raw)
print(json.dumps({"passed":True,"checks":checks,"roots":len(rows),"members":sum(len(x["members"]) for x in rows),"canonical_node_budgets":sum(len(z["nodes"]) for x in rows for z in x["members"]),"public_heterogeneous_groups":len(public_differences),"feature_heterogeneous_groups":len(differences),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),"wall":time.monotonic()-start}))
