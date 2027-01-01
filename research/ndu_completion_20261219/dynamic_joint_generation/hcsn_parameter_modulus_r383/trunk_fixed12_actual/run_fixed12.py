"""Independent fixed12 bound execution on already accepted exact norm files."""
import hashlib,json,os,re,resource,sys,time
from fractions import Fraction as Q
from pathlib import Path
ROOT=Path(__file__).resolve().parent
resource.setrlimit(resource.RLIMIT_CPU,(60,65))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
CB=(ROOT/"INPUT_CONTRACT.json").read_bytes()
if len(sys.argv)!=2 or hashlib.sha256(CB).hexdigest()!=sys.argv[1]:raise ValueError("frozen owner contract")
CONTRACT=json.loads(CB)
START=time.monotonic()
report={"schema":"hepta.hcsn.trunk-fixed12.actual-owner.v1","status":"STARTED","before":{},"after":{},
        "checks_attempted":0,"checks_passed":0,"first_error":None,"after_errors":[],"retention_errors":[],
        "new_model_calls":0,"new_provider_calls":0,"new_H_calls":0,"new_norm_extractions":0,
        "old_modulus_calls":0,"new_private_weight_word_reads":0,"output_bytes":0,"outputs":[]}
journal={}
primary=None
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def filepin(name):return pin((ROOT/name).read_bytes())
def check(ok,message):
 report["checks_attempted"]+=1
 if not ok:raise AssertionError(message)
 report["checks_passed"]+=1
def decode(x):
 if type(x) is list:
  if len(x)==2 and all(type(t) is str and re.fullmatch(r"-?[0-9]+",t) for t in x):
   q=Q(int(x[0]),int(x[1]))
   check([str(q.numerator),str(q.denominator)]==x,"canonical original exact rational")
   return q
  return [decode(v) for v in x]
 if type(x) is dict:return {k:decode(v) for k,v in x.items()}
 return x
def close(fd,error,label):
 try:os.close(fd)
 except BaseException as second:
  if error is None:raise
  report["retention_errors"].append({"phase":label,"type":type(second).__name__,"message":str(second)})
  error.add_note(label+": "+repr(second))
def write(name,raw):
 if "/" in name or name in (".","..") or len(raw)>4194304 or report["output_bytes"]+len(raw)>12582912:
  raise ValueError("fixed physical output budget")
 row={"name":name,**pin(raw),"status":"OPENING","written":0};report["outputs"].append(row)
 fd=os.open(ROOT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);error=None
 try:
  view=memoryview(raw)
  while view:
   n=os.write(fd,view)
   if n<=0:raise OSError("write progress")
   row["written"]+=n;view=view[n:]
  os.fsync(fd)
 except BaseException as exc:error=exc;raise
 finally:close(fd,error,"file_close")
 fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);error=None
 try:os.fsync(fd)
 except BaseException as exc:error=exc;raise
 finally:close(fd,error,"directory_close")
 if (ROOT/name).read_bytes()!=raw:raise ValueError("complete output readback")
 row["status"]="COMPLETE_FULL_READBACK";report["output_bytes"]+=len(raw)
 return {"name":name,**pin(raw)}
def asjson(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def qwire(q):return {"numerator_hex":hex(q.numerator),"denominator_hex":hex(q.denominator)}
try:
 for name,wanted in CONTRACT["files"].items():
  report["before"][name]=filepin(name);check(report["before"][name]==wanted,"before "+name)
 report["interpreter_before"]=pin(Path(sys.executable).resolve().read_bytes())
 check(report["interpreter_before"]==CONTRACT["interpreter"],"native interpreter")
 write("START.json",asjson({"schema":report["schema"],"status":"STARTED","contract_sha256":sys.argv[1],"files":report["before"]}))
 admission=json.loads((ROOT/"NATIVE_NORM_INPUT_ADMISSION.json").read_bytes())
 native=json.loads((ROOT/"NATIVE_PORTABLE_RESULT.json").read_bytes())
 lineage=json.loads((ROOT/"PORTABLE_VERIFICATION_LINEAGE.json").read_bytes())
 check(admission["native_successor"]["result"]==filepin("NATIVE_PORTABLE_RESULT.json"),"exact independent original acceptance")
 check(admission["native_successor"]["lineage"]["bytes"]==filepin("PORTABLE_VERIFICATION_LINEAGE.json")["bytes"] and
       admission["native_successor"]["lineage"]["sha256"]==filepin("PORTABLE_VERIFICATION_LINEAGE.json")["sha256"],"exact lineage original")
 check(native["status"]=="PASS" and native["predicates_attempted"]==native["predicates_passed"]==191173 and
       native["inputs_before"]==native["inputs_after"] and len(native["inputs_before"])==16 and
       not native["source_after_errors"],"accepted saved-word verification")
 check(native["source_before"]==native["source_after"]==lineage["native_successor"]["source_unchanged"] and
       native["input_contract"]==lineage["native_successor"]["input_contract_unchanged"],"same verifier and input contract")
 check(native["original_normal_collection_complete"] is False and
       lineage["collection_status"]["normal_outputs_verified"]==20 and
       lineage["collection_status"]["additional_original_adapter_cache_verified"]==5,"preserved collection scope")
 spec=json.loads((ROOT/"FIXED12_INPUTS.json").read_bytes())
 check(len(spec["cases"])==12 and spec["expected_if_all_complete"]["steps"]==465,"fixed12 menu")
 saved=[];norms=[];radii=(Q(0),Q(1,1<<24),Q(1,1<<32),Q(1,1<<40))
 for ordinal in range(4):
  name="PARAMETER_BOUNDS_%02d.private.json"%ordinal
  p=filepin(name);frozen=admission["four_norm_inputs"][ordinal]
  check(p=={k:frozen["artifact"][k] for k in ("bytes","sha256")} and
        p=={k:native["norm_runs"][ordinal]["artifact"][k] for k in ("bytes","sha256")} and
        p=={k:lineage["cross_interpreter_norms"][ordinal][k] for k in ("bytes","sha256")},"three-way exact original norm pin")
  row=decode(json.loads((ROOT/name).read_bytes()))
  check(row["ordinal"]==ordinal and row["radius"]==radii[ordinal] and row["status"]=="BOUNDS_COMPLETE","original radius/status")
  check(row["journal"]["status"]=="COMPLETE" and row["journal"]["words_completed"]==447888 and
        row["journal"]["bytes_verified"]==3583104 and len(row["norms"]["tensors"])==48,"original complete norm acceptance")
  check(set(row["results"])=={"T0","T1","T2"},"all old literal comparisons retained")
  saved.append(row);norms.append(row["norms"])
 sys.path.insert(0,str(ROOT))
 import fixed12_saved_norm_interface as interface
 import hcsn_trunk_tube as core
 report["interface_invocations_attempted"]=1
 result=interface.evaluate_fixed12((ROOT/"ORIGINAL_CONTEXT_BINDING.json").read_bytes(),tuple(norms),journal)
 report["interface_invocations_returned"]=1
 report["returned_summary"]=core.rational_hex_export(result)
 check(result["calls_started"]==result["calls_returned"]==12 and result["norm_identity_rows"]==576 and
       result["steps"]==465 and result["state_updates"]==930,"fixed actual counts")
 comparisons=[]
 for i,row in enumerate(journal["cases"]):
  frozen=spec["cases"][i];result=row["result"];old=saved[row["radius_index"]]["results"][row["fixture"]]
  check(row["id"]==frozen["id"] and row["radius"]==radii[row["radius_index"]] and
        row["valid_length"]==frozen["valid_length"] and row["read_budget"]==frozen["read_budget"],"unchanged original instance")
  error=result["output_error"];diameter=Q(1) if row["kind"]=="image" else Q(2)
  check(0<=error<=diameter and result["original_valid_mask_MSE_difference_bound"]>=error*(2*diameter-error),"outward original MSE implication")
  check(result["literal_same_rate_contraction_upper"]<1 and result["time_minimum_real_lift"]>=Q(1,20) and
        result["time_minimum_real_lift"]+result["time_span_real_lift"]==1-Q(3,1<<56),"contraction and literal duration")
  old_literal=old["literal_real_source_pair_output_bound"]
  comparison="LESS" if error<old_literal else "EQUAL" if error==old_literal else "GREATER"
  comparisons.append({"id":row["id"],"old_literal":qwire(old_literal),"new_literal":qwire(error),
       "relation":comparison,"new_saturated":error==diameter,"source_targets_equal":True})
  for step in row["candidate_journal"]["steps"]:
   for layer in ("layer0","layer1"):
    item=step[layer]
    check(item["after"]>=0 and item["after"]<=result["literal_boundary_excursion"]*2+1+Q(1,1<<128),"bounded outward state trace")
    check(item["literal_branch_forcing"]==2*core.J,"unresolved literal branch retained")
   check(step["normalization"]["mode"]=="GLOBAL" and not step["normalization"]["baseline_FP_bridge_assumed"],"no missing FP premise")
 check("torch" not in sys.modules,"no Torch import")
 report["comparisons"]=comparisons
 report["status"]="PASS_PENDING_AFTER_AND_RETENTION"
except BaseException as error:
 primary=error;report["first_error"]={"type":type(error).__name__,"message":str(error)}
finally:
 for name,wanted in CONTRACT["files"].items():
  try:
   report["after"][name]=filepin(name)
   if report["after"][name]!=wanted:raise RuntimeError("fixed input changed")
  except BaseException as error:report["after_errors"].append({"name":name,"type":type(error).__name__,"message":str(error)})
 try:
  report["interpreter_after"]=pin(Path(sys.executable).resolve().read_bytes())
  if report["interpreter_after"]!=CONTRACT["interpreter"] or (ROOT/"INPUT_CONTRACT.json").read_bytes()!=CB:raise RuntimeError("interpreter/contract changed")
 except BaseException as error:report["after_errors"].append({"name":"interpreter/contract","type":type(error).__name__,"message":str(error)})
 try:
  def freeze(value):
   if type(value) is Q:return qwire(value)
   if type(value) is dict:return {k:freeze(v) for k,v in value.items()}
   if type(value) in (tuple,list):return [freeze(v) for v in value]
   if value is None or type(value) in (int,bool,str):return value
   raise TypeError("exact journal value")
  body=asjson(freeze(journal))
  if len(body)>8388608:raise ValueError("complete fixed12 journal exceeds declared 8MiB")
  parts=[write("TRACE%02d.private.jsonpart"%i,body[i*4194304:(i+1)*4194304]) for i in range((len(body)+4194303)//4194304)]
  report["complete_trace"]={"whole":pin(body),"parts":parts}
 except BaseException as error:
  report["retention_errors"].append({"phase":"full_trace","type":type(error).__name__,"message":str(error)})
  if primary is None:primary=error
 report["status"]="PASS" if report["status"]=="PASS_PENDING_AFTER_AND_RETENTION" and not report["first_error"] and not report["after_errors"] and not report["retention_errors"] else "FAILED"
 report["elapsed_microseconds"]=int((time.monotonic()-START)*1000000)
 result_receipt=None
 try:
  body=asjson(report)
  if len(body)>1048576:raise ValueError("result 1MiB cap")
  result_receipt=write("RESULT.private.json",body)
 except BaseException as error:
  report["status"]="FAILED";report["retention_errors"].append({"phase":"final_result","type":type(error).__name__,"message":str(error)})
  if primary is None:primary=error
 summary={"status":report["status"],"first_error":report["first_error"],"retention_errors":report["retention_errors"],
          "checks_passed":report["checks_passed"],"checks_attempted":report["checks_attempted"],
          "calls_started":journal.get("calls_started",0),"calls_returned":journal.get("calls_returned",0),
          "result":result_receipt,"trace":report.get("complete_trace")}
 try:print(json.dumps(summary,sort_keys=True),flush=True)
 except BaseException as error:
  if primary is None:primary=error
  try:os.write(2,(json.dumps(summary,sort_keys=True)+"\n").encode())
  except BaseException:pass
if primary is not None:raise primary
if report["status"]!="PASS":raise SystemExit(1)
