"""Read-only audit of the one frozen actual run; no candidate imports or roots."""
import collections
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import time
import traceback
import zipfile

BASE = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
ROOT = BASE/"execution/implicit_autograd_qualification_actual_rog_v3/public_review"
OUT = BASE/"general_solver_reviews_v1/implicit_autograd_actual_v3"
EXPECTED = {
 "results/QUALIFICATION.json":(191377,"b580de4e265756a287c263e58bf8a8599ccf1e3bb7c4550acae0c0e8e5d1c3b4"),
 "RUN_RECEIPT.json":(7245,"c3571021019a4d99f84dcf6e011f45f1df64c49692f4ec746e752209a675bb0b"),
 "ROG_RUN_RECEIPT.json":(3020,"3680e41c6ddcfb0a54533a12e5ad12190840b684afd8b0e6882f067b2e6064f7"),
 "ARTIFACT_REVIEW.json":(15112,"1bf74a9e0470642499c9b54281ebea9f114a59db3ec805b2e2fe3b3f0e886aaf"),
}
GATES = dict(value_absolute=2e-12,derivative_absolute=2e-10,derivative_relative=2e-9,
 gradcheck_eps=1e-6,gradcheck_atol=2e-7,gradcheck_rtol=2e-5,
 logit_sum_absolute=2e-13,probability_omission_minimum=1e-3)
report = dict(schema="hepta.implicit-autograd-independent-actual-review.v1",passed=False,
 checks=0,new_scientific_runs=0,candidate_imports=0,new_reference_roots=0,
 model_calls=0,native_calls=0,training_updates=0,reviewed_files={})
began=time.perf_counter()
def check(value,label):
 report["checks"]+=1
 if not value: raise AssertionError(label)
def identify(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def read(name):
 data=(ROOT/name).read_bytes();report["reviewed_files"][name]=identify(data)
 if name in EXPECTED:
  check((len(data),hashlib.sha256(data).hexdigest())==EXPECTED[name],"identity:"+name)
 return json.loads(data)
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def compare_rows(row,key,absolute,relative):
 records=row[key];actual=[row["actual_value"]] if key=="value" else row["actual_derivatives"]
 expected=[row["reference_value"]] if key=="value" else row["reference_derivatives"]
 check(len(records)==len(actual)==len(expected),"comparison-length")
 errors=[]
 for i,item in enumerate(records):
  check(item["index"]==i and item["actual"]==actual[i] and item["reference"]==expected[i],"comparison-binding")
  check(finite(actual[i]),"finite-actual")
  target=Fraction(expected[i]);observed=Fraction.from_float(actual[i])
  error=abs(observed-target)
  allowance=Fraction.from_float(absolute)+Fraction.from_float(relative)*abs(target)
  check(error<=allowance and item["passed"] is True,"exact-rational-fixed-threshold")
  with localcontext() as ctx:
   ctx.prec=100
   ed=abs(Decimal.from_float(actual[i])-Decimal(expected[i]))
   ad=Decimal.from_float(absolute)+Decimal.from_float(relative)*abs(Decimal(expected[i]))
   check(Decimal(item["absolute_error"])==ed and Decimal(item["allowed"])==ad,"recorded-error-arithmetic")
  errors.append(float(error))
 return errors
try:
 q=read("results/QUALIFICATION.json");run=read("RUN_RECEIPT.json")
 rog=read("ROG_RUN_RECEIPT.json");artifact=read("ARTIFACT_REVIEW.json")
 check(q["schema"]=="hepta.ndu-implicit-autograd-qualification.v3" and q["stage"]=="complete","schema-stage")
 check(q["passed"] is True,"reported-success")
 members=artifact["public_members"]
 check(len(members)==36 and artifact["packet_source_count"]==13,"public-member-count")
 zpath=Path(artifact["original_public_zip"]["path"]);zraw=zpath.read_bytes()
 check(identify(zraw)=={k:artifact["original_public_zip"][k] for k in ("bytes","sha256")},"original-zip-identity")
 with zipfile.ZipFile(zpath) as z:
  names=z.namelist()
  check(len(names)==len(set(names))==36 and set(names)==set(members),"zip-members")
  check(z.testzip() is None,"original-zip-CRC")
  for name,meta in members.items():
   check(not Path(name).is_absolute() and ".." not in Path(name).parts,"member-path")
   expected={k:meta[k] for k in ("bytes","sha256")}
   for raw in ((ROOT/name).read_bytes(),Path(meta["original_path"]).read_bytes(),z.read(name)):
    check(identify(raw)==expected,"three-way-member-identity:"+name)
 frozen=read("sources/SOURCE_FREEZE_V3.json")
 check(report["reviewed_files"]["sources/SOURCE_FREEZE_V3.json"]["sha256"]=="05897b266551f644742b2bd8fa36ef3d8cc7d8363d1f8b6f117c04183f12b6da","reviewed-freeze")
 before=read("results/SOURCE_BEFORE.json");after=read("results/SOURCE_AFTER.json")
 check(before==after==frozen["files"] and len(before)==6,"six-source-pre-post")
 check(run["source_before"]==run["source_after"] and len(run["source_before"])==13,"thirteen-packet-pre-post")
 for name,meta in run["source_before"].items():
  check(identify((ROOT/"sources"/name).read_bytes())==meta,"source-packet:"+name)
 check(read("results/GATES.json")==GATES,"unchanged-gates")
 env=read("results/ENVIRONMENT.json")
 check(q["environment"]==env,"environment-binding")
 check(env["affinity"]==[0] and env["process_rlimit_as"]==[17179869184]*2,"actual-affinity-AS")
 check(env["torch"]=="2.9.1+cpu" and env["torch_threads"]==env["interop_threads"]==1 and env["seed"]==2991,"torch-invocation")
 check(env["torch_git_version"]=="5811a8d7da873dd699ff6687092c225caffcf1bb" and bool(env["torch_build_config"]),"build-evidence")
 check(env["whole_tree_memory_limit_claim"] is False and rog["aggregate_enforcement_observed"] is False,"AS-not-aggregate")
 check(run["scientific_execution_attempts"]==rog["science_attempts"]==1 and rog["scientific_reruns"]==0,"one-scientific-attempt")
 s=run["supervision"]
 check(s["scientific_exit_code"]==0 and not s["scientific_timeout"] and s["scientific_seconds"]<240,"outer-scientific-deadline")
 check(s["complete_tree_quiescent"] and s["cleanup"]["complete"] and not s["leader_left_descendants"],"tree-cleanup")
 check(s["subreaper_readback"] and run["whole_tree_quiescent_before_artifact_io"],"quiescence-before-read")
 check(q["elapsed_seconds"]<180 and rog["authoritative_exit_code"]==0 and rog["output_complete"] and rog["output_durable"],"actual-completion")
 names=["nonuniform_joint","zero_risk_coefficient","small_delta_unequal_support","large_delta","zero_variance","single_atom","maximum_atom_count"]
 atoms=[3,4,4,2,3,1,64]
 check([x["name"] for x in q["single_cases"]]==names,"seven-fixed-cases")
 base=dict(delta=1.0,rho=0.02,lam=0.005,beta=0.1,bound=4.0,rate_bound=0.02)
 profiles=[base,dict(base,beta=0.0),dict(base,delta=.001,rho=.2,lam=.05,beta=.25,rate_bound=.05),
  dict(base,delta=4.,rho=.5,lam=.1,beta=.2,rate_bound=.1),base,dict(base,lam=0.),base]
 data=[
  ([-.2,-1.1,-3.],[.4,-.3,.1],-.012),([-.3,-.8,-1.7,-3.2],[.1,.3,-.5,.7],-.009),
  ([-.1,-.5,-2.,-3.8],[3.1,-3.1,1.,-1.],-.021),([-.7,-2.3],[.1,-.2],-.04),
  ([-1.,-1.,-1.],[.1,-.2,.3],-.01),([-1.2],[.7],-.007),
  ([-.2-3.5*i/63 for i in range(64)],[(i-31.5)/8 for i in range(64)],-.011)]
 values=[];gradients=[];case_summary=[];reference_atoms=[]
 for index,(row,n,profile,inputs) in enumerate(zip(q["single_cases"],atoms,profiles,data)):
  check(row["atoms"]==n and row["profile"]==profile and row["status"]=="complete","case-shape-profile")
  check(row["inputs"]==dict(y=inputs[0],logits=inputs[1],rate=inputs[2]),"frozen-case-input")
  check(read("results/case_"+row["name"]+".json")==row,"case-checkpoint")
  ve=compare_rows(row,"value",2e-12,0.0);ge=compare_rows(row,"derivatives",2e-10,2e-9)
  check(len(ve)==1 and len(ge)==2*n+1,"component-count")
  check(row["gradcheck"]==(True if index<6 else None),"gradcheck-case-selection")
  dy=list(map(Fraction.from_float,row["actual_derivatives"][:n]))
  dl=list(map(Fraction.from_float,row["actual_derivatives"][n:2*n]))
  bound=Fraction.from_float(1/(1+profile["delta"]*(profile["rho"]-profile["lam"]))+2e-13)
  check(min(dy)>=-Fraction.from_float(2e-13) and sum(dy)<=bound,"actual-continuation-mass")
  check(abs(sum(dl))<=Fraction.from_float(2e-13),"actual-softmax-tangent")
  check(row["monotonicity_mass_and_tangent_passed"] is True,"recorded-mass-tangent")
  values+=ve;gradients+=ge;reference_atoms += [n]*(4*n+3)
  case_summary.append(dict(name=row["name"],atoms=n,gradient_components=len(ge),
   max_value_error=max(ve),max_gradient_error=max(ge),gradcheck=row["gradcheck"]))
 shared=q["shared"]
 check(shared["stages"]==3 and shared["shared_parameters"]==3 and shared["theta"]==[.2,-.15,.1]
       and shared["profile"]==base and shared["status"]=="complete","shared-input-chain")
 check(read("results/shared_parameter_chain.json")==shared,"shared-checkpoint")
 values+=compare_rows(shared,"value",2e-12,0.0)
 gradients+=compare_rows(shared,"derivatives",2e-10,2e-9)
 check(len(shared["derivatives"])==3 and shared["gradcheck"] is True
       and shared["continuation_probability_rate_paths_all_present"],"shared-gradcheck")
 reference_atoms += [3,2,2]*7
 dep=q["dependence"];check(read("results/dependence.json")==dep,"dependency-checkpoint")
 check(dep["detached_probability_gradient"] is None and dep["disconnected_content_gradient"] is None,"actual-disconnection")
 pgrad=dep["full_probability_gradient"]
 check(len(pgrad)==2 and all(map(finite,pgrad)) and max(map(abs,pgrad))>1e-3,"actual-probability-dependence")
 check(abs(sum(map(Fraction.from_float,pgrad)))<=Fraction.from_float(2e-13),"probability-tangent")
 check(dep["probability_gradient_maximum"]==max(map(abs,pgrad)) and dep["status"]=="complete","dependency-maximum")
 negatives=q["negative_cases"];check(read("results/negative_cases.json")==negatives,"negative-checkpoint")
 expected_names=["float32","positive_continuation","nonfinite_logits","positive_rate","too_many_atoms",
  "rounded_beta_bound","rounded_rate_bound","second_order_unsupported",
  "finite_upstream_product_overflow","diagnostic_trace_bound"]
 expected_types=["ValueError"]*7+["RuntimeError","ArithmeticError","RuntimeError"]
 check([x["name"] for x in negatives]==expected_names,"fixed-ten-negatives")
 for row,etype,count in zip(negatives,expected_types,[1,1,1,1,1,0,0,2,2,0]):
  check(row["error_type"]==row["expected_error_type"]==etype and row["rejected"] is True
        and row["status"]=="complete" and row["trace_records_added"]==count,"negative-actual-path")
 overflow,limited=negatives[-2:]
 check(overflow["error"]=="non-finite input gradient" and overflow["intended_backward_overflow_passed"],"overflow-exact-error")
 check([(x["phase"],x["status"]) for x in overflow["actual_core_rows"]]==
       [("forward","SUCCEEDED"),("backward","FAILED")],"overflow-forward-success-backward-failure")
 check(overflow["actual_core_rows"]==q["core_trace"][-2:],"overflow-global-trace-binding")
 check(limited["error"]=="bounded diagnostic trace exhausted" and limited["forward_attempts"]==2
       and limited["intended_limit_rejection_passed"] and limited["rejected_before_second_trace_row"],"trace-cap-two-attempts")
 check(len(limited["separate_trace"])==1 and limited["separate_trace"][0]["phase"]=="forward"
       and limited["separate_trace"][0]["status"]=="SUCCEEDED","trace-cap-one-success-row")
 core=q["core_trace"];phase_counts=collections.Counter()
 check(len(core)==q["core_trace_records"]==185 and len(core)<=4096,"actual-core-row-count")
 for row in core:
  phase_counts[(row["phase"],row["status"])]+=1
  check(row["phase"] in ("forward","backward") and row["status"] in ("SUCCEEDED","FAILED"),"core-terminal-row")
  if row["status"]=="SUCCEEDED":
   check(1<=row["atoms"]<=64,"core-atoms")
   if row["phase"]=="forward":
    check(row["scalar_iterations"]==80 and finite(row["residual"]) and 0<=row["residual"]<=2e-12,"actual-core-residual")
   else:
    check(row["scalar_iterations"]==0 and finite(row["continuation_mass"]) and finite(row["logit_gradient_sum"]),"actual-backward-row")
  else:check(row["scalar_iterations"]==0 and row["error_type"] in ("ValueError","ArithmeticError"),"actual-core-failure")
 check(phase_counts[("forward","FAILED")]==5 and phase_counts[("backward","FAILED")]==1,"six-expected-core-failures")
 refs=q["reference_trace"]
 check(len(refs)==len(reference_atoms)==366,"independent-root-count")
 for row,n in zip(refs,reference_atoms):
  check(row["atoms"]==n and row["iterations"]==320 and row["status"]=="SUCCEEDED","reference-row-count-order")
  residual=Decimal(row["residual"])
  check(residual.is_finite() and 0<=residual<=Decimal("1e-85"),"independent-recorded-residual")
 counts=dict(algebraic_cases=7,gradient_components_compared=len(gradients),scalar_values_compared=len(values),
  torch_gradcheck_cases=sum(x["gradcheck"] is True for x in q["single_cases"])+int(shared["gradcheck"]),
  independent_reference_roots=len(refs),negative_cases_passed=len(negatives),shared_stages=3,
  model_calls=0,native_calls=0,parameter_updates=0)
 check(counts==run["preserved_counts"]==artifact["counts"],"independent-aggregate-counts")
 for name,value in counts.items():check(q[name]==value,"report-count:"+name)
 check(q["real_hcsn_content_training_performed"] is False and q["full_gradient_error_theorem_claim"] is False,"scope-flags")
 for name,meta in report["reviewed_files"].items():
  check(identify((ROOT/name).read_bytes())==meta,"audit-readback-stability")
 report.update(passed=True,counts=counts,case_summary=case_summary,
  max_value_absolute_error=max(values),max_gradient_absolute_error=max(gradients),
  maximum_recorded_reference_residual=str(max(Decimal(x["residual"]) for x in refs)),
  core_trace_counts={phase+"/"+status:count for (phase,status),count in phase_counts.items()},
  probability_gradient=pgrad,overflow_and_trace_cap_exact_paths=True,
  source_files=6,packet_files=13,public_members=36,actual_resource_scope=run["resources"],
  actual_scientific_seconds=q["elapsed_seconds"],actual_supervision_seconds=s["scientific_seconds"],
  limitation="Independent audit of original recorded numbers, trace paths, thresholds, identities and resources; no independent rerun of Torch, roots or build. Recorded residual/finite-difference agreement is not a full floating-point training error bound.")
except BaseException as error:
 report.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
finally:
 report["audit_seconds"]=time.perf_counter()-began
 raw=(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
 with (OUT/"REVIEW.json").open("xb") as h:h.write(raw);h.flush();os.fsync(h.fileno())
 print(json.dumps(dict(path=str(OUT/"REVIEW.json"),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
  passed=report["passed"],checks=report["checks"],counts=report.get("counts"),error=report.get("error"),
  max_value_absolute_error=report.get("max_value_absolute_error"),max_gradient_absolute_error=report.get("max_gradient_absolute_error"))))
 if not report["passed"]:raise SystemExit(1)
