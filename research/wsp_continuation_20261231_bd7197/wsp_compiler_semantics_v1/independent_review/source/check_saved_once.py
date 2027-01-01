"""Saved-only audit. Never imports model/compiler modules or reruns an oracle."""
import time
START=time.monotonic()
import argparse,collections,difflib,hashlib,json,math,os,resource,signal,stat,struct,sys,zipfile
from pathlib import Path
from fractions import Fraction
KEY="wsp-compiler-semantics-bd719729-v1"
ROOT=Path("/workspace/scratch/bd719729a748/wsp_active_20270101/evidence/compiler_semantics_v1")
OUT=Path("/dev/shm/bd719729_wsp/compiler_semantics_saved_review_v1/actual_once")
ZIP_SHA="f144ba779d409ab75293460336d49d143457159890365e3d202080068cbf0a88"
MIB=1024**2
COUNTS=collections.Counter()
def need(ok,why):
 if not ok:raise AssertionError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def pairs(items):
 d={}
 for k,v in items:
  need(k not in d,"duplicate JSON key");d[k]=v
 return d
def parse(b):
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def stop(*_):raise TimeoutError("saved-only audit wall/CPU")
def due():need(time.monotonic()-START<20,"audit absolute wall")
def write(p,b):
 need(len(b)<=4*MIB,"audit output cap")
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def effect_guard(event,args):
 if event in ("socket.connect","socket.connect_ex","subprocess.Popen","os.fork","os.system","os.exec","os.posix_spawn"):
  raise PermissionError("saved-only audit has no process/network")
 if event=="import" and args and str(args[0]).split(".")[0] in ("numpy","torch","scipy","tensorflow","jax","hepta","hia_agent","wsp_compiler"):
  raise PermissionError("saved-only audit forbids target/numeric imports")
def descriptor(raw,name):
 return dict(path=name,bytes=len(raw),sha256=sha(raw))
FORMATS={"<f4":("f",4),"<f8":("d",8),"|u1":("B",1)}
def tensor(d):
 need(type(d)is dict and set(d)=={"shape","dtype","raw_hex","bytes","sha256"},"complete saved tensor descriptor")
 need(d["dtype"] in FORMATS,"saved tensor dtype")
 need(type(d["shape"])is list and all(type(n)is int and 0<=n<=65536 for n in d["shape"]),"saved shape")
 fmt,width=FORMATS[d["dtype"]];count=math.prod(d["shape"])
 need(count<=131072 and type(d["bytes"])is int and d["bytes"]==count*width,"saved tensor byte shape")
 raw=bytes.fromhex(d["raw_hex"])
 need(len(raw)==d["bytes"] and sha(raw)==d["sha256"],"saved tensor exact SHA")
 vals=[x[0] for x in struct.iter_unpack("<"+fmt,raw)]
 need(all(math.isfinite(x) for x in vals),"saved tensor finite")
 COUNTS["tensor_descriptors_checked"]+=1;COUNTS["tensor_payload_bytes_checked"]+=len(raw)
 return raw,vals
def snapshot(s):
 need(set(s)=={"tensors","snapshot_sha256","scalar_parameters"},"saved model snapshot")
 n=0
 for d in s["tensors"].values():
  tensor(d);need(d["dtype"] in ("<f4","<f8"),"saved model float type");n+=math.prod(d["shape"])
 need(type(s["scalar_parameters"])is int and s["scalar_parameters"]==n,"saved parameter count")
 canonical=json.dumps(s["tensors"],sort_keys=True,separators=(",",":")).encode()
 need(sha(canonical)==s["snapshot_sha256"],"saved complete state digest")
 COUNTS["complete_state_snapshots_checked"]+=1
def layers(ls):
 need(type(ls)is list and len(ls)>=2,"saved layers")
 prev=None
 for i,x in enumerate(ls):
  need(set(x)=={"weight","bias","activation"},"layer keys")
  _,w=tensor(x["weight"]);_,b=tensor(x["bias"])
  shape=x["weight"]["shape"];bs=x["bias"]["shape"]
  need(len(shape)==2 and len(bs)==1 and shape[1]==bs[0],"layer dimensions")
  need(prev is None or shape[0]==prev,"layer adjacency");prev=shape[1]
  need(x["activation"]==("linear" if i==len(ls)-1 else "relu"),"declared activation")
def main():
 signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);signal.setitimer(signal.ITIMER_REAL,max(.001,20-(time.monotonic()-START)))
 resource.setrlimit(resource.RLIMIT_CPU,(10,12));resource.setrlimit(resource.RLIMIT_AS,(256*MIB,)*2)
 resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,)*2);resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 if hasattr(os,"sched_getaffinity"):
  cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
 sys.addaudithook(effect_guard);OUT.mkdir(mode=0o700,parents=True,exist_ok=False)
 write(OUT/"INTENT.json",wire(dict(schema="hepta.wsp-compiler.saved-only-audit-intent.v1",scope="Saved arrays, source text and receipts only; no oracle/compile/forward",zip_sha256=ZIP_SHA,automatic_retry=False)))
 raw=(ROOT/"WSP_COMPILER_SEMANTICS_COMPLETE.zip").read_bytes();need(len(raw)==102401 and sha(raw)==ZIP_SHA,"actual outer ZIP")
 with zipfile.ZipFile(ROOT/"WSP_COMPILER_SEMANTICS_COMPLETE.zip") as z:
  infos=z.infolist();names=[i.filename for i in infos]
  need(len(names)==len(set(names))==34 and sum(i.file_size for i in infos)==790924,"full archive inventory")
  need(all(not i.is_dir() and i.file_size<=MIB and not i.flag_bits&1 and not Path(i.filename).is_absolute() and ".." not in Path(i.filename).parts for i in infos),"bounded safe entries")
  need(z.testzip() is None,"all CRC");body={n:z.read(n) for n in names}
 manifest=parse(body["ARTIFACT_MANIFEST.json"]);mf=manifest["files_excluding_this_manifest"]
 need(manifest["component_exit_proposed"]==0 and manifest["failure"] is None,"actual manifest success")
 need({d["path"] for d in mf}==set(names)-{"ARTIFACT_MANIFEST.json"} and len(mf)==33,"manifest complete")
 for d in mf:need(descriptor(body[d["path"]],d["path"])==d,"original 33 member exact identity")
 sf=parse(body["SOURCE_FREEZE.json"]);need(len(sf["files"])==24 and sha(body["SOURCE_FREEZE.json"])=="5b4e61015c631fda42e2783ebda9650655a3b1edae82498356abab52f4837a80","source freeze")
 for d in sf["files"]:need(descriptor(body[d["path"]],d["path"])==d,"all 24 frozen members")
 strict=parse(body["strict_source/SOURCE_FREEZE.json"])
 for d in strict["files"]:need(descriptor(body[d["path"]],d["path"])==d,"strict v2 exact bound sources")
 provenance=parse(body["strict_source/SOURCE_PROVENANCE.json"])
 for n,h in provenance["original_sha256"].items():need(sha(body["original_source/"+n])==h,"author original retained identity")
 for n in ["wsp_compiler/mlp_backend.py","wsp_compiler/python_mlp.py"]:
  old=body["original_source/"+n].decode();new=old
  for ch in provenance["changes"]:
   if ch["source"]==n:
    need(new.count(ch["old"])==1,"unique five-line change");new=new.replace(ch["old"],ch["new"])
  need(new.encode()==body["strict_source/"+Path(n).name],"strict module exact five-line delta")
 need(body["original_source/wsp_compiler/_validation.py"]==body["strict_source/_validation.py"],"original validator unchanged")
 admission=parse(body["ROOT_ADMISSION.json"]);review=parse(body["SOURCE_REVIEW.json"]);intent=parse(body["INTENT.json"])
 need(admission["source_review_sha256"]==sha(body["SOURCE_REVIEW.json"]) and admission["source_freeze_sha256"]==sha(body["SOURCE_FREEZE.json"]) and admission["scientific_execution_admitted"] is True and admission["production_adoption_admitted"] is False,"original root authorization")
 need(review["review_pass"] is True and intent["admission_sha256"]==sha(body["ROOT_ADMISSION.json"]),"source review and intent")
 result=parse(body["RESULT.json"]);prefix=parse(body["OBSERVED_COUNTS_PREFIX.json"])
 before=parse(body["RUNTIME_BEFORE.json"]);after=parse(body["RUNTIME_AFTER.json"]);req=parse(body["ENVIRONMENT_REQUIREMENTS.json"])
 need(before["fixed"]+before["selected"]==after["files"] and after["all_match"] is True,"18 saved runtime identities match")
 need(len(after["files"])==18 and len(before["fixed"])==7,"selected runtime count")
 need(before["python"]==req["python"] and before["versions"]==req["versions"]==result["runtime_versions"],"saved runtime requirements")
 for a,b in zip(before["fixed"],req["fixed_metadata_and_executable"]):
  need(all(a[k]==b[k] for k in ("path","bytes","sha256")),"fixed runtime metadata")
 io={"files":36,"bytes":2*sum(x["bytes"] for x in after["files"])}
 need(result["runtime_hash_io"]==io,"actual runtime hash I/O count")
 lines=body["RECORDS.jsonl"].splitlines();rows=[parse(x) for x in lines]
 need(len(rows)==90 and prefix["completed_records"]==90 and prefix["record_bytes"]==len(body["RECORDS.jsonl"]) and prefix["record_sha256"]==sha(body["RECORDS.jsonl"]),"full durable records")
 need(result["records"]==dict(path="RECORDS.jsonl",bytes=len(body["RECORDS.jsonl"]),sha256=sha(body["RECORDS.jsonl"]),rows=90),"result record binding")
 kinds=collections.Counter(x["record_kind"] for x in rows)
 need(kinds==dict(COMPILE=24,TORCH_FORWARD=28,NUMPY_FORWARD=12,ASSESSMENT=26),"all record kinds")
 indexes={kind:{} for kind in kinds};positions={}
 for pos,x in enumerate(rows):
  due();kind=x["record_kind"];need(x["id"] not in indexes[kind],"unique kind/id")
  indexes[kind][x["id"]]=x;positions[(kind,x["id"])]=pos
  if kind=="COMPILE":
   br,_=tensor(x["constructor_rng_before"]);ar,_=tensor(x["constructor_rng_after"])
   need(x["constructor_rng_before"]["dtype"]==x["constructor_rng_after"]["dtype"]=="|u1" and br!=ar and x["constructor_rng_state_changed"] is True,"24 actual saved constructor RNG changes")
   need(x["gradients_computed"] is False,"saved compile no gradient");snapshot(x["state"])
  elif kind=="TORCH_FORWARD":
   tensor(x["inputs"]);tensor(x["outputs"]);snapshot(x["state"])
   need(x["inputs"]["dtype"]==x["outputs"]["dtype"]==("<f4" if x["dtype_name"]=="float32" else "<f8"),"stored forward dtype")
   need(x["outputs"]["shape"]==[x["inputs"]["shape"][0],1],"scalar outputs")
  elif kind=="NUMPY_FORWARD":
   tensor(x["inputs"]);tensor(x["outputs"]);layers(x["layers"])
   need(x["inputs"]["dtype"]==x["outputs"]["dtype"]=="<f8","saved sequential double outputs")
  elif "difference_from_sum" in x:tensor(x["difference_from_sum"])
 comp=indexes["COMPILE"];tf=indexes["TORCH_FORWARD"];nf=indexes["NUMPY_FORWARD"];ass=indexes["ASSESSMENT"]
 planned_order=[]
 for dtype in ("float32","float64"):
  for stem,methods in [("cse",("original","strict")),("tiny",("original","strict")),("branch",("gt","ge")),("relu_control",("original","strict")),("tiny_floor",("original","strict"))]:
   for method in methods:
    tag=stem+"/"+method+"/"+dtype
    planned_order.extend([("COMPILE",tag),("TORCH_FORWARD",tag),("ASSESSMENT",tag)])
  planned_order.extend([("COMPILE","gate50/"+dtype),("COMPILE","gate64_reference/"+dtype)])
  planned_order.extend([("TORCH_FORWARD",stem+"/"+dtype) for stem in ("gate50","gate64_reference","gate64_edited","gate50_restored")])
  planned_order.append(("ASSESSMENT","gate_edit/"+dtype))
 for name in ("unsafe_min_norm","unsafe_cross_connection","isolated_two_layer","isolated_padded_depth"):
  planned_order.extend([("NUMPY_FORWARD",name+"/"+role) for role in ("base","patch","spliced")]);planned_order.append(("ASSESSMENT",name))
 need([(r["record_kind"],r["id"]) for r in rows]==planned_order,"exact fixed record ordering")
 for tag,x in comp.items():
  need(tf[tag]["state"]==x["state"] and positions[("COMPILE",tag)]<positions[("TORCH_FORWARD",tag)],"compiled state to saved forward binding")
 returned_assessments=[{k:v for k,v in x.items() if k!="record_kind"} for x in rows if x["record_kind"]=="ASSESSMENT"]
 need(returned_assessments==result["assessments"],"all result assessments equal raw records")
 mismatch_table=[]
 for tag,a in ass.items():
  if "observed" in a:
   _,v=tensor(tf[tag]["outputs"]);need(v==a["observed"],"assessment uses original output bytes")
   for ref,reported in [("reference","mismatches"),("python_reference","mismatches"),("target_sequence_reference","target_mismatches"),("real_dyadic_reference","real_mismatches")]:
    if ref in a:
     need(len(v)==len(a[ref]),"reference vector length")
     n=sum(x!=y for x,y in zip(v,a[ref]));need(n==a[reported],"saved mismatch recount")
     mismatch_table.append(dict(id=tag,stored_reference=ref,mismatches=n,rows=len(v)))
   if a["kind"]=="BRANCH_DOMAIN":
    accepted=a["margin_accepted_indices"];rejected=a["margin_rejected_indices"]
    need(accepted==[0,1,5,6] and rejected==[2,3,4],"frozen margin partitions")
    need(all(v[i]==a["python_reference"][i] for i in accepted),"saved branch values match inside declared domain")
    need(all(v[i]!=a["python_reference"][i] for i in rejected),"counterexamples retained outside branch domain")
 gate_word_edits=[];restores=[]
 for dtype,width in [("float32",4),("float64",8)]:
  o=tf["gate50/"+dtype];e=tf["gate64_edited/"+dtype];ref=tf["gate64_reference/"+dtype];back=tf["gate50_restored/"+dtype]
  need(e["state"]==ref["state"] and back["state"]==o["state"],"complete edited-reference and restore equality")
  a=ass["gate_edit/"+dtype]
  for field,rec in [("original",o),("edited",e),("reference",ref),("restored",back)]:
   need(tensor(rec["outputs"])[1]==a[field],"gate assessment exact raw output")
  need(o["outputs"]==back["outputs"] and e["outputs"]==ref["outputs"],"full gate output bytes after restore/edit")
  changes=[]
  for key,d in o["state"]["tensors"].items():
   before_raw,_=tensor(d);after_raw,_=tensor(e["state"]["tensors"][key]);need(len(before_raw)==len(after_raw),"gate unchanged shape")
   for i in range(len(before_raw)//width):
    u=before_raw[i*width:(i+1)*width];v=after_raw[i*width:(i+1)*width]
    if u!=v:
     changes.append((key,i));gate_word_edits.append(dict(dtype=dtype,tensor=key,index=i,before_hex=u.hex(),after_hex=v.hex()))
  need(sorted(changes)==[("0.bias",0),("0.bias",1),("0.weight",0),("0.weight",2)] and a["changed_parameter_words"]==4,"exact typed word support")
  need(a["original_state_unchanged"] is True and a["edited_instance_restored"] is True and a["backpropagation"] is False,"saved finite edit assertions")
  restores.append(dict(dtype=dtype,all_state_tensors_equal=True,full_snapshot_sha256=o["state"]["snapshot_sha256"],output_raw_equal=True))
 splice_rows=[]
 for name,accepted in [("unsafe_min_norm",False),("unsafe_cross_connection",False),("isolated_two_layer",True),("isolated_padded_depth",True)]:
  a=ass[name];base=nf[name+"/base"];patch=nf[name+"/patch"];new=nf[name+"/spliced"]
  need(base["inputs"]==patch["inputs"]==new["inputs"],"same saved splice grid")
  bv=tensor(base["outputs"])[1];pv=tensor(patch["outputs"])[1];nv=tensor(new["outputs"])[1];dv=tensor(a["difference_from_sum"])[1]
  differences=[Fraction.from_float(n)-Fraction.from_float(b)-Fraction.from_float(p) for n,b,p in zip(nv,bv,pv)]
  need(differences==[Fraction.from_float(x) for x in dv],"saved output difference relation; no model recomputation")
  equal=all(d==0 for d in differences)
  need(equal is accepted and a["spliced_equals_base_plus_patch_on_panel"] is accepted and a["input_arrays_unchanged"] is True,"retained unsafe controls and isolated examples")
  need(a["guard_result"]==("ACCEPTED_ISOLATED_LANES" if accepted else "REJECTED: "+("NONZERO_SELECTED_TO_OUTPUT_EDGE" if name=="unsafe_min_norm" else "NONZERO_SELECTED_TO_RETAINED_EDGE_AT_LAYER_1")),"exact guard observation")
  # These are direct comparisons of the already saved offending/zero entries.
  if name=="unsafe_min_norm":need(tensor(base["layers"][-1]["weight"])[1][-1]==1,"saved unsafe output edge")
  if name=="unsafe_cross_connection":need(tensor(base["layers"][1]["weight"])[1][2]==4,"saved unsafe cross edge")
  if name=="isolated_two_layer":need(tensor(base["layers"][-1]["weight"])[1][-1]==0,"saved isolated output edge")
  if name=="isolated_padded_depth":
   need(tensor(base["layers"][1]["weight"])[1][2]==0 and tensor(base["layers"][-1]["weight"])[1][-1]==0,"saved isolated padded edges")
  splice_rows.append(dict(id=name,guard=a["guard_result"],saved_output_additivity=equal,rows=len(bv),source_checks_and_saved_final_inputs_only=True))
 observed=dict(checkpoint_model_calls=0,compile_attempts=len(comp),compile_returns=len(comp),
  compiles_with_changed_torch_rng_state=len(comp),full_model_restores=len(restores),
  gradient_calls=0,guard_attempts=4,guard_rejections=sum("REJECTED" in x["guard"] for x in splice_rows),
  guard_returns=sum(x["guard"].startswith("ACCEPTED") for x in splice_rows),model_deepcopies=2,
  numpy_forward_attempts=len(nf),numpy_forward_returns=len(nf),numpy_input_rows=sum(x["inputs"]["shape"][0] for x in nf.values()),
  optimizer_steps=0,production_adoptions=0,rng_state_observations=2*len(comp),
  splice_attempts=4,splice_returns=4,torch_forward_attempts=len(tf),torch_forward_returns=len(tf),
  torch_input_rows=sum(x["inputs"]["shape"][0] for x in tf.values()),training_batches=0,
  typed_parameter_word_changes=len(gate_word_edits))
 need(observed==result["counts"]==prefix["counts"],"declared vs actual saved complete counts")
 need(result["study_completed"] is True and result["source_bytes_equal_after"] is True and result["runtime_keys_equal_after"] is True,"actual saved success")
 need(result["audit"]==dict(SDK_import_attempts=0,network_or_child_attempts=0),"source effect observations")
 outer={n:(ROOT/n).read_bytes() for n in ["ACTUAL_EXECUTION.public.json","WSP_COMPILER_SUMMARY.json","stdout.log","stderr.log","PLANNED_PROVIDER.private.json","EXECUTED_PROVIDER.private.json","COLLECTED_PROVIDER.private.json"]}
 ext=parse(outer["ACTUAL_EXECUTION.public.json"]);summary=parse(outer["WSP_COMPILER_SUMMARY.json"]);stdout=parse(outer["stdout.log"])
 need(sha(outer["ACTUAL_EXECUTION.public.json"])=="abc44cc9e00dc162e59fcc499bef8470ce17cfaf0c3056b0e96364a9b6eda850","root external observation exact")
 need(summary["component_completed"] is True and summary["component_exit_proposed"]==0 and summary["failure"] is None,"summary success")
 need(stdout["exit_code"]==0 and outer["stderr.log"]==b"","saved final fsync stdout and empty stderr")
 for k in ["counts","source_freeze_sha256"]:need(summary[k]==result[k],"summary/result binding")
 need(ext["scientific_result_counts"]==observed and ext["scientific_result_records"]==result["records"],"public external result binding")
 provider={n:parse(outer[n]) for n in ["PLANNED_PROVIDER.private.json","EXECUTED_PROVIDER.private.json","COLLECTED_PROVIDER.private.json"]}
 p,e,c=[provider[n]["result"] for n in provider]
 need(all(v["ok"] is True for v in provider.values()),"normal CLI returned success")
 need([p["state"],e["state"],c["state"]]==["PLANNED","REMOTE_TERMINAL","COLLECTED"],"normal lifecycle")
 for key in ("digest","request_id","provider_request_id","source","intent","provider","account_identity_sha256"):
  need(p[key]==e[key]==c[key],"same normal provider binding "+key)
 need(c["provider"]=="colab" and c["intent"]["source_sha256"]==ext["source_sha256"],"provider source SHA")
 need(c["intent"]["colab_resource_profile"]==ext["profile"]=="public-ml-600s-work1g-art32m-v1","unchanged normal profile")
 need(c["outcome"]==e["outcome"]==ext["provider_outcome"] and c["outcome"]["compute_succeeded"] is True and c["outcome"]["provider_terminal_state"]=="succeeded","provider success")
 need(c["receipts"]["observation"]["submit_attempts"]==1 and c["receipts"]["observation"]["cloud_execution_stopped"] is True,"one actual submission stopped")
 release=c["receipts"]["release"]
 need(release["phase"]=="released" and release["owned_kernel"] is True and release["owned_runtime"] is True and release["release_submit_attempts"]==1,"owned resource release")
 need(c["outputs"]["missing_expected_artifacts"]==[],"full normal collection")
 artifact_raw={"WSP_COMPILER_SEMANTICS_COMPLETE.zip":raw,"WSP_COMPILER_SUMMARY.json":outer["WSP_COMPILER_SUMMARY.json"],"stdout":outer["stdout.log"],"stderr":outer["stderr.log"]}
 for n,b in artifact_raw.items():need(c["artifact_manifest"][n]==ext["artifact_manifest"][n]==dict(size=len(b),sha256=sha(b)),"normal artifact exact digest")
 need(ext["normal_state"]=="COLLECTED" and ext["provider_submit_attempts"]==1 and ext["owned_runtime_released"] is True,"external projection agrees")
 for v in ext["H_terminal"].values():
  need(v==dict(state="succeeded",exit_code=0,output_complete=True,output_durable=True,terminal_publication_confirmed=True,timed_out=False),"saved root H terminal projection")
 rm=result["resource_measurements"]
 need(rm["wall_prefix_s"]<=summary["wall_before_summary_fsync_s"]<=stdout["wall_after_final_fsync_s"]<120,"actual wall stages not summed")
 need(rm["process_cpu_prefix_s"]<=summary["cpu_before_summary_fsync_s"]<60 and rm["peak_rss_bytes"]<=2*1024**3,"actual CPU/RSS prefixes")
 need(len(raw)<8*MIB and len(names)<=128 and sum(map(len,body.values()))<64*MIB,"actual final artifacts fit component limits")
 need(sum(d["bytes"] for d in sf["files"])==175889 and io==dict(files=36,bytes=1033294026),"source and hashing costs")
 for n,b in outer.items():need((ROOT/n).read_bytes()==b,"audit does not mutate outer inputs")
 need((ROOT/"WSP_COMPILER_SEMANTICS_COMPLETE.zip").read_bytes()==raw,"audit archive unchanged")
 need(all(x.get("execution_id",KEY)==KEY for x in [sf,intent,admission,review,result,manifest,summary,stdout,ext]),"complete execution identity")
 out=dict(schema="hepta.wsp-compiler.saved-only-independent-review.v1",review_pass=True,
  scientific_execution_performed=0,scientific_execution_admitted=False,scope="Saved finite public synthetic component only",
  original_execution_id=KEY,archive=dict(bytes=len(raw),sha256=ZIP_SHA,members=34,uncompressed_bytes=sum(map(len,body.values())),all_crc_and_33_manifest_hashes=True),
  source=dict(frozen_files=24,frozen_bytes=175889,source_freeze_sha256=sha(body["SOURCE_FREEZE.json"]),strict_current_bound_files=13,author_commit=sf["author_commit"],originals_match_retained_pinned_hashes=True,strict_diff_is_exact_five_lines=True,original_validation_bytes_unchanged=True,external_author_repository_fetched_in_this_audit=False),
  runtime=dict(before_after_files=18,hash_read_events=36,hash_read_bytes=io["bytes"],saved_selected_keys_equal=True,versions=before["versions"],python=before["python"],complete_loader_or_FENV_closure_claimed=False,host_runtime_files_reopened_in_this_audit=0),
  records=dict(rows=90,sha256=sha(body["RECORDS.jsonl"]),bytes=len(body["RECORDS.jsonl"]),kinds=dict(kinds),fixed_record_order_verified=True,all_assessments_match_saved_raw_outputs=True),
  successful_execution_counts=observed,count_scope="Declared source entry/return counters cross-checked against complete records; deepcopy/splice and zero-gradient counts additionally rely on inspected pinned source control flow. Not all internal arithmetic or entropy.",
  gate_edits=gate_word_edits,complete_restores=restores,
  splice_checks=splice_rows,saved_mismatch_table=mismatch_table,
  provider=dict(normal_state="COLLECTED",provider="colab",profile=ext["profile"],scientific_submit_attempts=1,compute_succeeded=True,owned_runtime_and_kernel_released=True,all_four_artifact_digests_match=True,new_H_queries=0,H_terminal_source="Root retained public authoritative observation, byte-bound; not newly queried by this reviewer"),
  timing=dict(component_wall_before_runtime_finalization_prefix_s=rm["wall_prefix_s"],component_cpu_prefix_s=rm["process_cpu_prefix_s"],wall_before_summary_fsync_s=summary["wall_before_summary_fsync_s"],cpu_before_summary_fsync_s=summary["cpu_before_summary_fsync_s"],wall_after_final_fsync_s=stdout["wall_after_final_fsync_s"],peak_rss_bytes=rm["peak_rss_bytes"],time_prefixes_overlap_not_additive=True,whole_provider_transfer_and_setup_cost_not_fully_measured=True),
  qualifications=dict(cse_original_counterexamples_retained=True,strict_F32_real_cancellation_remains=True,small_coefficient_and_right_tiny_max_examples_fixed=True,near_threshold_boolean_counterexamples_retained=True,gate_M50_failure_at_60_is_outside_declared_domain=True,gate_M64_edit_has_no_fit=True,unsafe_original_splice_counterexamples_retained=True,guard_is_real_arithmetic_sufficient_condition_not_full_F32_error_bound=True),
  limitations=["No oracle, compiler, forward, optimizer or model was rerun by this audit.",
   "Saved input/output and state bytes were decoded only with struct; all mismatch totals compare already saved references.",
   "Two full stored restored snapshots equal original snapshots. This is not a new live HIA transaction or production rollback test.",
   "Input immutability for splice uses executed source assertions and saved input values; it is not an independent live-object observation.",
   "24 constructor RNG state changes and 48 observations are proven; random draw counts and all runtime entropy are not counted.",
   "The left-side tiny-max branch has source reasoning, not an additional retained execution case.",
   "No full author benchmark, GPT agent workflow, actual Pocket checkpoint quality, trading gain or universal float equivalence."],
  audit_cost=dict(metadata_and_saved_tensor_checks=dict(COUNTS),new_target_or_oracle_calls=0,new_model_imports=0,new_numeric_library_imports=0,new_gradients=0,new_RNG_calls=0,new_H_calls=0,elapsed_before_review_fsync_s=time.monotonic()-START),
  evidence_files=[descriptor(b,n) for n,b in sorted(body.items())],
  outer_saved_observations=[descriptor(b,n) for n,b in sorted(outer.items())],
  reviewer_source=descriptor(Path(__file__).read_bytes(),"source/check_saved_once.py"))
 due();write(OUT/"INDEPENDENT_ACTUAL_REVIEW.json",wire(out))
 fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 due()
 print(json.dumps(dict(review_pass=True,review_path=str(OUT/"INDEPENDENT_ACTUAL_REVIEW.json"),review_sha256=sha((OUT/"INDEPENDENT_ACTUAL_REVIEW.json").read_bytes()),record_count=len(rows),typed_word_changes=len(gate_word_edits),whole_restores=len(restores),new_scientific_calls=0,elapsed_after_fsync_s=time.monotonic()-START),sort_keys=True))
if __name__=="__main__":main()

