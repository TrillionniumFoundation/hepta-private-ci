"""Independent retained-artifact review; no production or physics import."""
from decimal import Decimal, localcontext
import hashlib,json
from pathlib import Path
import numpy as np
ROOT=Path("/workspace/scratch/418b8fb2f8fc/recovery")
PACKAGE=ROOT/"code_audit/finite_actor_realization_20261225"
RESULTS=PACKAGE/"results/first_v1"
SOURCE="7e398fcff2f51a0e820b716eff89818518f7cb83b9d118d3fcfdcf67597b880f"
QUAL="e8de345618808607341670a2c1047bb2bfaf0fdd3c5211fabcf5304ec8bd3f67"
ARRAY="4a2faef44931a673bc6f9b8dac7f634c1b27a34cae5c33e18f869465af6752f6"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(PACKAGE/"SOURCE_MANIFEST.json")==SOURCE
assert sha(RESULTS/"QUALIFICATION.json")==QUAL
assert sha(RESULTS/"RETAINED_ARRAYS.npz")==ARRAY
manifest=json.loads((PACKAGE/"SOURCE_MANIFEST.json").read_bytes())
for name,item in manifest["execution_files"].items():assert sha(PACKAGE/name)==item["sha256"]
for name,digest in manifest["reference_files"].items():assert sha(PACKAGE/name)==digest
artifacts=json.loads((RESULTS/"RESULT_MANIFEST.json").read_bytes())
for name,item in artifacts.items():
 assert sha(RESULTS/name)==item["sha256"] and (RESULTS/name).stat().st_size==item["bytes"]
q=json.loads((RESULTS/"QUALIFICATION.json").read_bytes())
assert q["passed"] and q["source_before"]==q["source_after"]
assert q["changed_blocks"]==["actor_w","actor_b"]
with np.load(RESULTS/"RETAINED_ARRAYS.npz",allow_pickle=False) as a:
 assert len(a.files)==347
 keys=sorted(k.removeprefix("selected_parameter_") for k in a.files if k.startswith("selected_parameter_"))
 changed=[k for k in keys if not np.array_equal(a["selected_parameter_"+k],a["finite_parameter_"+k])]
 assert len(keys)==9 and changed==["actor_b","actor_w"]
 assert a["finite_parameter_actor_w"].shape==(15,3) and np.all(a["finite_parameter_actor_w"]==0)
 assert np.array_equal(a["finite_parameter_actor_b"],q["actual_f64_bias"])
 old=PACKAGE.parent/"weighted_root_control_20261225/results/local_public_synthetic_v1/RETAINED_ARRAYS.npz"
 with np.load(old,allow_pickle=False) as original:
  for k in keys:assert np.array_equal(a["selected_parameter_"+k],original["candidate_2_parameter_"+k])
  for k in ("observed","mean","visible_kernel_weight","visible_kernel_bias","target_map_weight","target_map_bias","target_labels","target_templates"):
   assert np.array_equal(a[k],original[k])
 state_keys=[k for k in a.files if k.startswith("runtime_") and k.endswith("_state")]
 assert all(a[k].shape==(1,400) and np.isfinite(a[k]).all() for k in state_keys)
records=q["replay"]["records"]
assert len(records)==42
with localcontext() as context:
 context.prec=120
 D=Decimal.from_float
 context_mass=[Decimal(0),Decimal(0)]
 moment,gross,work=Decimal(0),Decimal(0),Decimal(0)
 pi=list(map(D,q["constant_actual_action_probability"]))
 mass_errors=[]
 for row in records:
  path,kernels=row["path"],row["actual_selected_kernel_probabilities"]
  assert len(path)==len(kernels)==row["depth"]
  assert row["work_units"]==4+18*len(path) and row["remaining_units"]==40-row["work_units"]
  mass=Decimal(1)
  for (action,sign),(actual_action,p) in zip(path,kernels):
   assert action==actual_action and action in (1,2) and sign in (-1,1)
   mass*=pi[action]*(D(p) if sign==1 else 1-D(p))
  if len(path)<2:mass*=pi[0]
  context_mass[row["context"]]+=mass
  mass_errors.append(abs(mass-D(row["mass"])))
  moment+=mass*(-4*D(row["external_net_terminal_ce"])).exp()/2
  gross+=mass*(-4*D(row["original_terminal_ce"])).exp()/2
  work+=mass*row["work_units"]/2
 assert max(mass_errors)<Decimal("2e-15")
 assert all(abs(m-1)<Decimal("2e-15") for m in context_mass)
 metrics={"external_moment":moment,"external_net_ce":-moment.ln()/4,"gross_terminal_ce":-gross.ln()/4,"mean_work":work}
 errors={k:abs(v-D(q["actual_path_metrics"][k])) for k,v in metrics.items()}
 assert max(errors.values())<Decimal("2e-12")
 assert moment<D(q["original_anchor_metrics"]["external_moment"])-Decimal("1e-12")
result={"passed":True,"source_manifest_sha256":SOURCE,"qualification_sha256":QUAL,"retained_arrays_sha256":ARRAY,
"execution_files_checked":len(manifest["execution_files"]),"reference_files_checked":len(manifest["reference_files"]),
"result_artifacts_checked":len(artifacts),"unchanged_parameter_blocks":[k for k in keys if k not in changed],
"law_and_context_arrays_equal_original":True,"state_arrays_checked":len(state_keys),
"actual_paths_independently_integrated":42,"decimal_precision":120,
"integration_basis":"products of actual actor probabilities and recorded actually evaluated selected kernels",
"context_mass":list(map(str,context_mass)),"metrics":{k:str(v) for k,v in metrics.items()},
"maximum_path_mass_difference":str(max(mass_errors)),"metric_errors":{k:str(v) for k,v in errors.items()},
"static_review":"actor ownership, floor-reference position, target separation and lazy fee timing checked",
"original_physics_rerun":False,"neural_optimization_or_new_context_evaluation":False,
"recursive_ndu_reestimated_from_terminal_returns":False,"outward_rounded_machine_coverage":False}
out=Path(__file__).with_name("RUNTIME_INDEPENDENT_REVIEW.json")
with out.open("x") as stream:stream.write(json.dumps(result,indent=2)+"\n")
print(json.dumps({"passed":True,"path":str(out),"sha256":sha(out),"metric_errors":result["metric_errors"]}))

