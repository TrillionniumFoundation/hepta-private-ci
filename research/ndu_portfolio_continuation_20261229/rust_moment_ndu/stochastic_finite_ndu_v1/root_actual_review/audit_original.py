"""Audit only original stochastic artifacts and stored arithmetic; never invoke a solver."""
import hashlib,itertools,json,pathlib,struct
from decimal import Decimal,localcontext
from fractions import Fraction as F
B=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/rust_stochastic_finite_ndu_candidate_v2")
S=B/"science_gates_v1";Q=S/"qualification_v1";counts={}
def check(ok,kind):
 counts[kind]=counts.get(kind,0)+1
 if not ok:raise AssertionError(kind)
def ident(p):
 b=p.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def j(p):return json.loads(p.read_bytes())
def f64(x):return F.from_float(float(x))
def dec(x):
 x=F(x);return Decimal(x.numerator)/Decimal(x.denominator)
def lawkey(fee,law):
 acc={}
 for n,v in law:
  if n:acc[F(v)]=acc.get(F(v),0)+n
 total=sum(acc.values());return fee,tuple((v,F(n,total)) for v,n in sorted(acc.items()))
index=j(S/"SCIENTIFIC_ARTIFACT_IDENTITIES.json")
check(len(index)==223,"artifact_count")
for p,h in index.items():check(ident(Q/p)==h,"artifact_identity")
check({str(p.relative_to(Q)) for p in Q.rglob("*") if p.is_file()}==set(index),"complete_science_tree")
qual=j(Q/"QUALIFICATION.json");seal=j(Q/"NATIVE_SEAL.json")
check(ident(Q/"QUALIFICATION.json")==dict(bytes=8991,sha256="a7c4aaca0e8fc44dbafc18f82cf1c1b37c2a65c7623f8f8067cd6be05a3645b7"),"primary_identity")
check(seal["independent_references_opened"] is False,"native_before_reference_marker")
runs=[json.loads(x) for x in (Q/"NATIVE.partial.jsonl").read_text().splitlines()]
checks=[json.loads(x) for x in (Q/"COMPARISONS.partial.jsonl").read_text().splitlines()]
check(runs==seal["valid"]+seal["malformed"],"native_partial_equals_seal")
check(checks==qual["comparisons"],"comparison_partial_equals_final")
check((len(seal["valid"]),len(seal["malformed"]))==(26,22),"fixed_native_count")
def graph(raw):
 rows=[x.split("\t") for x in raw.decode().splitlines()]
 check(rows[0]==["HEPTA_STOCHASTIC_FINITE_NDU_V1"],"input_magic")
 profile=[struct.unpack(">d",bytes.fromhex(x))[0] for x in rows[2][1:]]
 layers,n,na,no,initial,scale=map(int,rows[3][1:]);nodes=[];k=4
 for i in range(n):
  r=rows[k];k+=1;check(r[:2]==["NODE",str(i)],"input_state_order")
  layer,a=map(int,r[2:]);node=dict(layer=layer,actions=[])
  if not a:
   r=rows[k];k+=1;check(r[:2]==["TERMINAL",str(i)] and layer==layers-1,"input_terminal")
   node["terminal"]=int(r[2])
  for ordinal in range(a):
   r=rows[k];k+=1;check(r[:3]==["ACTION",str(i),str(ordinal)],"input_action_order")
   fee,atoms=map(int,r[3:]);law=[]
   for atom in range(atoms):
    r=rows[k];k+=1;check(r[:4]==["OUTCOME",str(i),str(ordinal),str(atom)],"input_outcome_order")
    law.append(tuple(map(int,r[4:])))
   node["actions"].append((fee,law))
  nodes.append(node)
 check(k==len(rows) and scale==10**10,"input_complete")
 check(na==sum(len(x["actions"]) for x in nodes),"input_action_count")
 check(no==sum(len(law) for x in nodes for _,law in x["actions"]),"input_outcome_count")
 return rows,profile,(layers,n,na,no),initial,nodes
selected={};gaps=[];widths=[];works=[];exact_count=0;decimal_count=0;root_count=0
for run in runs:
 d=Q/run["name"];check(j(d/"RUN.json")==run,"original_run_equals_seal")
 for name,h in run["files"].items():check(ident(d/name)==h,"native_sealed_bytes")
 check(not run["timed_out"] and run["elapsed_seconds"]<45,"native_host_deadline")
 if run["name"].startswith("reject_"):
  check(run["returncode"]!=0 and (d/"STDOUT.tsv").stat().st_size==0 and (d/"STDERR.log").stat().st_size>0,"rejection_observed")
  continue
 check(run["returncode"]==0 and (d/"STDERR.log").stat().st_size==0,"successful_native")
 raw=(d/"INPUT.tsv").read_bytes();inp,profile,gcounts,initial,nodes=graph(raw)
 rows=[x.split("\t") for x in (d/"STDOUT.tsv").read_text().splitlines()]
 check(rows[0]==["HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1"],"result_magic")
 check(rows[1]==inp[1] and rows[2]==["INPUT",hashlib.sha256(raw).hexdigest()] and rows[3]==inp[2],"result_binding")
 check(tuple(map(int,rows[4][1:]))==gcounts,"result_counts")
 root=rows[5];check(root[:2]==["ROOT",str(initial)] and rows[6]==["AUTHORITY","DENY_ALL"],"root_authority")
 gap=float(root[6]);work=int(root[7]);check(0<=gap<=1e-8 and 0<work<=10**7,"root_original_gates")
 gaps.append(gap);works.append(work);ref=j(d/"REFERENCES.json");exact=ref["arithmetic"]=="Fraction exact"
 eps=F(0) if exact else F(1,10**75)
 values=[[F(x) for x in row] for row in ref["policy_values"]];policies=ref["policies"]
 expected=[list(p) for p in itertools.product(*(range(max(1,len(n["actions"]))) for n in nodes))]
 check(policies==expected and len(values)==len(policies)==ref["policy_count"],"complete_policy_enumeration")
 if exact:exact_count+=len(policies)
 else:decimal_count+=len(policies)
 opt=[max(v[i] for v in values) for i in range(len(nodes))]
 check(opt==list(map(F,ref["optimal"])),"all_policy_maximum")
 choices=[];states=[];state_rows=[];k=7
 for i,n in enumerate(nodes):
  row=rows[k];k+=1;state_rows.append(row)
  check(row[:3]==["STATE",str(i),str(n["layer"])],"result_state_order")
  choices.append(0 if row[3]=="-" else int(row[3]))
  a=list(map(f64,row[4:6]));p=list(map(f64,row[6:8]));acts=[]
  check(-F.from_float(profile[4])<=a[0]<=a[1]<=0 and a[1]>=p[0],"state_interval_shape")
  check(a[0]-eps<=opt[i]<=a[1]+eps,"optimal_enclosure");widths.append(float(a[1]-a[0]))
  if "terminal" in n:check(opt[i]==F(n["terminal"],10**10),"exact_terminal_value")
  for ordinal in range(len(n["actions"])):
   row=rows[k];k+=1;check(row[:3]==["ACTION",str(i),str(ordinal)],"result_action_order")
   acts.append(list(map(f64,row[3:5])))
  states.append((a,p,acts))
 check(k==len(rows) and root[2:6]==state_rows[initial][4:8],"complete_output_and_root_state")
 pi=policies.index(choices);chosen=values[pi];selected[run["name"]]=choices
 check(chosen==list(map(F,ref["selected_value"])),"selected_full_policy_identity")
 for i,(_,p,_) in enumerate(states):check(p[0]-eps<=chosen[i]<=p[1]+eps,"selected_policy_enclosure")
 check(-eps<=opt[initial]-chosen[initial]<=F.from_float(gap)+eps,"root_selected_loss")
 check(F.from_float(gap)>=max(F(0),states[initial][0][1]-states[initial][1][0]),"outward_gap_difference")
 lookup={}
 for backup in ref["backups"]:
  key=lawkey(backup["fee"],backup["law"]);v=F(backup["root"])
  check(key not in lookup or abs(lookup[key]-v)<=eps,"recorded_law_consistency");lookup[key]=v
  with localcontext() as c:
   c.prec=110;law=[(int(n),dec(v)) for n,v in backup["law"]];total=sum(n for n,_ in law)
   mean=sum(Decimal(n)*v for n,v in law)/total
   variance=sum(Decimal(n)*(v-mean)**2 for n,v in law)/total
   tol=Decimal("1e-75")
   if exact:
    m=sum(F(n)*F(v) for n,v in backup["law"])/total
    var=sum(F(n)*(F(v)-m)**2 for n,v in backup["law"])/total
    check(m==F(backup["mean"]) and var==F(backup["variance"]),"exact_recorded_moments")
   else:check(abs(mean-dec(backup["mean"]))<=tol and abs(variance-dec(backup["variance"]))<=tol,"decimal_recorded_moments")
   delta,rho,lam,beta=map(Decimal.from_float,profile[:4]);check(delta==1,"qualified_delta")
   rhs=mean-beta*variance/((1+variance/delta).sqrt()+1)-Decimal(backup["fee"])/Decimal(10**10)
   u=dec(backup["root"])
   residual=(1+delta*rho)*u+delta*lam*(((u.exp()+(-u).exp())/2).ln())-rhs
   check(abs(residual)<=tol,"recorded_root_equation_residual");root_count+=1
 for i,n in enumerate(nodes):
  for a,(fee,law) in enumerate(n["actions"]):
   key=lawkey(fee,[(count,opt[target]) for count,target in law])
   check(key in lookup,"optimal_action_reference_present")
   lo,hi=states[i][2][a];check(lo-eps<=lookup[key]<=hi+eps,"action_reference_enclosure")
 if exact:
  delta,rho,lam,beta=map(F.from_float,profile[:4]);check(lam==0 and beta==0,"exact_profile")
  for pi,policy in enumerate(policies):
   actual=[None]*len(nodes)
   for i in reversed(range(len(nodes))):
    n=nodes[i]
    if "terminal" in n:actual[i]=F(n["terminal"],10**10)
    else:
     fee,law=n["actions"][policy[i]]
     mean=sum(count*actual[target] for count,target in law)/sum(count for count,_ in law)
     actual[i]=(mean-F(fee,10**10))/(1+delta*rho)
   check(actual==values[pi],"independent_exact_policy_arithmetic")
check((exact_count,decimal_count)==(36,139),"fixed_reference_counts")
check(selected["risk_reversal_b0"][0]==1 and selected["risk_reversal_b1"][0]==0,"risk_choice_reversal")
check(selected["joint_correlation_b1"][0]==2,"joint_correlation_choice")
stage=j(S/"scientific-qualification.receipt.json")
check(stage["exit_code"]==0 and not stage["timed_out"] and not stage["source_changed"] and not stage["prior_input_changed"],"actual_stage_success")
check(stage["owned_group_cleanup"]["performed_before_artifact_reads"] and stage["owned_group_cleanup"]["live_descendants_after"]==[],"quiescent_before_artifact_read")
check(len(stage["sources_before"])==148 and stage["sources_before"]==stage["sources_after"],"148_source_identities")
for p,h in stage["sources_after"].items():check(ident(B/"repo"/p)==h,"current_frozen_source")
final=j(S/"FINAL_SCIENCE_RECEIPT.json")
check(final["passed"] and final["binary_before"]==final["binary_after"]==seal["binary"],"binary_and_final_receipt")
check(final["outer_cgroup"]["memory_max"]=="536870912" and final["outer_cgroup"]["cpu_max"]=="100000 100000","actual_cgroup_limits")
result=dict(schema="hepta.root-stochastic-actual-review.v1",passed=True,scientific_job="1a2c2efa340-49c7-18a0d",qualification=ident(Q/"QUALIFICATION.json"),checks=counts,check_count=sum(counts.values()),original_artifact_files=223,native_executions=48,valid_cases=26,malformed_cases=22,exact_policies_independently_recomputed=exact_count,recorded_decimal_policy_vectors_checked=decimal_count,recorded_scalar_root_residuals_checked=root_count,maximum_root_gap=max(gaps),maximum_optimal_interval_width=max(widths),work_range=[min(works),max(works)],actual_cgroup_bytes=536870912,actual_cpu_quota="100000 100000",review_added_native_calls=0,review_added_model_calls=0,review_solved_new_nonlinear_roots=0,scope="Original identities, recorded root residuals/enclosures and complete stored policy enumeration, plus exact linear arithmetic; no new native/model execution or learned-kernel accuracy claim.")
out=B/"root_actual_review_v1";out.mkdir(exist_ok=True);p=out/"REVIEW.json";d=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
if p.exists():assert p.read_bytes()==d
else:p.write_bytes(d)
print(json.dumps(dict(path=str(p),bytes=len(d),sha256=hashlib.sha256(d).hexdigest(),checks=sum(counts.values()),passed=True)))
