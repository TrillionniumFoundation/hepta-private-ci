import time
ENTRY=time.monotonic()
import os,signal,resource
os.umask(0o077)
def alarm(sig,frame):os._exit(124)
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,max(.001,ENTRY+20-time.monotonic()))
resource.setrlimit(resource.RLIMIT_CPU,(15,16));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
from pathlib import Path,PurePosixPath
from fractions import Fraction as F
import ast,io,zipfile,gzip,hashlib,json,math,struct,sys,traceback
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-ray-endpoints-archive-bd719729-20261231-v1/private_originals")
OUT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-endpoint-saved-audit-bd719729-20261231-v1")
ZIP_SHA="cb315dc036d709e224d540fbad7fa0f2b1d9f3a1dc76dc8dcdf5013ea2cd5d28"
MAN_SHA="7d1c3e1d53d0d450768fbe2a50b26a3a9d31ca62db4763969be3014a4a3ee4d0"
FREEZE="6188bbbfd822db458740f408d10d62d4af033b7ce80b3b025e227810196ae437"
P="endpoint_package/";REPS=("hcsn","ewma")
FAMS=("static_iid","markov_iid","forced_iid","static_long_shift","markov_high_hazard","double_switch")
STRONG=("hcsn_fast","hcsn_slow","hcsn_equal","clock_gate","unknown_bayes","ewma_fast","ewma_slow","last","majority","uniform")
C=dict(archive_members=0,saved_rows=0,saved_heads=0,saved_probes=0,saved_design_hashes=0,saved_design_values_serialized=0,enclosure_checks=0,ideal_q_checks=0,old_decision_checks=0,comparison_recounts=0,native_receipts=0,npy_headers=0,field_word_byte_compares=0,field_word_decodes=0,ray_inequalities=0,target_imports=0,score_calls=0,dot_calls=0,guard_calls=0,model_calls=0,reference_calls=0,native_loads=0,native_calls=0,optimizer_calls=0,new_samples=0)
def need(x,m):
 if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def write(name,x):
 b=x if isinstance(x,bytes) else canon(x)
 with (OUT/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return dict(path=name,bytes=len(b),sha256=sha(b))
def read(p,n,s):
 need(p.is_file() and not p.is_symlink(),"REGULAR");a=p.stat();b=p.read_bytes();z=p.stat()
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"STABLE")
 need(len(b)==n and sha(b)==s,"IDENTITY");return b
def js(b):return json.loads(b)
def rat(s):need(isinstance(s,str) and len(s)<4096,"RATIONAL_CAP");return F(s)
def word(s):
 need(len(s)==16,"F64");v=struct.unpack("<d",bytes.fromhex(s))[0];need(math.isfinite(v),"FINITE");return v
OUT.mkdir(mode=0o700,exist_ok=False)
source_id=write("AUDIT_SOURCE.py",sys.orig_argv[-1].encode())
write("INTENT.json",dict(schema="hepta.endpoint.saved-audit.intent.v1",source=source_id,archive_sha256=ZIP_SHA,manifest_sha256=MAN_SHA,scope="SAVED_ARTIFACTS_ONLY_NO_TARGET_EXECUTION",started=ENTRY,deadline=ENTRY+20,automatic_retry=False))
error=None;report={}
try:
 raw=read(ROOT/"ENDPOINT_COMPLETE_EVIDENCE.private.zip",2793722,ZIP_SHA);mraw=read(ROOT/"ORIGINAL_COMPLETE_MANIFEST.json",32166,MAN_SHA);m=js(mraw)
 expected={d["path"]:d for d in m["files"]};need(len(expected)==len(m["files"])==77,"MANIFEST77");data={}
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  infos=z.infolist();need(len(infos)==len(set(z.namelist()))==78,"ZIP78")
  need(sum(i.file_size for i in infos)<33554432,"TOTAL_CAP")
  for i in infos:
   path=PurePosixPath(i.filename);need(not path.is_absolute() and ".." not in path.parts and not i.is_dir() and i.file_size<=8388608,"SAFE_MEMBER")
   b=z.read(i);C["archive_members"]+=1
   if i.filename in expected:
    d=expected[i.filename];need(len(b)==d["bytes"] and sha(b)==d["sha256"],"MEMBER_SHA")
   else:need(b==mraw,"MANIFEST_SELF")
   data[i.filename]=b
 need(set(expected)<=set(data) and len(set(data)-set(expected))==1,"ALL_MEMBERS")
 def get(n):return js(data[P+n])
 f=get("SOURCE_FREEZE.json");need(sha(data[P+"SOURCE_FREEZE.json"])==FREEZE,"FREEZE")
 runtime=[]
 for item in f["files"]:
  d=item["descriptor"];p=d["path"]
  if p.startswith(f["package_root"]+"/"):n=P+p[len(f["package_root"])+1:]
  elif "/input_transport_once/original_inputs/" in p:n="external_inputs/"+Path(p).name
  else:runtime.append(d);continue
  need(len(data[n])==d["bytes"] and sha(data[n])==d["sha256"],"FROZEN_MEMBER")
 need(runtime==m["runtime_files_verified_not_redistributed"] and len(runtime)==3,"RUNTIME_BOUND_NOT_REEXECUTED")
 r=get("actual_once/RESULT.json");o=get("external_once/EXTERNAL_TERMINAL.json")
 need(r["status"]=="completed_endpoint_evaluation" and o["status"]=="completed" and o["returncode"]==0,"PHYSICAL")
 need(o["child_reaped"] and o["cleanup_confirmed"] and not o["timeout"] and o["cleanup_problems"]==[],"CLEANUP")
 need(o["worker_result_sha256"]==sha(data[P+"actual_once/RESULT.json"]) and o["worker_result_bytes"]==103830,"RESULT_BIND")
 for n in ("actual_once/INTENT.json","external_once/DISPATCH_INTENT.json"):
  it=get(n);need(it["execution_id"]==r["execution_id"] and it["freeze_sha256"]==FREEZE,"INTENT")
 am=get("actual_once/ARTIFACT_MANIFEST.json");need(len(am["files"])==12 and am["excludes_itself"],"ACTUAL_MANIFEST")
 for d in am["files"]:
  b=data[P+"actual_once/"+d["path"]];need(len(b)==d["bytes"] and sha(b)==d["sha256"],"ACTUAL_MEMBER")
 selection=get("actual_once/CANDIDATE_BINDINGS_BEFORE_PANEL.json")
 need(selection["selection_did_not_consume_exposed_panel"] and selection["counts"]["exposed_1536_rows_decoded"]==0,"TRAIN_ONLY_SELECTION")
 fields={}
 for rep in REPS:
  new=data[P+"actual_once/"+rep.upper()+"_ENDPOINT_F32LE.bin"]
  with zipfile.ZipFile(io.BytesIO(data["external_inputs/"+rep.upper()+"_FIELDS.npz"])) as z:b=z.read(rep+"_joint_candidate.npy")
  need(b[:8]==b"\x93NUMPY\x01\x00","NPY_V1");n=struct.unpack("<H",b[8:10])[0];need(n<4096,"HEADER_CAP")
  header=ast.literal_eval(b[10:10+n].decode("latin1"));need(header==dict(descr="<f4",fortran_order=False,shape=(2,48)),"NPY_LAYOUT")
  old=b[10+n:];C["npy_headers"]+=1;need(len(old)==len(new)==384,"FIELD_SIZE")
  d=selection["candidates"][rep];need(sha(old)==d["old_sha256"] and sha(new)==d["candidate_sha256"],"FIELD_IDENTITIES")
  changed=[j for j in range(96) if old[4*j:4*j+4]!=new[4*j:4*j+4]];C["field_word_byte_compares"]+=96
  need(changed==[46,47,94,95],"ONLY_FOUR_WORDS")
  a=[struct.unpack_from("<I",old,4*j)[0] for j in changed];b=[struct.unpack_from("<I",new,4*j)[0] for j in changed];C["field_word_decodes"]+=8
  need(a==[a[1]|0x80000000,a[1],a[1],a[1]|0x80000000] and b==[b[1]|0x80000000,b[1],b[1],b[1]|0x80000000],"CENTERED_PAIR")
  need(0<a[1]<b[1]<0x7f800000 and b[1]==int(d["endpoint_half_word"],16),"MONOTONE_ABS_WORDS")
  fields[rep]=dict(old_sha256=sha(old),new_sha256=sha(new),first_half_word=hex(a[1]),last_half_word=hex(b[1]),halfword_count=b[1]-a[1]+1)
 with gzip.GzipFile(fileobj=io.BytesIO(data[P+"inputs/EPISODES.jsonl.gz"]),mode="rb") as g:b=g.read(16777217)
 need(len(b)<=16777216,"PANEL_CAP");rows=[js(x) for x in b.splitlines() if x];need(len(rows)==1536,"SAVED1536");C["saved_rows"]=1536
 heads=[js(x) for x in data[P+"actual_once/HEAD_READOUTS.jsonl"].splitlines() if x];need(len(heads)==3076,"HEAD3076")
 by={rep:{} for rep in REPS};probes={rep:{} for rep in REPS};maxima={rep:F(0) for rep in REPS}
 for h in heads:
  value=word(h["score_f64le_hex"]);B=rat(h.get("readout_bound_exact",h.get("bound_exact")));S=rat(h.get("exact_stored_score",h.get("exact_score")))
  need(B>=0 and abs(F(value)-S)<=B,"SAVED_ENCLOSURE");C["enclosure_checks"]+=1
  if h["kind"]=="restore_probe":
   rep=h["owner_id"].split("-")[0];need(rep in REPS and h["phase"] not in probes[rep],"PROBE_UNIQUE")
   probes[rep][h["phase"]]=h;C["saved_probes"]+=1;continue
  need(h["kind"]=="candidate_head","HEAD_KIND");rep=h["representation"];idx=h["index"];need(rep in REPS and 0<=idx<1536 and idx not in by[rep],"HEAD_ID")
  row=rows[idx];need(all(h[k]==row[k] for k in ("row_id","scenario","pair","mirror","label")),"ROW_BINDING")
  design=row["features"][rep]+row["joint"];need(len(design)==48,"DESIGN48")
  need(sha(struct.pack("<48d",*design))==h["design_f64le_sha256"],"SAVED_DESIGN_BYTES")
  C["saved_design_hashes"]+=1;C["saved_design_values_serialized"]+=48
  need(h["candidate_sha256"]==fields[rep]["new_sha256"] and h["generation"]=="1" and h["target_address"]==r["restoration"][rep]["target_address"],"TARGET")
  sigma=1 if value>0 else -1;correct=int(sigma==row["label"]);need(h["correct"]==correct,"CORRECT")
  T=rat(h["ideal_q_transfer_bound_exact"]);n=r["numeric_qualification"][rep]
  need(T==rat(n["epsilon_exact"])*rat(n["q_weight_l1_exact"]),"SAVED_TRANSFER_PRODUCT")
  stable=(S-T>0) if value>0 else (S+T<=0)
  need(h["ideal_q_sign_stable"]==stable and stable,"SAVED_IDEAL_Q");C["ideal_q_checks"]+=1
  old=row["scores"][rep+"_nonnegative_residual"];need(math.isfinite(old) and (1 if old>0 else -1)==sigma,"OLD_JOINT_DECISION")
  C["old_decision_checks"]+=1;maxima[rep]=max(maxima[rep],B);by[rep][idx]=dict(value=value,correct=correct);C["saved_heads"]+=1
 need(C["saved_heads"]==3072 and C["saved_probes"]==4,"COUNTS")
 comparisons=[]
 for rep in REPS:
  need(set(by[rep])==set(range(1536)) and set(probes[rep])=={"parent","restored"},"COMPLETE_ROWS")
  p0,p1=probes[rep]["parent"],probes[rep]["restored"];rest=r["restoration"][rep]
  need(p0["score_f64le_hex"]==p1["score_f64le_hex"] and p0["field_sha256"]==p1["field_sha256"]==rest["parent_sha256"] and p0["target_address"]==p1["target_address"]==rest["target_address"],"PROBE_RESTORE")
  need(p0["generation"]=="0" and p1["generation"]=="2" and rest["restore_confirmed"] and rest["target_equals_parent"] and rest["canary_intact"],"RESTORE_GENERATION")
  need(maxima[rep]==rat(r["numeric_qualification"][rep]["maximum_readout_bound_exact"]),"MAX_BOUND")
  for gi,fam in enumerate(FAMS):
   indices=range(gi*256,(gi+1)*256);group=[rows[i] for i in indices];new=[by[rep][i]["correct"] for i in indices];s=r["summaries"][rep][fam]
   need(all(row["scenario"]==fam for row in group),"FAMILY")
   need(s["candidate"]["correct"]==sum(new) and s["candidate"]["zero_scores"]==sum(by[rep][i]["value"]==0 for i in indices),"CANDIDATE_COUNTS")
   oldcorrect={}
   for role,v in s["original_saved_methods"].items():
    vals=[int((1 if row["scores"][role]>0 else -1)==row["label"]) for row in group];oldcorrect[role]=vals
    need(v["correct"]==sum(vals) and v["total"]==256 and v["accuracy"]==sum(vals)/256 and v["zero_scores"]==sum(row["scores"][role]==0 for row in group),"BASELINE_COUNTS")
   for role,v in s["comparisons"].items():
    repairs=sum(a==1 and b==0 for a,b in zip(new,oldcorrect[role]));regressions=sum(a==0 and b==1 for a,b in zip(new,oldcorrect[role]));net=repairs-regressions
    need(v==dict(repairs=repairs,regressions=regressions,net_change=net,mean_accuracy_change=net/256),"COMPARISON");C["comparison_recounts"]+=1
   net=s["comparisons"][rep+"_parent"]["net_change"];gate=net>=(13 if fam in ("static_iid","static_long_shift") else -5)
   need(gate==s["original_parent_gate_pass"]==r["original_twelve_gates"][rep][fam],"GATE")
   best=max(sum(oldcorrect[k]) for k in STRONG)
   need(s["strongest_available_nonprivileged_saved_baseline"]==dict(correct=best,total=256,names=[k for k in STRONG if sum(oldcorrect[k])==best]),"STRONGEST")
   comparisons.append(dict(representation=rep,family=fam,new_correct=sum(new),old_joint_disagreements=sum(a!=b for a,b in zip(new,oldcorrect[rep+"_nonnegative_residual"])),parent_net=net,gate_pass=gate))
 events=[js(x) for x in data[P+"actual_once/NATIVE_RECEIPTS.jsonl"].splitlines() if x];need(len(events)==8,"NATIVE_RECEIPTS8");C["native_receipts"]=8
 for k in range(4):
  a,b=events[2*k:2*k+2];rep=REPS[k//2];phase="stage" if k%2==0 else "restore";d=selection["candidates"][rep]
  start=d["parent_sha256"] if phase=="stage" else d["candidate_sha256"];end=d["candidate_sha256"] if phase=="stage" else d["parent_sha256"]
  need(a["event"]=="native_attempt" and b["event"]=="native_return" and a["call"]==b["call"]==k+1,"NATIVE_PAIR")
  for e in (a,b):
   need(e["kind"]=="field96" and e["binding"]["representation"]==rep and e["binding"]["phase"]==phase and e["before_sha256"]==start and e["expected_sha256"]==start and e["desired_sha256"]==end and e["target_address"]==r["restoration"][rep]["target_address"] and e["bytes"]==384,"NATIVE_IDENTITY")
  need(b["return_u64"]=="0" and b["abi_status"]==b["core_status"]==0 and b["after_sha256"]==end and sha(bytes.fromhex(b["after_hex"]))==end and b["same_allocation"] and b["inputs_unchanged"] and b["target_canary_unchanged"],"NATIVE_RETURN")
 need(sum(x["gate_pass"] for x in comparisons)==r["passed_quality_gate_count"]==10 and r["total_quality_gates"]==12,"TEN_OF_TWELVE")
 need(r["always_restore_pass"] and r["production_adoptions"]==0 and all(not r["qualification"][rep]["quality_adoption_eligible"] for rep in REPS),"REJECT_RESTORE")
 report=dict(schema="hepta.endpoint.saved-artifact-audit.result.v1",archive_sha256=ZIP_SHA,manifest_sha256=MAN_SHA,freeze_sha256=FREEZE,original_result_sha256=sha(data[P+"actual_once/RESULT.json"]),original_outer_sha256=sha(data[P+"external_once/EXTERNAL_TERMINAL.json"]),archive_integrity_pass=True,stored_readout_and_ideal_q_records_pass=True,stored_3072_paired_actions_identical=True,native_receipt_chain_pass=True,always_restore_pass=True,quality_gate_pass_count=10,quality_gate_total=12,quality_adoption=False,fields=fields,comparisons=comparisons,whole_ray_certificate_evaluated=False,whole_ray_scheduled_elsewhere=True,counts=C,scope="Artifact bytes, saved output values and exact recorded inequalities only. No producer function is imported or called. No whole-ray numeric certificate in this audit.")
except BaseException as exc:
 error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
report.update(audit_status="PASS" if error is None else "FAILED",error=error,counts=C,elapsed_before_report_fsync=time.monotonic()-ENTRY,source=source_id)
write("AUDIT_RESULT.json",report)
need(time.monotonic()<ENTRY+20,"FINAL_DEADLINE")
signal.setitimer(signal.ITIMER_REAL,0)
print(json.dumps(dict(audit_status=report["audit_status"],error=error,result_sha256=sha((OUT/"AUDIT_RESULT.json").read_bytes()),counts=C,elapsed_including_report_fsync=time.monotonic()-ENTRY),sort_keys=True),flush=True)
sys.exit(0 if error is None else 1)
