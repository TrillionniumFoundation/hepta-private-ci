"""Frozen BP4/B49 paired 2288 forward from original X85; no search or training."""
import hashlib,json,math,os,resource,struct,sys,time,traceback,zipfile
from pathlib import Path
sys.dont_write_bytecode=True
CPU0=time.process_time();WALL0=time.monotonic()
KEY="wsp601614-belief49-paired2288-20261220-v1"
CANDIDATE_SHA="b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb"
N=2288;C=7582
DATA_ROLES={"X85","BP4","CANDIDATE","R","MASKS","LABELS","IDENTITIES","OLD_H","REFERENCE","ACTOR_SOURCE"}
SOURCE_ROLES=("worker","runtime_guard","numeric_helper","profile_helper","method")
REF_ROLES={"HEAD50_PROTOCOL","HEAD50_RESULT","HEAD50_Q6","HEAD50_PROFILE","OLD_HEAD50_RESULT",
"OLD_HEAD50_ROWS","OLD_HEAD50_Q6","OLD_HEAD50_PROFILE","OLD_H_RESULT","OLD_H_PROFILE"}
THREADS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
RAW_CAP=3670016;RESULT_RESERVE=131072
COUNTS={k:0 for k in ("body_gemv_started","body_gemv_completed","tanh_started","tanh_completed",
"baseline_head_started","baseline_head_completed","candidate_head_started","candidate_head_completed",
"baseline_sigmoid_started","baseline_sigmoid_completed","candidate_sigmoid_started","candidate_sigmoid_completed",
"baseline_clip_started","baseline_clip_completed","candidate_clip_started","candidate_clip_completed",
"baseline_exp_started","baseline_exp_completed","candidate_exp_started","candidate_exp_completed",
"baseline_terminal_started","baseline_terminal_completed","candidate_terminal_started","candidate_terminal_completed",
"baseline_argmax_started","baseline_argmax_completed","candidate_argmax_started","candidate_argmax_completed",
"baseline_argmax_comparisons","candidate_argmax_comparisons","baseline_target_comparisons","candidate_target_comparisons",
"baseline_target_groups_started","baseline_target_groups_completed","candidate_target_groups_started","candidate_target_groups_completed",
"F32_to_F64_storage_words_verified","exact_full196_radius_checks","old_H_words_compared","paired_Q_words_compared",
"historical_baseline50_Q_words_compared","historical_candidate50_Q_words_compared","completed_rows","journal_events",
"new_public43","new_represent","new_raw_world_Actor","new_DP","new_world","new_labels","new_candidate","new_LP","new_backward","new_optimizer")}
PHASE="startup"
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def budget(phase):
 global PHASE
 PHASE=phase
 need(time.process_time()-CPU0<=39 and time.monotonic()-WALL0<=49,"finite internal budget "+phase)
class Outputs:
 def __init__(self,root):self.root=root;self.files={};self.sizes={};self.total=0
 def append(self,name,b):
  need(Path(name).name==name and not name.startswith("."),"output leaf")
  cap=RAW_CAP if name=="RESULT.json" else RAW_CAP-RESULT_RESERVE
  need(self.total+len(b)<=cap and self.sizes.get(name,0)+len(b)<=4194304,"bounded original outputs")
  if name not in self.files:self.files[name]=(self.root/name).open("xb",buffering=0);self.sizes[name]=0
  need(self.files[name].write(b)==len(b),"complete output write")
  self.sizes[name]+=len(b);self.total+=len(b)
 def once(self,name,x):
  need(name not in self.files,"create-only output");self.append(name,enc(x))
 def journal(self,pos,arm,op,phase):
  need(0<=pos<N and arm in (0,1,2) and 0<=op<=10 and phase in (0,1),"bounded journal event")
  self.append("CALL_JOURNAL.bin",struct.pack("<HBBB3x",pos,arm,op,phase));COUNTS["journal_events"]+=1
 def sync(self):
  for f in self.files.values():f.flush();os.fsync(f.fileno())
 def pins(self):
  self.sync();ans=[]
  for n,k in sorted(self.sizes.items()):
   b=(self.root/n).read_bytes();need(len(b)==k,"stable original output")
   ans.append({"path":n,"bytes":k,"sha256":sha(b)})
  return ans
 def close(self):
  self.sync()
  for f in self.files.values():f.close()
def pin(root,v):
 n=v["name"];need(Path(n).name==n and n not in (".",".."),"input leaf")
 p=root/n;need(p.is_file() and not p.is_symlink() and p.stat().st_size==v["bytes"]<=4194304,"bounded regular input")
 b=p.read_bytes();need(len(b)==v["bytes"] and sha(b)==v["sha256"],"input SHA "+n);return b
def inputs(p,root):
 need(p["scientific_key"]==KEY and p["schema"]=="hepta.belief49-paired2288.v1","protocol identity")
 need(set(p["files"])==DATA_ROLES and p["states"]==N and p["comparisons_per_model"]==C,"frozen scope")
 need(p["candidate_sha256"]==CANDIDATE_SHA and p["automatic_retry"] is False,"candidate and no retry")
 need(p["maximum_body_GEMV"]==p["maximum_vector_tanh"]==N and p["maximum_heads_per_arm"]==N,"fixed forward budget")
 need(p["maximum_F32_to_F64_storage_words"]==4520 and p["maximum_exact_full196_radius_checks"]==1,"fixed parameter gates")
 names={v["name"] for v in p["files"].values()}|{p[k]["name"] for k in SOURCE_ROLES}|{"PROTOCOL_FROZEN.json"}
 need(len(names)==16 and {x.name for x in root.iterdir()}==names,"exact16 original input/source namespace")
 d={k:pin(root,v) for k,v in p["files"].items()}
 need(sum(len(b) for b in d.values())==p["data_input_bytes"]<=4194304,"bounded complete data")
 for k in SOURCE_ROLES:pin(root,p[k])
 return d
def refs(raw):
 r=json.loads(raw);need(r["schema"]=="hepta.paired2288-original-reference-bytes.v1" and set(r["objects"])==REF_ROLES,"reference schema")
 out={}
 for k,v in r["objects"].items():
  need(v["encoding"] in ("utf8","hex") and type(v["body"]) is str,"reference encoding")
  b=v["body"].encode() if v["encoding"]=="utf8" else bytes.fromhex(v["body"])
  need(len(b)==v["bytes"]<=262144 and sha(b)==v["sha256"],"reference original bytes "+k);out[k]=b
 return r,out
def metadata(d,p,num):
 F=num["F"];clean=num["clean"];tensors=num["tensors"]
 reference,rr=refs(d["REFERENCE"])
 hp=json.loads(rr["HEAD50_PROTOCOL"]);hr=json.loads(rr["HEAD50_RESULT"]);old=json.loads(rr["OLD_HEAD50_RESULT"])
 rows50=[json.loads(b) for b in rr["OLD_HEAD50_ROWS"].splitlines()]
 selected=p["same50_positions"]
 need(len(selected)==50 and selected==sorted(set(selected)) and all(type(i) is int and 0<=i<N for i in selected),"original50 list")
 need(hp["frozen_state_positions"]==hr["completed_state_positions"]==old["completed_state_positions"]==selected,"same original50 order")
 need(hp["scientific_key"]==hr["scientific_key"]=="wsp601614-belief49-head50-colab-20261220-v1","actual50 origin identity")
 need(hr["scientific_completed"] is True and hr["actual_same50_all_targets_passed"] is True and hr["exit_code"]==0
 and hr["counts"]["row_heads_completed"]==50 and hr["candidate_sha256"]==CANDIDATE_SHA,"actual50 completed candidate")
 need(old["qualified_only_as_this_finite_saved_H_head_readback"] is True and old["exit_code"]==0,"original baseline head readback")
 op={v["path"]:v for v in old["outputs"]};cp={v["path"]:v for v in hr["outputs"]}
 for key,name in (("OLD_HEAD50_Q6","ACTUAL_SCORES_Q6.f64le"),("OLD_HEAD50_ROWS","ROW_READBACKS.jsonl"),("OLD_HEAD50_PROFILE","CURRENT_HEAD_PROFILE_BEFORE.json")):
  need(len(rr[key])==op[name]["bytes"] and sha(rr[key])==op[name]["sha256"],"original baseline output pin")
 for key,name in (("HEAD50_Q6","ACTUAL_SCORES_Q6.f64le"),("HEAD50_PROFILE","CURRENT_HEAD_PROFILE_BEFORE.json")):
  need(len(rr[key])==cp[name]["bytes"] and sha(rr[key])==cp[name]["sha256"],"actual candidate50 output pin")
 need(len(d["X85"])==1555840 and len(d["OLD_H"])==878592 and len(d["MASKS"])==13728 and len(d["LABELS"])==N,"original dimensions")
 oldh=json.loads(rr["OLD_H_RESULT"]);hop={v["path"]:v for v in oldh["outputs"]}
 need(oldh["exit_code"]==0 and oldh["counts"]["hidden_rows_completed"]==N and sha(d["OLD_H"])==hop["ACTUAL_H48.f64le"]["sha256"],"original current-H custody")
 ident=json.loads(d["IDENTITIES"]);ids=ident["rows"]
 need(ident["domain_codes"]=={"0":"design161","1":"fresh128"} and len(ids)==N,"original identities")
 need(all(x["domain"]=="design161" for x in ids[:1387]) and all(x["domain"]=="fresh128" for x in ids[1387:]),"fixed historical domains")
 masks=d["MASKS"];labels=d["LABELS"];need(set(masks)<={0,1},"mask storage")
 legal=[]
 for i,t in enumerate(labels):
  a=[j for j in range(6) if masks[6*i+j]]
  need(t in a and len(a) in (3,4,5),"unchanged legal target")
  legal.append(a)
 need(sum(len(a)-1 for a in legal)==C,"complete7582 competition pairs")
 need(len(rows50)==50 and len(rr["OLD_HEAD50_Q6"])==len(rr["HEAD50_Q6"])==2400,"all50 reference sizes")
 old50h=b"".join(d["OLD_H"][384*i:384*(i+1)] for i in selected)
 need(sha(old50h)==hp["files"]["H50"]["sha256"] and len(old50h)==hp["files"]["H50"]["bytes"],"old full-H subset matches original50")
 for k,(i,row) in enumerate(zip(selected,rows50)):
  q=rr["OLD_HEAD50_Q6"][48*k:48*(k+1)]
  need(row["state_position"]==i and row["identity"]==ids[i] and row["legal_actions"]==legal[i] and row["existing_requested_label"]==labels[i],"fixed50 full-set identity")
  need([q[j:j+8].hex() for j in range(0,48,8)]==row["q6_f64le_hex"],"old50 exact score words")
  need(sha(d["OLD_H"][384*i:384*(i+1)])==row["saved_H_row_sha256"],"old50 H row binding")
 candidate,cw=tensors(d["CANDIDATE"]);baseline,bw=tensors(d["BP4"]);center,rw=tensors(d["R"])
 need(sha(d["CANDIDATE"])==CANDIDATE_SHA and len(d["CANDIDATE"])==17592,"fixed candidate original bytes")
 need(d["CANDIDATE"][:17384]==d["BP4"][:17384] and d["CANDIDATE"][17576:17588]==d["BP4"][17576:17588],"all non-B checkpoint bytes")
 need(candidate[:3]==baseline[:3] and all(cw[k]==bw[k]==rw[k] for k in ("network.w1","network.b1")),"original Q147 and common body")
 norm=sum(((x-y)**2 for a,b in zip(candidate,center) for x,y in zip(a,b)),F(0));COUNTS["exact_full196_radius_checks"]+=1
 need(norm<=16 and clean(norm)==hr["candidate_input_gate"]["full196_L2_to_original_R_squared"],"same exact original196 R4")
 for role in ("CANDIDATE","BP4","R"):
  need(hp["files"][role]["sha256"]==sha(d[role]),"same50 original checkpoint pin "+role)
 return ids,legal,labels,selected,rr,bw,cw,{"candidate_sha256":CANDIDATE_SHA,"all_non_B_checkpoint_bytes_unchanged":True,
 "Q147_words_unchanged":True,"common_body_bytes_equal":True,"full196_L2_to_original_R_squared":clean(norm),
 "original_R4_norm_gate_passed":True,"original_H_subset_and50_metadata_bound":True}
def promote(np,words,name,shape,guard):
 b=words["network."+name];v=struct.unpack("<"+"f"*(len(b)//4),b)
 need(all(math.isfinite(x) for x in v),"finite original parameters")
 a=np.array(v,dtype=np.float64).reshape(shape).copy(order="C")
 need(a.flags.owndata and a.flags.c_contiguous and a.flags.aligned,"owned C parameter layout")
 raw=a.tobytes(order="C");need(len(raw)==2*len(b),"promoted extent")
 for j in range(len(b)//4):
  need(raw[8*j:8*(j+1)]==guard["exact_f32_lift_bytes"](b[4*j:4*(j+1)]),"actual exact-lift parameter word")
  COUNTS["F32_to_F64_storage_words_verified"]+=1
 a.flags.writeable=False
 return a
def begin(o,i,arm,op,name):COUNTS[name+"_started"]+=1;o.journal(i,arm,op,0)
def done(o,i,arm,op,name):COUNTS[name+"_completed"]+=1;o.journal(i,arm,op,1)
def head(np,o,i,arm,network,h,legal,target,rounding):
 pre="baseline" if arm==1 else "candidate";prefix=pre.upper()
 begin(o,i,arm,3,pre+"_head")
 out=network["w2"] @ h+network["b2"]
 done(o,i,arm,3,pre+"_head")
 need(out.shape==(4,) and out.dtype==np.dtype("float64") and all(math.isfinite(float(x)) for x in out),"finite4 head")
 o.append(prefix+"_OUT4.f64le",struct.pack("<4d",*out.tolist()));rounding.check()
 begin(o,i,arm,4,pre+"_sigmoid");begin(o,i,arm,5,pre+"_clip")
 clipped=np.clip(out[3],-700,700)
 done(o,i,arm,5,pre+"_clip");begin(o,i,arm,6,pre+"_exp")
 exponent=np.exp(-clipped)
 done(o,i,arm,6,pre+"_exp")
 probability=float(1/(1+exponent))
 done(o,i,arm,4,pre+"_sigmoid")
 need(math.isfinite(probability) and 0<=probability<=1,"finite actual probability")
 o.append(prefix+"_P.f64le",struct.pack("<d",probability));rounding.check()
 begin(o,i,arm,7,pre+"_terminal")
 minus=1-2*probability
 done(o,i,arm,7,pre+"_terminal")
 begin(o,i,arm,8,pre+"_terminal")
 plus=2*probability-1
 done(o,i,arm,8,pre+"_terminal")
 q=[0.,*out[:3].tolist(),minus,plus];need(all(math.isfinite(x) for x in q) and q[4]==-q[5],"finite antisymmetric original terminals")
 raw=struct.pack("<6d",*q);o.append(prefix+"_Q6.f64le",raw);rounding.check()
 begin(o,i,arm,9,pre+"_argmax")
 winner=legal[0]
 for a in legal[1:]:
  if q[a]>q[winner]:winner=a
  COUNTS[pre+"_argmax_comparisons"]+=1
 done(o,i,arm,9,pre+"_argmax")
 begin(o,i,arm,10,pre+"_target_groups")
 passed=[]
 for a in legal:
  if a==target:continue
  ok=q[target]>q[a] if a<target else q[target]>=q[a]
  passed.append(int(ok));COUNTS[pre+"_target_comparisons"]+=1
 done(o,i,arm,10,pre+"_target_groups")
 matched=winner==target;need(matched is all(passed),"independent target comparisons and argmax agree")
 o.append(prefix+"_ACTIONS.uint8",bytes([winner]));o.append(prefix+"_MATCHES.uint8",bytes([int(matched)]))
 o.append(prefix+"_TARGET_COMPARISONS.uint8",bytes(passed))
 return {"winner":winner,"matched":matched,"failed":len(passed)-sum(passed),"qraw":raw}
def route(p,root):
 if p["planned_venue"]=="normal_colab_private_v14":
  name=os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION")
  need(bool(name),"normal private input attestation environment")
  raw=Path(name).read_bytes();need(len(raw)<=65536,"bounded normal attestation")
  a=json.loads(raw)
  need(a["schema"]=="hepta-colab-private-input-attestation-v1" and a["router_binding"]["task_id"]==KEY
  and a["all_file_bytes_verified_before_child"] is True and Path(a["input_root"]).resolve()==root,"normal original private source")
  expect=[{"name":x.name,"bytes":x.stat().st_size,"sha256":sha(x.read_bytes())} for x in sorted(root.iterdir())]
  need(sorted(a["files"],key=lambda x:x["name"])==expect,"normal attestation full16 pins")
  return {"venue":"normal_colab_private_v14","input_attestation_sha256_before_child":sha(raw),"router_binding":a["router_binding"],"normal_input_root":str(root)}
 need(p["planned_venue"]=="local_executor_finite_amendment_v1" and not os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION"),"explicit local venue amendment")
 return {"venue":"local_executor_finite_amendment_v1","cloud_result_claimed":False,"normal_input_root":str(root)}
def archive(top,scientific,summary):
 files=[x for x in sorted(scientific.iterdir()) if x.is_file()]
 need(all(not x.is_symlink() for x in files),"regular output archive")
 manifest={"schema":"hepta.paired2288-fixed-output-archive.v1","scientific_key":KEY,"files":[
 {"path":"scientific/"+x.name,"bytes":x.stat().st_size,"sha256":sha(x.read_bytes())} for x in files],
 "all_actual_scientific_outputs_included":True,"exclusions":["inputs","OUTPUTS.zip","ENTRY_RESULT.json"]}
 body=enc(manifest);need(sum(x.stat().st_size for x in files)<=RAW_CAP,"bounded raw outputs")
 a=top/"OUTPUTS.zip"
 with zipfile.ZipFile(a,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
  z.writestr("ARCHIVE_MANIFEST.json",body)
  for x in files:z.writestr("scientific/"+x.name,x.read_bytes())
 need(a.stat().st_size<=4194304,"one4MiB output archive")
 with zipfile.ZipFile(a) as z:
  need(z.testzip() is None and len(z.namelist())==len(files)+1,"archive complete")
  for x in files:need(z.read("scientific/"+x.name)==x.read_bytes(),"archive exact output bytes")
 b=a.read_bytes()
 result={**summary,"output_archive":{"path":"OUTPUTS.zip","bytes":len(b),"sha256":sha(b),"members":len(files)+1,
 "all_actual_scientific_outputs_included":True,"all_archive_member_bytes_verified":True},"automatic_retry":False}
 r=enc(result);need(len(r)<=65536,"bounded entry result")
 with (top/"ENTRY_RESULT.json").open("xb") as f:f.write(r);f.flush();os.fsync(f.fileno())
 return result
def main():
 base=Path.cwd().resolve();top=base/KEY
 try:top.mkdir(mode=0o700,exist_ok=False)
 except FileExistsError:
  print(json.dumps({"scientific_key":KEY,"error":"create-only claim already exists","automatic_retry":False}),flush=True);return 2
 scientific=top/"scientific";scientific.mkdir(mode=0o700);o=Outputs(scientific)
 p=None;root=None;raw=None;d=None;limits_before=None;profile_before=None;profile_after=None;admission=None;venue=None
 error=None;code=2;denials=[];unchanged=False;stable=False;rows=[];same50=[];historical=[];old_h_diff=[];paired_q_diff=[]
 try:
  budget("protocol gate")
  need(len(sys.argv)==3 and len(sys.argv[2])==64,"protocol path and full SHA")
  path=Path(sys.argv[1]).resolve();root=path.parent;raw=path.read_bytes()
  need(len(raw)<=65536 and sha(raw)==sys.argv[2],"original frozen protocol bytes")
  p=json.loads(raw);need(Path(__file__).resolve()==root/p["worker"]["name"],"pinned worker path")
  need(Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()==root,"exact private input root")
  d=inputs(p,root)
  rt={"__name__":"_paired2288_runtime_guard"};exec(compile(pin(root,p["runtime_guard"]),"pinned_runtime_guard","exec"),rt)
  limits_before=rt["limits"]();venue=route(p,root)
  for k in THREADS:need(os.environ.get(k)=="1","single-thread environment before numerical import")
  o.once("INTENT.json",{"scientific_key":KEY,"protocol_sha256":sha(raw),"candidate_sha256":CANDIDATE_SHA,
  "states":N,"comparisons_per_model":C,"planned_common_body_rows":N,"planned_heads_per_arm":N,
  "limits":limits_before,"venue":venue,"automatic_retry":False})
  o.once("JOURNAL_FORMAT.json",{"record_bytes":8,"struct":"<HBBB3x","fields":["row_uint16","arm_uint8","operation_uint8","phase_uint8","zero_padding3"],
  "arms":{"0":"common_body_or_row","1":"BP4","2":"B49"},"phases":{"0":"intent_before_call","1":"confirmed_return"},
  "operations":{"0":"row","1":"body_GEMV","2":"tanh","3":"head","4":"sigmoid","5":"clip","6":"exp","7":"terminal4","8":"terminal5","9":"argmax","10":"target_group"},
  "successful_event_records":86944,"row_summary_keys":{"i":"state_position","b":"BP4 action","c":"candidate action","t":"target",
  "bm":"BP4 match","cm":"candidate match","bf":"BP4 failed target comparisons","cf":"candidate failed target comparisons",
  "hd":"H words different from old current H","qd":"paired Q0..3 different words"},
  "partial_operation_intents_do_not_prove_return":True,"sync_at_every64_rows_and_final":True})
  gates,denials=rt["runtime_denials_and_inventory"]();o.once("RUNTIME_GATES.json",gates)
  num={"__name__":"_paired2288_exact_numeric"};exec(compile(pin(root,p["numeric_helper"]),"pinned_exact_numeric","exec"),num)
  ids,legal,labels,selected,reference,bw,cw,admission=metadata(d,p,num);o.once("INPUT_AND_CANDIDATE_GATE.json",admission)
  budget("one NumPy import");need("numpy" not in sys.modules,"no early NumPy")
  import numpy as np
  hp={"__name__":"_paired2288_observed_profile"};exec(compile(pin(root,p["profile_helper"]),"pinned_observed_profile","exec"),hp)
  rounding=hp["RoundingGuard"]();profile_before=hp["observe"](np,rounding);o.once("PROFILE_BEFORE.json",profile_before)
  nets=[{},{}]
  for name,shape in (("w1",(48,85)),("b1",(48,)),("w2",(4,48)),("b2",(4,))):nets[0][name]=promote(np,bw,name,shape,rt)
  for name,shape in (("w2",(4,48)),("b2",(4,))):nets[1][name]=promote(np,cw,name,shape,rt)
  need(COUNTS["F32_to_F64_storage_words_verified"]==4520,"all4520 actual promoted words")
  o.once("ARRAY_PROVENANCE.json",{"BP4":{k:rt["layout"](v) for k,v in nets[0].items()},
  "B49_head":{k:rt["layout"](v) for k,v in nets[1].items()},"all_promoted_words_exact":4520,
  "shared_body_from_exact_non_B_checkpoint_bytes":True,"body_computations_per_row":1})
  sel={i:k for k,i in enumerate(selected)}
  for i in range(N):
   budget("row "+str(i));rounding.check();o.journal(i,0,0,0)
   xb=d["X85"][680*i:680*(i+1)];old=d["OLD_H"][384*i:384*(i+1)]
   x=np.frombuffer(xb,dtype="<f8").copy(order="C")
   need(x.shape==(85,) and x.flags.owndata and x.flags.c_contiguous and x.flags.aligned and x.tobytes()==xb,"exact X85 row")
   need(all(math.isfinite(float(v)) for v in x),"finite X")
   begin(o,i,0,1,"body_gemv")
   z=nets[0]["w1"] @ x+nets[0]["b1"]
   done(o,i,0,1,"body_gemv")
   need(z.shape==(48,) and z.dtype==np.dtype("float64") and all(math.isfinite(float(v)) for v in z),"finite preactivation48")
   begin(o,i,0,2,"tanh")
   h=np.tanh(z)
   done(o,i,0,2,"tanh");rounding.check()
   need(h.shape==(48,) and h.dtype==np.dtype("float64") and h.flags.owndata and h.flags.c_contiguous and h.flags.aligned,"original common hidden48 layout")
   need(all(math.isfinite(float(v)) for v in h),"finite hidden48")
   hb=h.tobytes(order="C");o.append("CURRENT_PREACTIVATION48.f64le",z.tobytes(order="C"));o.append("CURRENT_H48.f64le",hb)
   hd=bytes(int(hb[j:j+8]!=old[j:j+8]) for j in range(0,384,8));o.append("OLD_H_WORD_DIFFERENCES.uint8",hd)
   COUNTS["old_H_words_compared"]+=48
   a=head(np,o,i,1,nets[0],h,legal[i],labels[i],rounding)
   b=head(np,o,i,2,nets[1],h,legal[i],labels[i],rounding)
   qd=bytes(int(a["qraw"][8*j:8*j+8]!=b["qraw"][8*j:8*j+8]) for j in range(4))
   o.append("PAIRED_NON_B_WORD_DIFFERENCES.uint8",qd);COUNTS["paired_Q_words_compared"]+=4
   row={"i":i,"b":a["winner"],"c":b["winner"],"t":labels[i],"bm":a["matched"],"cm":b["matched"],
   "bf":a["failed"],"cf":b["failed"],"hd":sum(hd),"qd":sum(qd)}
   encoded=enc(row);need(len(encoded)<=192,"fixed row summary byte cap");o.append("ROW_SUMMARIES.jsonl",encoded);rows.append(row)
   if row["hd"]:old_h_diff.append(i)
   if row["qd"]:paired_q_diff.append(i)
   if i in sel:
    k=sel[i];same50.append(row)
    aa=reference["OLD_HEAD50_Q6"][48*k:48*(k+1)];bb=reference["HEAD50_Q6"][48*k:48*(k+1)]
    am=bytes(int(a["qraw"][8*j:8*j+8]!=aa[8*j:8*j+8]) for j in range(6))
    bm=bytes(int(b["qraw"][8*j:8*j+8]!=bb[8*j:8*j+8]) for j in range(6))
    o.append("HISTORICAL50_BASELINE_WORD_DIFFERENCES.uint8",am);o.append("HISTORICAL50_CANDIDATE_WORD_DIFFERENCES.uint8",bm)
    COUNTS["historical_baseline50_Q_words_compared"]+=6;COUNTS["historical_candidate50_Q_words_compared"]+=6
    historical.append({"state_position":i,"baseline_different_words":sum(am),"candidate_different_words":sum(bm)})
   COUNTS["completed_rows"]+=1;o.journal(i,0,0,1)
   if (i+1)%64==0:o.sync()
  budget("final original-source and profile gates")
  rounding.check();profile_after=hp["observe"](np,rounding);o.once("PROFILE_AFTER.json",profile_after)
  stable=profile_after==profile_before;need(stable,"one unchanged observed paired profile")
  need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual thread after complete paired pass")
  inputs(p,root);need(path.read_bytes()==raw and rt["limits"]()==limits_before,"all original inputs/source/limits unchanged");unchanged=True
  need(COUNTS["body_gemv_started"]==COUNTS["body_gemv_completed"]==COUNTS["tanh_started"]==COUNTS["tanh_completed"]==N,"complete common body")
  for pre in ("baseline","candidate"):
   for op in ("head","sigmoid","clip","exp","argmax","target_groups"):
    need(COUNTS[pre+"_"+op+"_started"]==COUNTS[pre+"_"+op+"_completed"]==N,"complete paired operation")
   need(COUNTS[pre+"_terminal_started"]==COUNTS[pre+"_terminal_completed"]==2*N and
   COUNTS[pre+"_argmax_comparisons"]==COUNTS[pre+"_target_comparisons"]==C,"complete original paired comparisons")
  need(COUNTS["journal_events"]==86944 and COUNTS["completed_rows"]==N and len(same50)==50,"complete fixed scopes")
  need(COUNTS["paired_Q_words_compared"]==9152 and COUNTS["old_H_words_compared"]==109824,"complete word comparisons")
  need(COUNTS["historical_baseline50_Q_words_compared"]==COUNTS["historical_candidate50_Q_words_compared"]==300,"all historical50 words")
  code=0
 except BaseException as exc:
  error={"phase":PHASE,"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
 complete=bool(code==0 and unchanged and stable and len(rows)==N)
 regression=[r["i"] for r in rows if r["bm"] and not r["cm"]]
 correction=[r["i"] for r in rows if not r["bm"] and r["cm"]]
 candidate_bad=[r["i"] for r in rows if not r["cm"]];baseline_bad=[r["i"] for r in rows if not r["bm"]]
 all_passed=complete and not candidate_bad
 def summary(rs):
  return {"rows":len(rs),"baseline_matches":sum(r["bm"] for r in rs),"candidate_matches":sum(r["cm"] for r in rs),
  "corrections":sum(not r["bm"] and r["cm"] for r in rs),"regressions":sum(r["bm"] and not r["cm"] for r in rs),
  "both_incorrect":sum(not r["bm"] and not r["cm"] for r in rs),"action_changes":sum(r["b"]!=r["c"] for r in rs)}
 result={"schema":"hepta.belief49-paired2288-result.v1","scientific_key":KEY,"candidate_sha256":CANDIDATE_SHA,
 "status":"PAIRED2288_ALL_CANDIDATE_TARGETS_PASSED" if all_passed else "PAIRED2288_COMPLETED_WITH_TARGET_FAILURES" if complete else "INCOMPLETE_PRESERVE_NO_RETRY",
 "scientific_completed":complete,"actual_all2288_candidate_targets_passed":all_passed,
 "no_baseline_correct_target_regressions":bool(complete and not regression),"summary":summary(rows),
 "fixed_domain_summaries":{"design161":summary(rows[:1387]),"fresh128":summary(rows[1387:]),"original_same50":summary(same50)},
 "baseline_failure_positions":baseline_bad,"candidate_failure_positions":candidate_bad,"correction_positions":correction,"regression_positions":regression,
 "action_change_positions":[r["i"] for r in rows if r["b"]!=r["c"]],
 "old_H_different_words":sum(r["hd"] for r in rows),"old_H_different_rows":old_h_diff,
 "paired_non_B_different_words":sum(r["qd"] for r in rows),"paired_non_B_different_rows":paired_q_diff,
 "historical50_word_comparison":historical,"counts":dict(COUNTS),"candidate_gate":admission,
 "input_source_pins_unchanged":unchanged,"paired_numeric_profile_unchanged":stable,"route":venue,"observed_limits":limits_before,
 "matched_current_platform_two_arm_forward":complete,"raw_world_represent_rerun":False,"old_H_or_LP_replaced":False,
 "fixed_labels_not_equal_NDU_value":True,"NDU_or_value_law_qualification":False,"new_OOS_qualification":False,
 "all_candidate_FP_domain_proved":False,"global_subnormal_control_proved":False,"deployment_eligible":False,
 "automatic_retry":False,"CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
 "maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"actual_python_denial_attempts":denials,
 "outputs":o.pins(),"error":error,"exit_code":code}
 if profile_before is not None and d is not None:
  _,rr=refs(d["REFERENCE"])
  result["historical_profile_comparison"]={k:{"same_complete_profile":profile_before==json.loads(rr[k]),
  "different_top_level_fields":sorted(q for q in set(profile_before)|set(json.loads(rr[k])) if profile_before.get(q)!=json.loads(rr[k]).get(q))}
  for k in ("HEAD50_PROFILE","OLD_HEAD50_PROFILE","OLD_H_PROFILE")}
 o.once("RESULT.json",result);o.close()
 record=archive(top,scientific,{"schema":"hepta.paired2288-entry-result.v1","scientific_key":KEY,
 "scientific_completed":complete,"scientific_status":result["status"],"candidate_sha256":CANDIDATE_SHA,"worker_exit_code":code,
 "worker_CPU_seconds":result["CPU_seconds"],"worker_wall_seconds":result["wall_seconds"],
 "all_original2288_candidate_targets_passed":all_passed,"deployment_eligible":False,"error":error})
 print(json.dumps(record,sort_keys=True,separators=(",",":")),flush=True)
 return code
if __name__=="__main__":sys.exit(main())
