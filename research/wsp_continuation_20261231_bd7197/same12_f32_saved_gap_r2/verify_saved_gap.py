"""Post-analysis of immutable saved objectives; no new candidate or model calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import time
from fractions import Fraction

INPUTS = {
 "endpoint": ("private_inputs/DIRECT_ENDPOINT_OBJECTIVE.private.json",20710,"5cd1b9a1a43b3f2bb61f39d66dfd0eb493eb5dc3f96e19a31f26fe5702abf94d"),
 "kkt": ("private_inputs/DIRECT_DENSE_KKT.private.json",596533,"8690aaded2cc68bd8da196b8978bf0d7809d2b3f4859c8f30dbccc4124f0f4d2"),
 "domain": ("private_inputs/SHARED_DOMAIN.private.json",720715,"e6c59ffb0130aed16686c2a3dda92e7b9f28e1f4c75affd8e4912b7a6d48d69b"),
 "objective": ("private_inputs/SHARED_OBJECTIVE.private.json",429437,"586a5117d004f3f64ae57ef99e2416d8f9d86e08855463f07acb4788ac49d3bc"),
 "incumbent": ("private_inputs/DIRECT_F32_OBJECTIVE.private.json",1601,"3785bbff8a33d1cf4fdc6c6fa9c1e83e6c4669b711779d49cb72fcaa86208551"),
 "selected_result": ("actual_once/FINITE_RESULT.private.json",237368,"559d48f7a7e2fa6b72aecba5dfe6786fa87a60eff5105852db9e1c144c25d559"),
 "selected_payload": ("actual_once/SELECTED.f32le",384,"7bf6f2e60462b968fec60f287e8fa0006353f5cf2fa8647264ea6d676afc588b"),
}
def need(value, message):
 if not value: raise ValueError(message)
def read_bound(root, item):
 name,size,digest=item
 fd=os.open(root/name,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd)
  need(stat.S_ISREG(before.st_mode) and before.st_size==size,"INPUT_SIZE")
  chunks=[];remaining=size+1
  while remaining:
   block=os.read(fd,min(remaining,65536))
   if not block: break
   chunks.append(block);remaining-=len(block)
  raw=b"".join(chunks);after=os.fstat(fd)
  need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
       (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"INPUT_VERSION")
 finally: os.close(fd)
 need(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,"INPUT_SHA")
 return raw
def pairs(items):
 result={}
 for key,value in items:
  need(key not in result,"DUPLICATE_JSON");result[key]=value
 return result
def parse(raw):
 return json.loads(raw,object_pairs_hook=pairs,parse_float=lambda value:value,
   parse_constant=lambda value:(_ for _ in ()).throw(ValueError(value)))
def rational(value):
 need(type(value) is dict and set(value)=={"numerator_hex","denominator_hex"},"RATIONAL_SHAPE")
 n=int(value["numerator_hex"],16);d=int(value["denominator_hex"],16)
 need(d>0,"POSITIVE_DENOMINATOR")
 return Fraction(n,d)
def wire(value):
 return {"numerator_hex":format(value.numerator,"x"),"denominator_hex":format(value.denominator,"x")}
def save(path,value):
 raw=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
 with path.open("xb") as output:
  output.write(raw);output.flush();os.fsync(output.fileno())
 need(path.read_bytes()==raw,"OUTPUT_READBACK")
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--case",type=Path,required=True)
 parser.add_argument("--output",type=Path,required=True)
 args=parser.parse_args()
 resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
 resource.setrlimit(resource.RLIMIT_CPU,(5,6))
 started=time.monotonic();cpu_started=time.process_time()
 root=args.case.resolve(strict=True);output=args.output
 need(output.is_absolute() and not output.exists(),"FRESH_OUTPUT")
 output.mkdir(mode=0o700)
 save(output/"INTENT.json",{"operation":"saved_exact_objective_gap",
   "new_solver_calls":0,"new_candidates":0,"model_or_consumer_calls":0,
   "target_module_imports":0,"original_full_KKT_audit_reused":True})
 raw={name:read_bound(root,item) for name,item in INPUTS.items()}
 endpoint=parse(raw["endpoint"]);kkt=parse(raw["kkt"])
 incumbent=parse(raw["incumbent"]);selected=parse(raw["selected_result"])
 need(endpoint["rowwise_equals_expanded"] is True and incumbent["rowwise_equals_expanded"] is True
      and endpoint["NDU_or_financial_reward"] is False
      and incumbent["NDU_or_financial_reward"] is False,"SAME_TRAIN_OBJECTIVE_SCOPE")
 need(endpoint["point"]==kkt["point"],"SAVED_ENDPOINT_KKT_POINT")
 physical=selected["independent_physical_check"]
 need(selected["status"]=="COMPLETED_FINITE_SET_ONLY"
      and selected["counts"]["candidates_completed"]==162
      and selected["same_original379_domain"] is True
      and selected["original_old48_fixed"] is True
      and selected["original_parent_budget_4"] is True
      and physical["full379_pass"] is True and physical["old48_bit_equal"] is True
      and len(physical["all379_slacks"])==379
      and selected["exact_objective"]==physical["exact_objective"]
      and selected["selected_payload_sha256"]==INPUTS["selected_payload"][2],
      "COMPLETED_SAME_DOMAIN_PHYSICAL_RESULT")
 lower=rational(endpoint["objective_value"]);upper=rational(selected["exact_objective"])
 previous=rational(incumbent["objective_value"]);gap=upper-lower
 strict_upper=Fraction(9,2000000000)
 need(0<=gap<strict_upper and upper<previous,"EXACT_ORDER_AND_GAP")
 for name,item in INPUTS.items():
  need(read_bound(root,item)==raw[name],"AFTER_BYTES")
 result={
  "schema":"hepta.same12.saved-f32-gap.v1","status":"EXACT_SAVED_GAP_BOUND_PASS",
  "input_bindings":{name:{"relative_path":item[0],"bytes":item[1],"sha256":item[2]} for name,item in INPUTS.items()},
  "continuous_lower_bound":wire(lower),"selected_upper_bound":wire(upper),
  "incumbent_objective":wire(previous),"exact_gap":wire(gap),
  "strict_gap_upper_bound":{"numerator":9,"denominator":2000000000},
  "selected_reduction_from_incumbent":wire(previous-upper),
  "display_only":{"continuous_lower":float(lower),"selected":float(upper),
    "incumbent":float(previous),"gap":float(gap),"relative_reduction":float((previous-upper)/previous)},
  "theorem_scope":"Original fixed12/379 polytope and fixed-old48 feasible F32 family: 0 <= J_selected-min_F32 J <= J_selected-J_continuous < 9/2000000000.",
  "prior_exact_continuous_KKT_audit_is_a_required_premise":True,
  "new_numeric_KKT_check":False,"f32_exact_optimizer_claimed":False,
  "new_consumer_or_holdout_evaluation":False,"full_NDU_or_financial_return_claim":False,
  "counts":{"opaque_input_bytes_per_full_pass":sum(item[1] for item in INPUTS.values()),
    "full_byte_passes":2,"complete_JSON_carriers_parsed":4,"saved_objective_rationals_decoded":3,
    "new_solver_calls":0,"new_candidate_evaluations":0,"model_or_consumer_calls":0},
  "wall_seconds_before_save":time.monotonic()-started,"CPU_seconds_before_save":time.process_time()-cpu_started}
 digest=save(output/"EXACT_GAP_RESULT.private.json",result)
 directory=os.open(output,os.O_DIRECTORY);os.fsync(directory);os.close(directory)
 print(json.dumps({"status":result["status"],"result":digest,"display_only":result["display_only"],
                   "strict_gap_upper_bound":result["strict_gap_upper_bound"]}))
 return 0
if __name__=="__main__":
 raise SystemExit(main())
