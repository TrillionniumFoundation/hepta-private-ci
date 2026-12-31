ARCHIVE_PATH="/home/qian-qi/.local/state/hepta-compute/jobs/9cea8716e06aa7441e123e6d96f005c94855b018614300d91eaf703fbdaeed7b/outputs/artifacts/STATE_PROJECTION_CLOUD_RESULTS.zip"
RECEIPT_PATH="/home/qian-qi/.local/state/hepta-compute/jobs/9cea8716e06aa7441e123e6d96f005c94855b018614300d91eaf703fbdaeed7b/outputs/artifacts/STATE_PROJECTION_CLOUD_RECEIPT.json"
ARCHIVE_SHA="e61e25d46dd9bff4b879a25d77c46ece2ded6330fd5ff38c6e144b0696de4949"
RECEIPT_SHA="a86573b570ae0352524dd53fc4622906c7cd125ca4f523810d40fef08ea9e742"
SOURCE_COMMIT="d2c678e6e66b398bc44331cd86955f18296f04b5"
OUTPUT_PATH="/home/qian-qi/work/hcsn-audit-3c210f35677b/state_projection_d2c678/review"
import ast, collections, hashlib, io, json, math, pathlib, struct, time, zipfile
from fractions import Fraction
start=time.perf_counter()
archive=pathlib.Path(ARCHIVE_PATH)
raw=archive.read_bytes()
assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA
cloud_receipt_raw=pathlib.Path(RECEIPT_PATH).read_bytes()
assert hashlib.sha256(cloud_receipt_raw).hexdigest()==RECEIPT_SHA
cloud_receipt=json.loads(cloud_receipt_raw)
outer=zipfile.ZipFile(io.BytesIO(raw))
wrapper=json.loads(outer.read("CLOUD_WRAPPER.json"))
inner_raw=outer.read("science/STATE_PROJECTION_RESULTS.zip")
receipt=json.loads(outer.read("science/EXECUTION_RECEIPT.json"))
assert hashlib.sha256(inner_raw).hexdigest()==receipt["archive_sha256"]
inner=zipfile.ZipFile(io.BytesIO(inner_raw))
results_raw=inner.read("RESULTS.json")
results=json.loads(results_raw)
artifact_manifest=json.loads(inner.read("ARTIFACT_MANIFEST.json"))
review={"schema":"hepta.hcsn.state-projection-saved-arithmetic-review.v1",
 "source_commit":results["source_commit"],"execution_id":results["execution_id"],
 "archive_sha256":ARCHIVE_SHA,"new_financial_calls":0,"new_primitive_calls":0,
 "new_ODE_calls":0,"source_imports":0,"checks":{}}
members=[]
for name,entry in artifact_manifest.items():
 digest=hashlib.sha256(); total=0
 with inner.open(name) as handle:
  while True:
   block=handle.read(1<<20)
   if not block: break
   digest.update(block); total+=len(block)
 assert digest.hexdigest()==entry["sha256"] and total==entry["bytes"],name
 members.append({"name":name,"bytes":total,"sha256":digest.hexdigest()})
review["checks"]["all_inner_manifest_bytes"]=True
review["checks"]["outer_inner_identity"]=True
review["checks"]["source_identity"]=results["source_commit"]==SOURCE_COMMIT and results["source_sha256"]==wrapper["source_sha256"] or (
 results["source_commit"]==SOURCE_COMMIT and all(wrapper["source_sha256"].get(k)==v for k,v in results["source_sha256"].items()))
assert review["checks"]["source_identity"]
case_rows=[]; gates=[]
for name,case in results.get("cases",{}).items():
 cps=[]
 for cp in case.get("checkpoints",[]):
  if cp.get("status")!="completed": continue
  selected=Fraction(cp["selected_bound"]["exact"])
  observed=Fraction(cp["reference_error_upper"]["exact"])
  tol=Fraction(cp["tolerance"])
  split=Fraction(cp["split_bound"]["exact"]); defect=Fraction(cp["total_defect_bound"]["exact"])
  arithmetic=Fraction(cp["actual_arithmetic_error"]["exact"])
  assert selected==min(split,defect)
  assert (observed<=selected)==cp["reference_enclosed"]
  assert (selected<=tol)==cp["strict_bound_pass"]
  assert ((observed<=selected) and (selected<=tol))==cp["accepted"]
  gates.append(cp["accepted"])
  cps.append({"time":cp["time"],"accepted":cp["accepted"],"floating_count":cp["floating_count"],
   "selected_bound_upper":cp["selected_bound"]["upper"],"reference_error_upper":cp["reference_error_upper"]["upper"],
   "split_bound_upper":cp["split_bound"]["upper"],"defect_bound_upper":cp["total_defect_bound"]["upper"],
   "tail_bound_upper":cp["tail_bound"]["upper"],"cell_bound_upper":cp["cell_bound"]["upper"],
   "coefficient_bound_upper":cp["matrix_reward_bound"]["upper"],"arithmetic_upper":cp["actual_arithmetic_error"]["upper"],
   "tolerance":cp["tolerance"]})
 case_rows.append({"case":name,"status":case["status"],"accepted":case.get("accepted"),"checkpoints":cps,
  "floating_seconds":case.get("floating_seconds"),"integer_seconds":case.get("integer_seconds"),"audit_seconds":case.get("audit_seconds"),
  "steps":case.get("steps_completed"),"floating_terms":case.get("floating_dense_dot_terms"),
  "transition_integer_terms":case.get("transition_integer_terms"),"reward_integer_terms":case.get("reward_integer_terms")})
review["checks"]["saved_fraction_gate_arithmetic"]=True
review["all_36_scientific_gates"]=len(gates)==36 and all(gates)
review["checks"]["case_gate_flags_match"]=all(c.get("accepted")==all(p["accepted"] for p in c.get("checkpoints",[])) for c in case_rows)
kinds=collections.Counter(); statuses=collections.Counter(); seconds=collections.defaultdict(float)
event_count=0
with inner.open("REQUESTS.jsonl") as handle:
 for line in handle:
  event=json.loads(line)
  assert event["id"]==event_count
  event_count+=1; statuses[event["status"]]+=1
  if event["status"]!="rejected_before_work": kinds[event["kind"]]+=1
  seconds[event["kind"]]+=event.get("seconds",0.)
assert dict(kinds)==results["budget"]["counts"]
assert all(statuses[k]==v for k,v in results["request_status_counts"].items())
review["checks"]["all_request_counts_recomputed"]=True
review["request_events"]=event_count
review["operation_counts"]=dict(kinds); review["request_statuses"]=dict(statuses)
review["scope_seconds_nonadditive"]=dict(seconds)
npz=zipfile.ZipFile(io.BytesIO(inner.read("TABLES_AND_TRAJECTORIES.npz")))
def npy(name):
 data=npz.read(name)
 assert data[:6]==b"\x93NUMPY"
 major=data[6]
 width=2 if major==1 else 4
 length=struct.unpack("<H" if width==2 else "<I",data[8:8+width])[0]
 header=ast.literal_eval(data[8+width:8+width+length].decode("latin1"))
 assert not header["fortran_order"]
 return header,data[8+width+length:]
matrix_checks=[]
for name in sorted(npz.namelist()):
 if not name.endswith("__probability_counts.npy"): continue
 prefix=name[:-len("probability_counts.npy")]
 header,data=npy(name); shape=header["shape"]
 assert header["descr"]=="<u8" and len(shape)==2 and shape[0]==shape[1]
 integers=[x[0] for x in struct.iter_unpack("<Q",data)]
 m=shape[0]; D=1<<48
 assert len(integers)==m*m
 assert all(sum(integers[i*m:(i+1)*m])==D for i in range(m))
 fheader,fdata=npy(prefix+"probabilities.npy")
 assert fheader["shape"]==shape and fheader["descr"]=="<f8"
 floats=[x[0] for x in struct.iter_unpack("<d",fdata)]
 assert all(Fraction.from_float(f)==Fraction(n,D) for f,n in zip(floats,integers))
 matrix_checks.append({"model":prefix[:-2],"dimension":m,"exact_row_sums":True,"exact_float_conversion":True})
review["checks"]["saved_dyadic_matrices"]=len(matrix_checks)==6
review["matrix_checks"]=matrix_checks
review["checks"]["resource_contract"]=wrapper.get("resource_contract_verified") is True
review["checks"]["scientific_receipt_agreement"]=(wrapper.get("science_acceptance")==results.get("acceptance")
 and wrapper.get("final_receipt")==receipt and cloud_receipt["wrapper"]==wrapper)
review["checks"]["single_child_attempt"]=wrapper.get("child_attempts")==1 and not wrapper.get("hard_timeout_triggered")
review["scientific_acceptance"]=results["acceptance"]; review["final_receipt_acceptance"]=receipt["acceptance"]
review["wrapper_acceptance"]=wrapper["accepted"]
review["cases"]=case_rows
review["models"]=results["models"]; review["bound_tables"]=results["bound_tables"]
review["science_seconds"]=results["science_seconds"]; review["peak_rss_bytes"]=results.get("peak_rss_bytes")
review["versions"]=results["versions"]; review["gaussian"]=results.get("gaussian")
review["array_payload_bytes"]=results.get("array_payload_bytes")
review["wrapper_seconds_before_archive"]=results.get("wrapper_seconds_before_archive")
review["final_receipt"]=receipt;review["cloud_receipt"]=cloud_receipt
review["archive_members"]=members
review["read_only_review_seconds"]=time.perf_counter()-start
out=pathlib.Path(OUTPUT_PATH);out.mkdir(parents=True,exist_ok=True)
for name,data in (("SAVED_ARITHMETIC_REVIEW.json",json.dumps(review,ensure_ascii=False,indent=2).encode()+b"\n"),
 ("CLOUD_WRAPPER.json",outer.read("CLOUD_WRAPPER.json")),("CLOUD_RECEIPT.json",cloud_receipt_raw),
 ("EXECUTION_RECEIPT.json",outer.read("science/EXECUTION_RECEIPT.json")),("RESULTS.json",results_raw),
 ("ARTIFACT_MANIFEST.json",inner.read("ARTIFACT_MANIFEST.json"))):
 path=out/name
 if path.exists() and path.read_bytes()!=data: raise RuntimeError("Review output conflict "+name)
 path.write_bytes(data)
brief={"review_path":str(out/"SAVED_ARITHMETIC_REVIEW.json"),
 "scientific_acceptance":results["acceptance"],"final_receipt_acceptance":receipt["acceptance"],
 "wrapper_acceptance":wrapper["accepted"],"science_checks":results["checks"],"review_checks":review["checks"],
 "science_seconds":results["science_seconds"],"final_receipt":receipt,"gaussian":results.get("gaussian"),
 "budget":results["budget"],"peak_rss_bytes":results.get("peak_rss_bytes"),"versions":results["versions"],
 "external_preparation_seconds":wrapper.get("preparation_seconds"),"external_child_seconds":wrapper.get("child_seconds"),
 "external_archive_seconds":cloud_receipt.get("external_archive_seconds"),"external_total_seconds":cloud_receipt.get("external_total_seconds"),
 "resource_limits":wrapper.get("resource_limits"),"read_only_review_seconds":review["read_only_review_seconds"],
 "case_summaries":[{"case":c["case"],"accepted":c["accepted"],
 "max_bound":max((p["selected_bound_upper"] for p in c["checkpoints"]),default=None),
 "max_error":max((p["reference_error_upper"] for p in c["checkpoints"]),default=None)} for c in case_rows],
 "member_sizes":[{"name":i.filename,"bytes":i.file_size} for i in inner.infolist()]}
(out/"BRIEF.json").write_text(json.dumps(brief,indent=2)+"\n")
print(json.dumps(brief,ensure_ascii=False))
