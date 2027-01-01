"""Independent exact saved-output checks; no solver imports or API calls."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parent
checks=[]
def ck(ok,label):
 checks.append({"label":label,"passed":bool(ok)})
 if not ok:raise AssertionError(label)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def canon(x):return (json.dumps(x,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(",",":"))+"\n").encode()
def rat(x):return F(int(x[0]),int(x[1]))
def dot(x,y):return sum((a*b for a,b in zip(x,y)),F(0))
paths=sorted((ROOT/"source").iterdir())+[ROOT/p for p in ["ROOT_SOURCE_PINS_V1.json","RUN_SHARED_MARGIN_ONCE_V1.py","ROOT_STATIC_REVIEW_V1_ZH.md","actual_v1/STARTED_V1.json","actual_v1/OUTER_RESULT_V1.json","actual_v1/stdout.json","actual_v1/stderr.log","actual_v1/qualification_v1/QUALIFICATION_RESULT.json"]]
raw={str(p.relative_to(ROOT)):p.read_bytes() for p in paths}
before={n:ident(b) for n,b in raw.items()}
pins=json.loads(raw["ROOT_SOURCE_PINS_V1.json"])
for n,pin in pins.items():ck(before["source/"+n]==pin,"source_pin:"+n)
fixture=json.loads(raw["source/LITERAL_FIXTURES_V1.json"])
result=json.loads(raw["actual_v1/stdout.json"])
outer=json.loads(raw["actual_v1/OUTER_RESULT_V1.json"])
ck(raw["actual_v1/stdout.json"]==raw["actual_v1/qualification_v1/QUALIFICATION_RESULT.json"],"full_result_equal")
ck(not raw["actual_v1/stderr.log"],"stderr_empty")
ck(result["status"]=="passed" and outer["state"]=="QUALIFIED","both_passed")
ck(outer["terminal"]=={"wait_status":0,"exit_code":0,"reaped":True},"terminal")
ck(outer["sources_before"]==outer["sources_after"]==pins,"outer_sources_unchanged")
ck(result["sources_before"]==result["sources_after"],"inner_sources_unchanged")
ck((result["api_attempted"],result["api_returned"],result["api_rejected"])==(32,22,10),"counts")
ck((result["assertions_attempted"],result["assertions_passed"])==(266,266),"assertions")
records=result["records"]; by={r["label"]:r for r in records}
ck(len(records)==len(by)==32,"32_unique_records")
for r in records:
 n=r["label"];t=r["trace"]
 ck(r["passed"] and r["input_bytes_unchanged"],"saved_pass:"+n)
 ck(r["problem_before"]==r["problem_after"] and r["certificate_before"]==r["certificate_after"],"input_immutable:"+n)
 ck(t["attempted"]==t["admitted"]==t["returned"]==t["validated"]==sum(t["counts"].values()),"trace_counts:"+n)
 ck(t["admitted"]<=4096 and t["max_canonical_bits"]<=4096,"trace_caps:"+n)
ck(sum(r["trace"]["admitted"] for r in records)==result["total_admitted_arithmetic"]==1985,"total_arithmetic")
maths=[];full=0
for case in fixture["positive_or_infeasible"]:
 name=case["id"];p=case["problem"];s=by[name+":solve"];v=by[name+":verify_literal"];cert=s["result"]["certificate"]
 ck(cert==case["expected_certificate"],"literal:"+name)
 ck(s["result"]["status"]==v["result"]["conclusion"]==case["expected_status"],"conclusions:"+name)
 ck(s["problem_before"]==v["problem_before"]==ident(canon(p)),"problem_identity:"+name)
 ck(v["certificate_before"]==ident(canon(cert)),"witness_identity:"+name)
 ck(cert["problem_sha256"]==ident(canon(p))["sha256"],"binding:"+name)
 J,d,V=p["editable_rows"],p["dimension"],p["vocabulary_size"]
 outside=[j for j in range(V) if j not in J];C=[];b=[]
 for i,a in enumerate(p["anchors"]):
  h=list(map(rat,a["hidden"]));z=list(map(rat,a["parent_logits"]));y=a["target"];margin=rat(a["margin"])
  ck([round(x*65536) for x in h]==p["group_key"],"same_key:"+name+":"+str(i))
  competitors=[j for j in J if j!=y] if y in J else list(J)
  if y in J and outside:competitors+=[max(outside,key=lambda j:z[j])]
  for j in competitors:
   C.append([((1 if k==y else 0)-(1 if k==j else 0))*x for k in J for x in h])
   b.append(margin+z[j]-z[y])
 ck(len(C)<=len(p["anchors"])*len(J),"reduced_count:"+name)
 kind=cert["kind"]
 if kind=="feasible_kkt":
  delta=[list(map(rat,row)) for row in cert["delta"]];x=[a for row in delta for a in row];lam=list(map(rat,cert["multiplier"]))
  ck(len(x)==len(J)*d and len(lam)==len(C),"kkt_shape:"+name)
  slack=[dot(row,x)-rhs for row,rhs in zip(C,b)]
  ck(all(a>=0 for a in slack+lam),"primal_dual:"+name)
  ck(all(a*s==0 for a,s in zip(lam,slack)),"complementary:"+name)
  ck(all(x[k]==sum((lam[t]*C[t][k] for t in range(len(C))),F(0)) for k in range(len(x))),"stationary:"+name)
  ck(dot(x,x)/2==rat(cert["half_norm"]),"half_norm:"+name)
  for i,a in enumerate(p["anchors"]):
   h=list(map(rat,a["hidden"]));z=list(map(rat,a["parent_logits"]))
   for k,j in enumerate(J):z[j]+=dot(delta[k],h)
   for j in range(V):
    if j!=a["target"]:
     full+=1;ck(z[a["target"]]-z[j]>=rat(a["margin"]),"full_vocab:"+name+":"+str(i)+":"+str(j))
 elif kind=="farkas":
  lam=list(map(rat,cert["multiplier"]))
  ck(len(lam)==len(C) and all(a>=0 for a in lam),"farkas_nonnegative:"+name)
  ck(all(sum((lam[t]*C[t][k] for t in range(len(C))),F(0))==0 for k in range(len(J)*d)),"farkas_null:"+name)
  ck(dot(lam,b)==1,"farkas_normalized:"+name)
 elif kind=="outside_conflict":
  a=p["anchors"][cert["anchor_index"]];j=cert["competitor"];y=a["target"]
  ck(j not in J and y not in J and j!=y,"immutable_pair:"+name)
  ck(rat(a["parent_logits"][y])-rat(a["parent_logits"][j])<rat(a["margin"]),"immutable_conflict:"+name)
 else:raise AssertionError("kind")
 maths.append({"id":name,"status":case["expected_status"],"kind":kind,"independent_exact_check":True})
for case in fixture["invalid_problems"]+fixture["invalid_certificates"]:
 r=by[case["id"]]
 ck(r["outcome"]=="rejected" and r["error_type"]=="InputRejected" and r["error"]==case["expected_error"],"rejected:"+case["id"])
 ck(r["problem_before"]==ident(canon(case["problem"])),"rejected_input:"+case["id"])
 if "certificate" in case:ck(r["certificate_before"]==ident(canon(case["certificate"])),"rejected_witness:"+case["id"])
for n,pin in before.items():ck(ident((ROOT/n).read_bytes())==pin,"post_file:"+n)
report={"schema":"pft.shared-margin.root-saved-review.v1","status":"passed","check_count":len(checks),"checks":checks,"math_instances":maths,"independent_full_vocabulary_comparisons":full,"inputs_before_after":before,"scope":{"solver_imports":0,"solver_api_calls":0,"verifier_api_calls":0,"model_calls":0,"network_calls":0,"independent_saved_exact_math_only":True},"qualifier_whole_process_cost":outer["whole_child_cost"],"qualifier_fork_to_observation_wall_seconds":outer["fork_to_observation_wall_seconds"],"review_process_cost_measured":False}
path=ROOT/"ROOT_SAVED_RECORDS_REVIEW_V1.json"
with path.open("xb") as f:f.write((json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps({"status":"passed","check_count":len(checks),"math_instances":len(maths),"full_vocabulary_comparisons":full,"review_file":ident(path.read_bytes())},sort_keys=True))
