"""Independent saved-only integer/byte audit; no producer or numeric-runtime import."""
import time
ENTRY=time.monotonic()
import ast,array,hashlib,io,json,math,os,resource,signal,stat,struct,sys,traceback,zipfile
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PLAN=json.loads((ROOT/"INPUT_PLAN.json").read_bytes())
SUCCESS_DEADLINE=ENTRY+55
def stop(*_):raise TimeoutError("saved-only audit fixed deadline")
signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
signal.setitimer(signal.ITIMER_REAL,max(.001,SUCCESS_DEADLINE-time.monotonic()))
resource.setrlimit(resource.RLIMIT_CPU,(50,51));resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
def need(v,m):
 if not v:raise AssertionError(m)
def due():need(time.monotonic()<SUCCESS_DEADLINE,"ABSOLUTE_AUDIT_DEADLINE")
def digest(raw):return hashlib.sha256(raw).hexdigest()
def wire(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def clean_path(p):
 p=Path(p);need(p.is_absolute() and p.resolve()==p,"CANONICAL_PATH");return p
def sid(s):return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
AUDIT={"file_hash_verifications":0,"file_hash_bytes":0,"npz_archives_CRC_checked":0,
 "npz_members_CRC_checked":0,"npz_arrays_header_parsed":0,"integer_scored_arrays":0,
 "integer_scored_rows":0,"integer_scored_masked_positions":0,"coordinate_sets_checked":0,
 "model_imports":0,"numpy_imports":0,"SDK_imports":0,"RNG_calls":0,"new_forward":0,
 "new_backward":0,"new_optimizer_steps":0,"new_native":0,"new_reference_VM":0,
 "new_teacher":0,"new_test_builder":0,"child_processes":0}
PINS={};STATS={};RAW={};ARCHIVE={};CRC=[]
TASKS=Path("/home/qian-qi/HeptaRuntimeTasks")
SC=clean_path(PLAN["scientific_root"]);EX=clean_path(PLAN["execution_root"])
need(ROOT==clean_path(PLAN["audit_root"]) and ROOT!=SC and not ROOT.is_relative_to(EX),"NEW_AUDIT_ROOT")
for d in PLAN["bootstrap_files"]:PINS[d["path"]]=d
def bind(d):
 need(type(d)==dict and type(d["bytes"]) is int and 0<=d["bytes"]<=2*1024**3 and len(d["sha256"])==64,"FIXED_DESCRIPTOR")
 p=clean_path(d["path"]);old=PINS.get(str(p))
 need(old is None or (old["bytes"],old["sha256"])==(d["bytes"],d["sha256"]),"NO_REBOUND_INPUT")
 PINS[str(p)]={"path":str(p),"bytes":d["bytes"],"sha256":d["sha256"]};return PINS[str(p)]
def check(d,keep=False):
 due();d=bind(d);p=Path(d["path"]);s=p.lstat()
 need(stat.S_ISREG(s.st_mode) and not p.is_symlink() and s.st_size==d["bytes"],"REGULAR_FIXED_INPUT")
 h=hashlib.sha256();pieces=[];n=0
 with p.open("rb") as f:
  while True:
   q=f.read(1024**2)
   if not q:break
   n+=len(q);need(n<=d["bytes"],"INPUT_GREW");h.update(q)
   if keep:pieces.append(q)
 need(sid(s)==sid(p.stat()) and n==d["bytes"] and h.hexdigest()==d["sha256"],"ORIGINAL_BYTES_SHA")
 STATS[str(p)]=sid(s);AUDIT["file_hash_verifications"]+=1;AUDIT["file_hash_bytes"]+=n
 if keep:
  result=b"".join(pieces);RAW[str(p)]=result;return result
def read(d):
 p=d["path"];bind(d)
 if p not in RAW:return check(d,True)
 need(digest(RAW[p])==d["sha256"] and len(RAW[p])==d["bytes"],"IMMUTABLE_RAW_CACHE");return RAW[p]
def js(d):return json.loads(read(d))
def add_archive(name,d):
 name=str(name);need(name and not name.startswith("/") and ".." not in name.split("/"),"SAFE_MEMBER")
 d=bind(d);need(name not in ARCHIVE,"NO_ARCHIVE_DUPLICATE");ARCHIVE[name]=d
def write(name,raw):
 due();need(type(raw)==bytes,"OUTPUT_BYTES")
 p=ROOT/name;need(p.resolve().is_relative_to(ROOT),"AUDIT_OUTPUT_ONLY");p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:os.fchmod(f.fileno(),0o600);f.write(raw);f.flush();os.fsync(f.fileno())
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 need(p.read_bytes()==raw,"AUDIT_OUTPUT_READBACK")
 return {"path":str(p),"bytes":len(raw),"sha256":digest(raw)}
def guard(event,args):
 if event=="import" and args and str(args[0]).split(".")[0] in {"numpy","torch","weightcode","hepta","random","secrets","subprocess","ctypes","multiprocessing"}:raise PermissionError("NO_TARGET_OR_RANDOM_IMPORT")
 if event in ("subprocess.Popen","os.system","os.fork","os.posix_spawn","socket.connect"):raise PermissionError("NO_NEW_PROCESS_OR_NETWORK")
 if event=="open" and args and isinstance(args[0],(str,bytes,os.PathLike)):
  raw=os.fsdecode(args[0]);p=Path(raw);need(p.is_absolute(),"NO_RELATIVE_FILE_OPEN")
  mode=args[1] if len(args)>1 else None;flags=args[2] if len(args)>2 else 0
  writing=(isinstance(mode,str) and any(x in mode for x in "wax+")) or (isinstance(flags,int) and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
  if writing:need(p.resolve().is_relative_to(ROOT),"AUDIT_CANNOT_WRITE_ORIGINAL")
  elif p.is_relative_to(TASKS):need(str(p) in PINS or p.is_relative_to(ROOT),"BOUND_READ_ONLY")
need(not any(k.split(".")[0] in {"numpy","torch","weightcode","hepta","ctypes"} for k in sys.modules),"NO_PRELOADED_TARGET_RUNTIME")
sys.addaudithook(guard)
def desc_name(name):return next(d for d in PLAN["bootstrap_files"] if Path(d["path"]).name==name)

class Npy:
 def __init__(self,raw):
  need(raw[:6]==b"\x93NUMPY" and raw[6:8] in (b"\x01\x00",b"\x02\x00"),"NPY_VERSION")
  w=2 if raw[6]==1 else 4;hlen=int.from_bytes(raw[8:8+w],"little")
  need(hlen<=65536 and 8+w+hlen<=len(raw),"NPY_HEADER_BOUND")
  h=ast.literal_eval(raw[8+w:8+w+hlen].decode("latin1"))
  need(set(h)=={"descr","fortran_order","shape"} and h["fortran_order"] is False,"C_NPY_NO_OBJECT")
  self.dtype=h["descr"];self.shape=h["shape"]
  need(type(self.dtype)==str and self.dtype in ("|i1","|u1","|b1","<i8","<u8","<i4","<u4","<f4","<f8"),"FIXED_NUMERIC_DTYPE")
  need(type(self.shape)==tuple and len(self.shape)<=4 and all(type(n)is int and 0<=n<=2000000 for n in self.shape),"BOUNDED_SHAPE")
  self.size=math.prod(self.shape);item=int(self.dtype[2:]);self.raw=raw[8+w+hlen:]
  need(len(self.raw)==self.size*item,"EXACT_NPY_EXTENT")
  AUDIT["npz_arrays_header_parsed"]+=1
 def integers(self):
  need(self.dtype in ("|i1","|u1","|b1","<i8","<u8","<i4","<u4"),"INTEGER_ARRAY_ONLY")
  if self.dtype in ("|u1","|b1"):return self.raw
  fmt={"|i1":"b","<i8":"q","<u8":"Q","<i4":"i","<u4":"I"}[self.dtype]
  a=array.array(fmt);a.frombytes(self.raw);need(sys.byteorder=="little","LITTLE_ENDIAN_AUDIT");return a
 def metadata(self):return {"shape":list(self.shape),"dtype":self.dtype,"bytes":len(self.raw)}
def npz(d,choose=None):
 raw=read(d);out={};members=[]
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  rows=z.infolist();names=[i.filename for i in rows]
  need(len(names)==len(set(names)) and 0<len(names)<=512,"NPZ_FINITE_UNIQUE_MEMBERS")
  need(all(n.endswith(".npy") and "/" not in n and "\\" not in n for n in names),"NPZ_TOP_LEVEL_NPY")
  need(sum(i.file_size for i in rows)<=32*1024**2 and all(not i.flag_bits&1 and i.compress_type in (0,8) for i in rows),"NPZ_INFLATION_BOUND")
  for row in rows:
   payload=z.read(row)
   members.append({"name":row.filename,"bytes":len(payload),"sha256":digest(payload),"crc32":row.CRC})
   k=row.filename[:-4]
   if choose is None or k in choose:out[k]=Npy(payload)
  need(choose is None or set(out)==set(choose),"EXACT_SELECTED_NPZ_KEYS")
 AUDIT["npz_archives_CRC_checked"]+=1;AUDIT["npz_members_CRC_checked"]+=len(members)
 CRC.append({"path":d["path"],"sha256":d["sha256"],"members":members});return out
def canonical(arrays,patches=None):
 h=hashlib.sha256();patches=patches or {}
 for key in sorted(arrays):
  a=arrays[key];h.update(key.encode());h.update(b"\0");h.update(a.dtype.encode());h.update(b"\0")
  h.update(",".join(str(n) for n in a.shape).encode());h.update(b"\0")
  if key not in patches:h.update(a.raw)
  else:
   offset,raw=patches[key];need(0<=offset<=len(a.raw)-len(raw),"BYTE_PATCH_EXTENT")
   h.update(a.raw[:offset]);h.update(raw);h.update(a.raw[offset+len(raw):])
 return h.hexdigest()
def fraction_wire(x):return {"numerator":x.numerator,"denominator":x.denominator}
def independent_contrasts(correct,n):
 a,b,c,d=(Fraction(correct[x],n) for x in ("E0_O0","E1_O0","E0_O1","E1_O1"))
 return {"cell_correct":correct,"denominator":n,"contrasts":{
 "exposure_at_O0":fraction_wire(b-a),"exposure_at_O1":fraction_wire(d-c),
 "order_at_E0":fraction_wire(c-a),"order_at_E1":fraction_wire(d-b),
 "interaction":fraction_wire(d-c-b+a)},
 "scope":"one fixed public session; no CI or test-selected winner","primary_checkpoint":300}
def score(pred,y,mask,n):
 need(pred.dtype=="|i1" and pred.shape==(n,59),"PREDICTION_RAW_INT8")
 p=pred.integers();need(all(0<=v<7 for v in p),"TOKEN_RANGE")
 correct=tokens=token_n=0;row_flags=[]
 for row in range(n):
  ok=True
  for col in range(59):
   i=row*59+col
   if mask[i]:
    same=p[i]==y[i];tokens+=int(same);token_n+=1;ok=ok and same
  correct+=int(ok);row_flags.append(ok)
 AUDIT["integer_scored_arrays"]+=1;AUDIT["integer_scored_rows"]+=n;AUDIT["integer_scored_masked_positions"]+=token_n
 return {"correct":correct,"rows":n,"tokens_correct":tokens,"tokens":token_n},row_flags
def coord_support(base,coords,fit,renames):
 need(set(coords)==set(renames),"EXACT_THREE_SAVED_COORDINATE_ARRAYS")
 patches={};changed=0
 for key,(target,shape,byte_offset) in renames.items():
  a=coords[key];need(a.dtype=="<f4" and a.shape==shape,"RAW_F32_COORDINATE_LAYOUT")
  need(all((w&0x7f800000)!=0x7f800000 for (w,) in struct.iter_unpack("<I",a.raw)),"FINITE_COORDINATES")
  original=base[target].raw[byte_offset:byte_offset+len(a.raw)]
  changed+=sum(a.raw[i:i+4]!=original[i:i+4] for i in range(0,len(a.raw),4))
  patches[target]=(byte_offset,a.raw)
 need(changed<=257 and canonical(base,patches)==fit["canonical_sha256"],"STREAMING_257_COORDINATE_COMMITMENT")
 if "changed_words" in fit:need(changed==fit["changed_words"],"EXACT_CHANGED_WORDS")
 AUDIT["coordinate_sets_checked"]+=1
 return {"tag":fit["tag"],"changed_raw_words":changed,"support_cap":257,
 "canonical_sha256":fit["canonical_sha256"],"full_image_materialized":False,
 "unmodified_parent_bytes_streamed_into_canonical_hash":True,
 "historical_live_tensor_support_inferred_from_saved_source_and_commitments":True}

def audit():
 due()
 for d in PLAN["bootstrap_files"]:check(d,True)
 owner=js(desc_name("OWNER_TERMINAL.json"));result=js(desc_name("RESULT.json"))
 counts=js(desc_name("INTEGER_COUNTS_AND_CONTRASTS.json"));manifest=js(desc_name("ARTIFACT_MANIFEST.json"))
 cfg=js(desc_name("RUN_CONFIG.json"));freeze=js(desc_name("SOURCE_FREEZE.json"))
 worker=js(desc_name("WORKER_TERMINAL.json"));seal=js(desc_name("ALL_TRAINING_AND_CHOICES_SEALED.json"))
 provider=PLAN["provider"]
 need(provider["job_id"]=="1a2d17b4910-5600-d74" and provider["state"]=="succeeded"
  and provider["exit_code"]==0 and provider["output_complete"] and provider["output_durable"]
  and provider["terminal_publication_confirmed"] and not provider["timed_out"],"REAL_ORIGINAL_PROVIDER_TERMINAL")
 need(owner["status"]==worker["status"]==result["status"]=="completed" and owner["failure"] is None
  and worker["failure"] is None and owner["worker_first_observed_returncode"]==0
  and owner["cleanup"]["worker_reaped"] and owner["cleanup"]["all_direct_children_reaped"]
  and owner["cleanup"]["worker_returncode"]==0,"ORIGINAL_OWNER_WORKER_SUCCESS")
 need(worker["result"]==desc_name("RESULT.json"),"ORIGINAL_RESULT_BINDING")
 need(result["config"]==desc_name("RUN_CONFIG.json") and result["source_freeze"]==desc_name("SOURCE_FREEZE.json")
  and result["seal"]==desc_name("ALL_TRAINING_AND_CHOICES_SEALED.json")
  and result["integer_contrast_artifact"]==desc_name("INTEGER_COUNTS_AND_CONTRASTS.json"),"RESULT_CHAIN")
 need(owner["artifact_manifest"]==desc_name("ARTIFACT_MANIFEST.json"),"ACTUAL_MANIFEST_BINDING")
 need(freeze["revision"]==2 and freeze["source_members"]==len(freeze["files"])==14,"ORIGINAL_FROZEN_SOURCE_SET")
 for d in freeze["files"]:
  rel=d["relative_path"];need(not Path(rel).is_absolute() and ".." not in Path(rel).parts,"SOURCE_RELATIVE")
  v={"path":str(SC/rel),"bytes":d["bytes"],"sha256":d["sha256"]}
  check(v,True);add_archive("source/"+rel,v)
 for name in ("SOURCE_FREEZE.json","RUN_CONFIG.json","FINAL_SOURCE_REVIEW.json"):
  add_archive("source_actual/"+name,desc_name(name))
 original_freeze=js(cfg["input_freeze"]);saved=js(cfg["saved_inputs"])
 need(len(original_freeze["files"])==355 and len(saved["files"])==13,"FROZEN_ORIGINAL_AND_SAVED_COUNTS")
 original_rows=original_freeze["files"]
 need(len({d["path"] for d in original_rows})==355,"ORIGINAL_UNIQUE_FILE_PATHS")
 for d in original_rows:check(d,False)
 saved_by_role={d["role"]:d for d in saved["files"]}
 need(len(saved_by_role)==13,"SAVED_UNIQUE_ROLES")
 for d in saved["files"]:
  check(d,True);add_archive("inherited/"+d["role"]+"/"+Path(d["path"]).name,d)
 for key in ("metadata_receipt","preparation_costs"):
  d=cfg[key];check(d,True);add_archive("source_actual/"+Path(d["path"]).name,d)
 metadata=js(cfg["metadata_receipt"])
 review=js(cfg["final_review"])
 need(metadata["status"]=="completed_source_input_metadata" and metadata["all_bound_files_preserved"]
  and metadata["source_freeze_sha256"]==cfg["source_freeze"]["sha256"]
  and review["review_pass"] is True and review["scientific_execution_admitted"] is True
  and review["metadata_receipt_sha256"]==cfg["metadata_receipt"]["sha256"],"REAL_METADATA_SOURCE_GATE")
 need(len(manifest["files"])==64 and manifest["excludes_itself_and_later_owner_terminal"] is True,"COMPLETE_CURRENT_MANIFEST_SCOPE")
 byrel={}
 for d in manifest["files"]:
  rel=d["relative_path"];need(rel not in byrel and not Path(rel).is_absolute() and ".." not in Path(rel).parts
    and Path(d["path"])==EX/rel,"EXACT_MANIFEST_MEMBER_PATH")
  byrel[rel]=d;check(d,True);add_archive("execution/"+rel,d)
 add_archive("execution/ARTIFACT_MANIFEST.json",desc_name("ARTIFACT_MANIFEST.json"))
 add_archive("execution/OWNER_TERMINAL.json",desc_name("OWNER_TERMINAL.json"))
 present=set()
 for directory,dirs,files in os.walk(EX,followlinks=False):
  need(all(not (Path(directory)/x).is_symlink() for x in dirs),"NO_EXECUTION_DIR_LINK")
  for name in files:
   p=Path(directory)/name;need(not p.is_symlink(),"NO_EXECUTION_FILE_LINK")
   present.add(p.relative_to(EX).as_posix())
 need(present==set(byrel)|{"ARTIFACT_MANIFEST.json","OWNER_TERMINAL.json"},"EVERY_CURRENT_EXECUTION_FILE_ARCHIVED")
 need(result["counts"]==worker["counts"] and result["additional_counts"]==worker["additional_counts"],"CONSISTENT_FINAL_COUNTS")
 expected={"train_forward_returns":900,"backward_returns":900,"optimizer_returns":900,
  "torch_manual_seed_calls":4,"torch_rebuild_returns":4,"checkpoint_forward_returns":12,
  "snapshots_persisted":12,"trajectories_returned":3,"snapshots_evaluated":12,
  "numpy_forward_returns":49,"numpy_forward_rows":42881,"numpy_chunks_source_inferred_completed":97,
  "gradient_mask_applications":2700,"gradient_diagnostics_persisted":6}
 need(all(result["counts"][k]==v for k,v in expected.items()),"FIXED_SUCCESS_ACCOUNTING")
 need(seal["snapshot_count"]==len(seal["snapshots"])==len(result["new_arms"])==12
  and seal["test_array_semantic_decode_started"] is False and seal["selected_winner"] is None
  and seal["counts"]["snapshots_evaluated"]==0 and seal["counts"]["trajectories_returned"]==3,
  "TRAINING_SEAL_PRECEDES_SCORING")
 cells=("E0_O0_gold_fold_forward","E1_O1_teacher_reverse","E0_O1_gold_fold_reverse")
 tags=[cell+"_step"+str(step) for cell in cells for step in (10,30,100,300)]
 need([x["tag"] for x in result["new_arms"]]==tags and [x["tag"] for x in seal["snapshots"]]==tags,"PREDECLARED_TWELVE_SNAPSHOTS")
 event_rows=[json.loads(line) for line in read(byrel["outputs/EVENTS.jsonl"]).splitlines()]
 need(len(event_rows)==2701,"EXACT_SAVED_TRAINING_AND_GOLD_EVENT_COUNT")
 previous=-1.
 for j,event in enumerate(event_rows):
  need(type(event["elapsed_s"]) in (int,float) and math.isfinite(event["elapsed_s"]) and event["elapsed_s"]>=previous,"MONOTONE_RECORDED_EVENT_CLOCK")
  previous=event["elapsed_s"]
  if j<2700:
   cell=cells[j//900];step=(j%900)//3+1;kind=("train_forward_intent","train_forward_return","step_return")[j%3]
   need(event["phase"]=="three_fixed_trajectories" and event["cell"]==cell
    and event["step"]==step and event["event"]==kind,"EXACT_RECORDED_TRAINING_ORDER")
  else:
   need(event["event"]=="saved_gold_return" and event["phase"]=="saved_gold_after_all_choices_sealed"
    and event["seal_sha256"]==result["seal"]["sha256"]
    and event["gold_bytes_sha256"]==saved_by_role["gold_mask_order"]["sha256"]
    and event["test_builder_calls"]==0,"RECORDED_GOLD_AFTER_ALL_900_RETURNS")
 need(EX.joinpath("outputs/ALL_TRAINING_AND_CHOICES_SEALED.json").stat().st_mtime_ns
   <= EX.joinpath("outputs/new_predictions.npz").stat().st_mtime_ns,"SAVED_FILE_TIME_CONSISTENCY_ONLY")
 # No claim that source/event-order evidence is an OS trace of every historical memory read.
 identity=PLAN["original_identity_source"];check(identity,True);add_archive("official_canonical_source.py",identity)
 need(read(identity)==(ROOT/"OFFICIAL_CANONICAL_IDENTITY_SOURCE.py").read_bytes(),"INDEPENDENT_HASH_SPEC_ORIGINAL")
 base_desc=PLAN["base_npz"];check(base_desc,True);add_archive("inherited/base_model.npz",base_desc)
 base=npz(base_desc)
 need(len(base)==70 and sum(a.size for a in base.values())==803975
  and all(a.dtype=="<f4" for a in base.values()) and canonical(base)==PLAN["parent_canonical"],"ORIGINAL_PARENT_CANONICAL")
 need(base["tok_emb.weight"].shape==(17,128) and base["head.weight"].shape==(7,128)
  and base["head.bias"].shape==(7,),"EXACT_EDIT_LAYOUT")
 coords_review=[]
 rename={"tok_emb_row7":("tok_emb.weight",(128,),7*128*4),
  "head_weight_row3":("head.weight",(128,),3*128*4),"head_bias3":("head.bias",(1,),3*4)}
 coordinate_paths=set()
 for fit in result["new_arms"]:
  due();tag=fit["tag"];fd=byrel["outputs/"+tag+"_fit.json"];old_fit=js(fd)
  need({k:v for k,v in fit.items() if k!="readout"}==old_fit and old_fit in seal["snapshots"],"SEALED_FIT_EQUALS_RESULT")
  coord=fit["coordinates"];need(coord["path"]==str(EX/"outputs"/(tag+"_coordinates.npz")),"FIXED_COORDINATE_FILE")
  coordinate_paths.add(coord["path"]);a=npz(coord)
  need(canonical(a)==coord["canonical_sha256"] and {k:v.metadata() for k,v in a.items()}==coord["arrays"],"COORDINATE_RAW_CANONICAL_METADATA")
  coords_review.append(coord_support(base,a,fit,rename))
  need(js(byrel["outputs/"+tag+"_readout.json"])==fit,"SAVED_PER_ARM_READOUT_EXACT")
 prior=js(saved_by_role["prior_result"]);primary=[x for x in prior["adam"] if x["tag"]=="adam_lr0.001_step300"]
 need(len(primary)==1,"ONE_SAVED_PRIMARY");primary=primary[0]
 old_coords=npz(saved_by_role["prior_primary_coordinates"])
 coords_review.append(coord_support(base,old_coords,primary,
  {"tok_emb_jump":("tok_emb.weight",(128,),7*128*4),"head_jump":("head.weight",(128,),3*128*4),"bias_jump":("head.bias",(1,),3*4)}))

 gold=npz(saved_by_role["gold_mask_order"])
 need(set(gold)=={"x","y","idx","part","n_cmd","n_act","supervised_mask"},"FROZEN_GOLD_KEYS")
 need(canonical({k:v for k,v in gold.items() if k!="supervised_mask"})==PLAN["test_canonical"],"EXACT_FROZEN_GOLD_ORDER")
 need(gold["x"].dtype==gold["y"].dtype=="<i8" and gold["x"].shape==gold["y"].shape==(3568,59)
  and gold["supervised_mask"].dtype=="|b1" and gold["supervised_mask"].shape==(3568,59),"EXACT_GOLD_SHAPES")
 for key in ("idx","part","n_cmd","n_act"):
  need(gold[key].dtype=="<i8" and gold[key].shape==(3568,),"GOLD_ROW_METADATA")
 y=gold["y"].integers();mask=gold["supervised_mask"].raw;idx=gold["idx"].integers();part=gold["part"].integers()
 need(all(v in (0,1) and bool(v)==(label!=-1) for v,label in zip(mask,y))
  and all(label==-1 or 0<=label<7 for label in y),"EXACT_MASKED_LABELS")
 need(all(sum(mask[i*59:(i+1)*59])==48 for i in range(3568)),"48_SUPERVISED_TOKENS_INCLUDING_END")
 need(all(v==1 for v in part[:2568]) and all(v==2 for v in part[2568:])
  and all(idx[i]<idx[i+1] for i in range(2567))
  and all(idx[i]<idx[i+1] for i in range(2568,3567)),"EXACT_NEW_OLD_PARTITION_ORDER")
 pred=npz(result["predictions"])
 expected_keys={tag+"_"+split for tag in tags for split in ("new","old")}
 need(set(pred)==expected_keys and canonical(pred)==result["predictions"]["canonical_sha256"]
  and {k:v.metadata() for k,v in pred.items()}==result["predictions"]["arrays"],"ALL24_NEW_PREDICTION_IDENTITIES")
 inherited_tags=("base","published_child","adam_lr0.001_step300")
 old_keys={tag+"_"+split for tag in inherited_tags for split in ("new","old")}
 old_pred=npz(saved_by_role["prior_predictions"],old_keys)
 tables={"inherited":{},"new_snapshots":{}};flags={}
 for group,taglist,arr in (("inherited",inherited_tags,old_pred),("new_snapshots",tags,pred)):
  for tag in taglist:
   tables[group][tag]={}
   for split,start,n in (("new",0,2568),("old",2568,1000)):
    due();s,f=score(arr[tag+"_"+split],y[start*59:(start+n)*59],mask[start*59:(start+n)*59],n)
    tables[group][tag][split]=s;flags[(tag,split)]=f
 need(tables["inherited"]==counts["inherited"] and tables["new_snapshots"]==counts["new_snapshots"],"ALL30_INTEGER_COUNTS_INDEPENDENTLY_EQUAL")
 for group,taglist in (("inherited",inherited_tags),("new_snapshots",tags)):
  for tag in taglist:
   if group=="new_snapshots":ro=next(x for x in result["new_arms"] if x["tag"]==tag)["readout"]
   elif tag=="adam_lr0.001_step300":ro=primary["readout"]
   else:ro=prior[tag]
   for split in ("new","old"):
    s=tables[group][tag][split];r=ro[split];base_flags=flags[("base",split)];cur=flags[(tag,split)]
    need(r["n"]==s["rows"] and r["em_child"]==s["correct"]/s["rows"]
      and r["token_acc_child"]==s["tokens_correct"]/s["tokens"]
      and r["fixed"]==sum(not a and z for a,z in zip(base_flags,cur))
      and r["broken"]==sum(a and not z for a,z in zip(base_flags,cur)),"OFFICIAL_READOUT_INTEGER_PAIR_CONSISTENCY")
 factorial={}
 for split,n in (("new",2568),("old",1000)):
  values={cell:tables["new_snapshots"][tag][split]["correct"] for cell,tag in
   (("E0_O0",cells[0]+"_step300"),("E1_O1",cells[1]+"_step300"),("E0_O1",cells[2]+"_step300"))}
  values["E1_O0"]=tables["inherited"]["adam_lr0.001_step300"][split]["correct"]
  factorial[split]=independent_contrasts(values,n)
 need(factorial==counts["step300_factorial"]==result["factorial_step300"],"INDEPENDENT_EXACT_FACTORIAL_CONTRASTS")
 need(AUDIT["integer_scored_arrays"]==30 and AUDIT["integer_scored_rows"]==53520
  and AUDIT["integer_scored_masked_positions"]==2568960,"EXACT_NEW_AUDIT_SCORE_COUNTS")
 old_schedule=npz(saved_by_role["batch_schedule"])
 need(set(old_schedule)=={"permutation_0","permutation_1","batch_row_indices"},"ORIGINAL_SAVED_SCHEDULE_KEYS")
 perm=[]
 for key in ("permutation_0","permutation_1"):
  a=old_schedule[key];need(a.dtype=="<i8" and a.shape==(14232,),"ORIGINAL_PERMUTATION_SHAPE")
  v=a.integers();need(len(set(v))==14232 and min(v)==0 and max(v)==14231,"ORIGINAL_PERMUTATION_CONTENT")
  perm.extend(v)
 orig=old_schedule["batch_row_indices"];need(orig.dtype=="<i8" and orig.shape==(300,65),"ORIGINAL_BATCH_TABLE")
 orig=orig.integers();need(list(orig)==perm[:19500],"ORIGINAL_FROZEN_PREFIX_TABLE")
 sched_json=js(byrel["outputs/FIXED_SCHEDULES.json"]);sched=npz(sched_json["artifact"])
 need(set(sched)==set(cells)|{"teacher_histogram","folded_gold_histogram"},"FIXED_THREE_CELLS_HISTOGRAMS")
 need(canonical(sched)==sched_json["artifact"]["canonical_sha256"],"DERIVED_SCHEDULE_CANONICAL")
 schedule_values={}
 teacher_hist=[0]*14232;gold_hist=[0]*65
 for v in orig:teacher_hist[v]+=1;gold_hist[(14167+(v%65) if v<14167 else v)-14167]+=1
 for cell in cells:
  a=sched[cell];need(a.dtype=="<i8" and a.shape==(300,65),"FIXED_DERIVED_TABLE")
  values=a.integers();schedule_values[cell]=values
  for step in range(300):
   source_step=step if cell==cells[0] else 299-step
   for col in range(65):
    old=orig[source_step*65+col]
    expected=old if cell==cells[1] else (14167+(old%65) if old<14167 else old)
    need(values[step*65+col]==expected,"EVERY_SAVED_INDEX_MATCHES_DECLARED_LABEL_BLIND_MAP")
 need(list(sched["teacher_histogram"].integers())==teacher_hist
  and list(sched["folded_gold_histogram"].integers())==gold_hist,"FULL_ENDPOINT_EXPOSURE_HISTOGRAMS")
 need(sorted(schedule_values[cells[0]])==sorted(schedule_values[cells[2]])
  and sorted(orig)==sorted(schedule_values[cells[1]]),"ENDPOINT_MULTISET_EQUAL_ONLY")
 for cell in cells:
  for step in (1,300):
   d=byrel["outputs/"+cell+"_step"+str(step)+"_gradient.npz"];a=npz(d)
   need(set(a)=={"row_indices","gradient_f32"} and a["row_indices"].dtype=="<i8"
    and a["row_indices"].shape==(65,) and a["gradient_f32"].dtype=="<f4"
    and a["gradient_f32"].shape==(257,),"SAVED_GRADIENT_DIAGNOSTIC_LAYOUT")
   need(list(a["row_indices"].integers())==list(schedule_values[cell][(step-1)*65:step*65]),"SAVED_DIAGNOSTIC_BATCH_IDENTITY")
   need(all(w&0x7f800000!=0x7f800000 for w, in struct.iter_unpack("<I",a["gradient_f32"].raw)),"FINITE_SAVED_GRADIENT_WORDS")
 # CRC remaining opaque inherited NPZs, including saved teacher, without regenerating or decoding teacher.
 crc_paths={r["path"] for r in CRC}
 for d in [*saved["files"],*byrel.values()]:
  if d["path"].endswith(".npz") and d["path"] not in crc_paths:
   npz(d,set());crc_paths.add(d["path"])
 need(AUDIT["coordinate_sets_checked"]==13,"TWELVE_NEW_AND_ONE_INHERITED_COORDINATE_COMMITMENT")
 for p,oldstat in STATS.items():need(sid(Path(p).stat())==oldstat,"NO_ORIGINAL_FILE_CHANGED_DURING_AUDIT")
 report={"schema":"hepta.scan-exposure-order.saved-only-independent-audit.v1","review_pass":True,
  "bindings":{"scientific_job":provider,"original_result":desc_name("RESULT.json"),
   "original_owner":desc_name("OWNER_TERMINAL.json"),"original_manifest":desc_name("ARTIFACT_MANIFEST.json"),
   "original_source_freeze":cfg["source_freeze"],"gold":saved_by_role["gold_mask_order"],
   "new_predictions":result["predictions"],"old_predictions":saved_by_role["prior_predictions"]},
  "original_manifest_files":64,"complete_execution_files":66,"frozen_new_source_files":14,
  "original_input_files_SHA_verified":355,"original_input_bytes_SHA_verified":sum(d["bytes"] for d in original_rows),
  "saved_input_files_SHA_verified":13,"all30_integer_counts_equal":True,"integer_counts":tables,
  "factorial_step300":factorial,"saved_coordinate_commitments":coords_review,
  "full_candidate_tensors_or_models_materialized":False,"saved_schedule_every_index_verified":True,
  "recorded_training_events":2700,"recorded_saved_gold_events":1,
  "seal_before_test_evidence":"unchanged source control flow + exact saved seal SHA in the later gold event; file mtime consistency only; not an OS memory-read trace",
  "original_scientific_work_counts":result["counts"],"original_additional_counts":result["additional_counts"],
  "original_work_accounting":result["work_accounting"],"original_runtime":result["runtime"],
  "original_elapsed_before_owner_terminal_fsync_s":owner["elapsed_before_terminal_fsync_s"],
  "original_cgroup_CPU_prefix_usec":owner["cgroup_cpu_before_terminal_fsync_usec"],
  "source_reported_inner_numpy_chunks_not_independently_traced":True,
  "model_constructor_RNG_draws_remain_unknown_and_not_zero":True,
  "audit_counts":dict(AUDIT),"data_only_no_models_or_producer_import":True,
  "test_exposure":"post-publication already exposed test, fixed step300, no prospective generalization or test-selected winner",
  "factor_E_changes_multiple_aspects":["input support","teacher versus gold labels","gold weighting"],
  "factor_O":"reverses whole batches with exact endpoint multiset; prefixes not matched",
  "historical_forward_training_reexecuted":False,"no_global_gradient_failure_or_financial_NDU_claim":True,
  "numerical_scope":"30 saved main new/old EM-token arrays, paired main readout counts and endpoint contrasts; construction subgroups not independently recomputed",
  "archive_original355_payload_not_all_duplicated":True,
  "runtime_532MB_files_verified_by_SHA_not_repackaged":True,
  "elapsed_before_report_and_archive_fsync_s":time.monotonic()-ENTRY}
 report_desc=write("AUDIT_RESULT.json",wire(report))
 crc_desc=write("NPZ_CRC_AND_HEADERS.json",wire({"archives":CRC,"counts":dict(AUDIT)}))
 pin_desc=write("ALL_INPUT_IDENTITIES.json",wire({"files":[PINS[k] for k in sorted(STATS)],"all_saved_stats_unchanged":True}))
 return report_desc,crc_desc,pin_desc

def close_archive(report_desc,crc_desc,pin_desc):
 due();f=json.loads((ROOT/"SOURCE_FREEZE.json").read_bytes())
 for d in f["files"]:
  p=ROOT/d["path"];raw=p.read_bytes()
  need(len(raw)==d["bytes"] and digest(raw)==d["sha256"],"AUDIT_SOURCE_POSTCHECK")
  ARCHIVE["audit_source/"+d["path"]]={"path":str(p),"bytes":len(raw),"sha256":digest(raw)}
 raw=(ROOT/"SOURCE_FREEZE.json").read_bytes()
 ARCHIVE["audit_source/SOURCE_FREEZE.json"]={"path":str(ROOT/"SOURCE_FREEZE.json"),"bytes":len(raw),"sha256":digest(raw)}
 for d in (report_desc,crc_desc,pin_desc):ARCHIVE["audit_results/"+Path(d["path"]).name]=d
 private=ROOT/"PROVIDER_TOOL_RETURN.private.json"
 pbytes=private.read_bytes();expected=PLAN["provider_original_tool_serialization"]
 need(len(pbytes)==expected["bytes"] and digest(pbytes)==expected["sha256"],"PRIVATE_RAW_TOOL_SERIALIZATION")
 ARCHIVE["private_observations/PROVIDER_TOOL_RETURN.private.json"]={"path":str(private),"bytes":len(pbytes),"sha256":digest(pbytes)}
 items=[]
 for name,d in sorted(ARCHIVE.items()):
  need(name and not name.startswith("/") and ".." not in name.split("/"),"SAFE_OUTER_ZIP_NAME")
  items.append({"member":name,**d})
 need(len(items)<512 and sum(d["bytes"] for d in items)<96*1024**2,"FIXED_ARCHIVE_EXTENT")
 raw=wire({"schema":"hepta.scan-exposure-order.complete-result-custody.v1",
  "original_execution_files":66,"entries":items,"all_listed_bytes_original_except_explicit_audit_source_results":True,
  "original_runtime355_inventory_verified_but_not_all_payload_duplicated":True,
  "original_source_and_model_not_executed_by_auditor":True,
  "original_provider_tool_return_format":"serialized original CallToolResult object, not raw network bytes",
  "private_capabilities_not_for_public_Git":True})
 md=write("CUSTODY_MANIFEST.private.json",raw)
 archive=ROOT/"SCAN_EXPOSURE_ORDER_COMPLETE_EVIDENCE.private.zip"
 def info(name):
  x=zipfile.ZipInfo(name,(2027,1,1,0,0,0));x.compress_type=zipfile.ZIP_DEFLATED
  x.external_attr=0o100600<<16;return x
 with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
  os.chmod(archive,0o600)
  for d in items:
   due();p=Path(d["path"]);content=read(d) if d["path"] in PINS else p.read_bytes()
   need(len(content)==d["bytes"] and digest(content)==d["sha256"],"CUSTODY_MEMBER_ORIGINAL_BYTES")
   z.writestr(info(d["member"]),content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=1)
  z.writestr(info("CUSTODY_MANIFEST.private.json"),raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=1)
 with archive.open("rb") as h:os.fsync(h.fileno())
 fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 need(archive.stat().st_size<64*1024**2,"COMPRESSED_ARCHIVE_LIMIT")
 with zipfile.ZipFile(archive) as z:
  need(len(z.infolist())==len(items)+1 and len({x.filename for x in z.infolist()})==len(items)+1,"EXACT_OUTER_ZIP_MEMBERS")
  for d in items:
   payload=z.read(d["member"]);need(len(payload)==d["bytes"] and digest(payload)==d["sha256"],"FINAL_OUTER_ZIP_CRC_SHA")
  need(z.read("CUSTODY_MANIFEST.private.json")==raw,"FINAL_MANIFEST_BYTE_EQUALITY")
 for p,oldstat in STATS.items():need(sid(Path(p).stat())==oldstat,"ORIGINAL_INPUT_STATS_UNCHANGED_AFTER_CUSTODY")
 ar=archive.read_bytes()
 receipt={"schema":"hepta.scan-exposure-order.saved-audit-terminal.v1","status":"completed_saved_only_audit",
  "audit_result":report_desc,"crc_report":crc_desc,"all_inputs":pin_desc,"private_manifest":md,
  "private_archive":{"path":str(archive),"bytes":len(ar),"sha256":digest(ar),"members":len(items)+1},
  "all_archive_members_CRC_and_SHA_verified":True,"all_original_input_stats_unchanged":True,
  "target_model_SDK_numpy_imports":0,"new_forward_training_RNG_VM_native":0,
  "elapsed_before_final_receipt_fsync_s":time.monotonic()-ENTRY,
  "original_scientific_job_untouched":"1a2d17b4910-5600-d74",
  "automatic_retry":False}
 rd=write("AUDIT_TERMINAL.json",wire(receipt));due()
 print(json.dumps({"terminal":rd,"private_archive":receipt["private_archive"],
  "elapsed_through_file_fsync_s":time.monotonic()-ENTRY,"audit_pass":True},sort_keys=True),flush=True)
 return 0
def main():
 try:return close_archive(*audit())
 except BaseException as e:
  failure={"schema":"hepta.scan-exposure-order.saved-audit-failure.v1","status":"failed_saved_only_audit",
   "exception":{"type":type(e).__name__,"message":str(e)},"traceback":traceback.format_exc(),
   "completed_lower_bound_counters":dict(AUDIT),"no_automatic_retry":True,
   "historical_scientific_job_not_changed":True}
  try:write("AUDIT_FAILURE.json",wire(failure))
  except BaseException:pass
  raise
if __name__=="__main__":raise SystemExit(main())
