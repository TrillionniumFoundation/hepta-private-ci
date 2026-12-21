"""Independent data-only reception of the fixed F64-adjoint functional run.
Prepared without execution. No model/producer/Torch imports or VJP replay.
"""
import os,sys,json,pathlib,stat,hashlib,math,struct,io,zipfile,time,resource,signal
from fractions import Fraction as Q
START=time.monotonic()
if not __debug__:raise RuntimeError("non-optimized Python required for every assertion gate")
assert sys.float_info.radix==2 and sys.float_info.mant_dig==53 and struct.calcsize("<f")==4 and struct.calcsize("<d")==8
resource.setrlimit(resource.RLIMIT_CPU,(25,26))
PUBLISH=False
def alarm(_signal,_frame):raise RuntimeError("fixed receiver total wall budget")
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,43.0)
os.umask(0o077)
RAW_INPUT=sys.stdin.buffer.read(262145)
assert len(RAW_INPUT)<=262144 and len(sys.argv)==3 and sys.argv[1]=="--input-sha256"
assert hashlib.sha256(RAW_INPUT).hexdigest()==sys.argv[2]
S=json.loads(RAW_INPUT)
assert S["schema"]=="joint-f64-adjoint-receiver-input.v2" and S["execution_binding_complete"] is True
OUT=pathlib.Path(S["output_root"])
assert OUT.is_absolute() and OUT.parent.resolve()==OUT.parent and not OUT.exists()
assert not OUT.is_relative_to(pathlib.Path(S["actual_root"]))
OUT.mkdir(exist_ok=False)
COUNT={"read_bytes":0,"pin_reads":0,"segments":0,"finite_forward_words":0,"original_head_bindings":0,"original_state_policy_bindings":0,"direction_records":0,"actor_records":0,"value_records":0,"native_gradient_hash_records":0}
COUNT.update(F64_policy_words=0,exact_F32_RNE_words=0,available_F32_export_words=0,
 native_policy_contrast_links=0,policy_backward_node_records=0,policy_backward_cotangent_words=0,
 policy_primal_records=0,native_policy_slope_words=0,original_forward_container_links=0)
def check():
 assert time.monotonic()-START<(43 if PUBLISH else 35) and resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime<(24 if PUBLISH else 20)
 if not PUBLISH:assert COUNT["read_bytes"] <= 128*1024*1024
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def parse(b):
 def unique(rows):
  d={}
  for k,v in rows:
   assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=unique)
def read(path,size,digest):
 check();p=pathlib.Path(path);a=p.lstat()
 assert p.is_absolute() and p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1
 assert a.st_size==size and 0<=size<=8*1024*1024
 with p.open("rb") as f:b=f.read(size+1)
 z=p.lstat();assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 assert len(b)==size and sha(b)==digest
 COUNT["read_bytes"]+=len(b);COUNT["pin_reads"]+=1;check();return b
def frac(a):return Q(int(a[0]),int(a[1]))
def compare(row):
 a,b=map(float.fromhex,(row["native"],row["independent"]))
 assert math.isfinite(a) and math.isfinite(b)
 error=abs(a-b);tol=2**-32+2**-10*max(abs(a),abs(b))
 assert error.hex()==row["absolute_error"] and tol.hex()==row["fixed_tolerance"] and row["passed"]==(error<=tol)
 assert row["rigorous_roundoff_bound"] is False and row["hard_or_serialized_derivative_claimed"] is False
 return row["passed"]
def publish(name,v):
 check();b=canonical(v)
 assert len(b)<=1<<20
 with (OUT/name).open("xb") as f:f.write(b)
 return {"name":name,"bytes":len(b),"sha256":sha(b)}

def finite_words(text,item,count):
 assert type(text) is str and len(text)==2*item*count
 raw=bytes.fromhex(text);assert raw.hex()==text and len(raw)==item*count
 values=[x[0] for x in struct.iter_unpack("<d" if item==8 else "<f",raw)]
 assert all(math.isfinite(x) for x in values)
 return raw,values
def round_unsigned(value,shift):
 assert type(value) is int and value>=0 and -2048<=shift<=2048
 if shift>=0:return value<<shift
 count=-shift;q=value>>count;r=value-(q<<count);half=1<<(count-1)
 return q+int(r>half or (r==half and q&1))
def binary64_to_binary32(word):
 assert type(word) is int and 0<=word<1<<64
 sign=word>>63;e=(word>>52)&2047;m=word&((1<<52)-1)
 assert e!=2047
 if e:m|=1<<52;power=e-1023-52
 else:power=-1074
 if m==0:return sign<<31
 exponent=m.bit_length()-1+power
 if exponent< -126:
  sig=round_unsigned(m,power+149)
  assert 0<=sig<=1<<23
  return (sign<<31)|sig
 sig=round_unsigned(m,power-exponent+23)
 assert 1<<23<=sig<=1<<24
 if sig==1<<24:sig>>=1;exponent+=1
 if exponent>127:return None
 assert -126<=exponent<=127 and 1<<23<=sig<1<<24
 return (sign<<31)|((exponent+127)<<23)|(sig-(1<<23))
def native_precision(receipt,index):
 assert receipt["call"]==index%6+1 and receipt["raw_native_dtype"]=="f64_continuous_lift"
 q=receipt["policy_precision_diagnostic"]
 assert q["F32_export_is_primary_native_comparison"] is False
 assert q["original_v1_F32_gradient_reconstructed"] is False and q["parameter_order"]=="policy_b[0:5]"
 raw,values=finite_words(q["policy_b_f64_hex"],8,5)
 block=next(x for x in receipt["blocks"] if x["name"]=="policy_b")
 assert sha(raw)==block["sha256"]
 if block["source"]=="structurally_unused_zero":assert raw==bytes(40)
 rounded=[binary64_to_binary32(x[0]) for x in struct.iter_unpack("<Q",raw)]
 COUNT["F64_policy_words"]+=5;COUNT["exact_F32_RNE_words"]+=5
 available=all(x is not None for x in rounded)
 assert q["F32_export_available"] is available
 zeros=[i for i,(word,value) in enumerate(zip(rounded,values))
        if value!=0 and word is not None and word&0x7fffffff==0]
 assert q["nonzero_to_zero_indices"]==zeros
 if available:
  expected=b"".join(struct.pack("<I",x) for x in rounded)
  out,exported=finite_words(q["policy_b_export_f32_hex"],4,5)
  assert out==expected and q["F32_export_failure"] is None
  COUNT["available_F32_export_words"]+=5
 else:
  assert q["policy_b_export_f32_hex"] is None and q["F32_export_failure"]=="finite F64 derivative overflows F32"
 if index<9:
  projections=receipt["direction_projections"];assert len(projections)==3
  contrast=values[0]-values[1]
  assert math.isfinite(contrast) and contrast.hex()==projections[1]
  COUNT["native_policy_contrast_links"]+=1
 reverse=q["reverse"]
 assert reverse["call"]==receipt["call"] and reverse["all_gradient_coordinates_dtype"]=="f64"
 assert reverse["empty_or_unused_paths_are_not_fabricated"] is True
 rows=reverse["records"];visited=reverse["visited_canonical_nodes"]
 assert type(rows) is list and len(rows)<=8
 assert visited==sorted(set(visited)) and set(visited)<={0,1,3,4,5,6,7,8}
 assert len(rows)==len(visited) and sorted(x["canonical_node"] for x in rows)==visited
 for row in rows:
  assert row["call"]==receipt["call"] and row["physical_node"]==row["canonical_node"]
  assert row["centered_unordered_pairs"]==10 and row["final_F32_cast_performed"] is False
  finite_words(row["incoming_raw_policy_cotangent_f64_hex"],8,5)
  finite_words(row["outgoing_pre_tanh_cotangent_f64_hex"],8,5)
  COUNT["policy_backward_node_records"]+=1;COUNT["policy_backward_cotangent_words"]+=10
 assert COUNT["policy_backward_node_records"]<=768
 return {"role":receipt["role"],"F32_export_available":available,"nonzero_to_zero_indices":zeros,
         "canonical_backward_nodes":visited,"native_f64_policy_b_sha256":sha(raw),
         "policy_b_f64_hex":q["policy_b_f64_hex"],"policy_b_export_f32_hex":q["policy_b_export_f32_hex"],
         "exact_RNE_export_checked":True,"old_F32_gradient_reconstructed":False}

RESULT={"schema":"joint-f64-adjoint-independent-reception.v2","scientific_job":S["scientific_job"],"science_replayed":False,"model_imports":0,"VJP_or_optimizer_calls":0,"accepted_complete":False,"accepted_as_complete_mismatch":False}
try:
 self_pin=S["receiver_source"]
 assert self_pin["path"]==str(pathlib.Path(__file__).resolve())
 read(self_pin["path"],self_pin["bytes"],self_pin["sha256"])
 q=S["scientific_template"];template=parse(read(q["path"],q["bytes"],q["sha256"]))
 q=S["scientific_input"];scientific=parse(read(q["path"],q["bytes"],q["sha256"]))
 assert q["sha256"]==S["scientific_input_sha256"] and scientific["execution_binding_complete"] is True
 affinity=scientific["runtime"]["affinity"]
 assert len(affinity)==1 and type(affinity[0]) is int and affinity[0]>=0
 template["execution_binding_complete"]=True;template["runtime"]["affinity"]=affinity
 assert scientific==template
 expected_pins=(list(scientific["sources"].values())+list(scientific["receipts"].values())+
  [scientific["checkpoint"],scientific["origin"],scientific["layout"]]+scientific["archives"]+
  [scientific["bank_manifest"]]+scientific["train_files"])
 assert S["input_pins"]==expected_pins and S["archives"]==scientific["archives"]
 assert S["structure_path"]==scientific["receipts"]["structure"]["path"]
 assert S["assessment_path"]==scientific["receipts"]["assessment"]["path"]
 assert S["old_manifest_path"]==scientific["receipts"]["original_joint_manifest"]["path"]
 assert S["old_receiver_path"]==scientific["receipts"]["original_joint_receiver"]["path"]
 q=S["terminal"];terminal=parse(read(q["path"],q["bytes"],q["sha256"]))
 assert terminal["job_id"]==S["scientific_job"] and terminal["launch_nonce"]==S["scientific_launch_nonce"]
 assert type(terminal["exit_code"]) is int and terminal["exit_code"] in (0,1)
 assert terminal["output_complete"] is True and terminal["output_durable"] is True
 assert terminal["terminal_publication_protocol"]==1 and type(terminal["at_unix_ms"]) is int and terminal["at_unix_ms"]>0
 assert terminal["cancelled"] is False and terminal["timed_out"] is False
 for name in ("stdout","stderr"):
  assert terminal["log_synced"][name] is True and terminal["log_truncated"][name] is False
  assert terminal["log_errors"][name] is None and terminal["log_bytes"][name]["stored"]==terminal["log_bytes"][name]["seen"]
 manifest_raw=read(S["manifest"]["path"],S["manifest"]["bytes"],S["manifest"]["sha256"])
 manifest=parse(manifest_raw);root=pathlib.Path(S["actual_root"])
 assert manifest["schema"]=="actual-joint-f32-primal-f64-adjoint-artifacts.v2"
 assert manifest["menu_completed"] is True and manifest["publication_complete"] is True and type(manifest["functional_passed"]) is bool
 reason="COMPLETE_F32_PRIMAL_F64_ADJOINT_FUNCTIONAL" if manifest["functional_passed"] else "COMPLETE_MENU_FUNCTIONAL_MISMATCH"
 assert manifest["reason"]==reason and manifest["files"]==S["files"] and len(S["files"])==36
 assert terminal["exit_code"]==(0 if manifest["functional_passed"] else 1)
 assert root.is_absolute() and root.resolve()==root and root.is_dir()
 assert S["manifest"]["path"]==str(root/"ARTIFACT_MANIFEST.json")
 names=[r["name"] for r in S["files"]];assert len(set(names))==36
 required=["ADMISSION.json","BANK_TRAIN.json","RESULT.json","RUNTIME.json"]
 required += [f"context_{c:02d}/"+name for c in range(8) for name in ("FUNCTIONAL.json","CAPTURED_REFERENCES.json")]
 required += [f"{purpose}/context_{c:02d}/FORWARD.bin" for purpose in ("quality","objective") for c in range(8)]
 assert sorted(names)==sorted(required)
 assert len(S["parameter_blocks"])==16 and sum(math.prod(x["shape"]) for x in S["parameter_blocks"])==827123
 actual=[]
 for parent,dirs,files in os.walk(root,followlinks=False):
  assert all(not (pathlib.Path(parent)/d).is_symlink() for d in dirs)
  actual.extend((pathlib.Path(parent)/n).relative_to(root).as_posix() for n in files)
 assert sorted(actual)==sorted(names+["ARTIFACT_MANIFEST.json"])
 assert sum(r["bytes"] for r in S["files"])==manifest["payload_bytes"]<=72*1024*1024
 inputs={};assert len(S["input_pins"])==len({p["path"] for p in S["input_pins"]})==105
 keep={p["path"] for p in S["archives"]}|{S["structure_path"],S["assessment_path"],S["old_manifest_path"],S["old_receiver_path"]}
 for p in S["input_pins"]:
  b=read(p["path"],p["bytes"],p["sha256"])
  if p["path"] in keep:inputs[p["path"]]=b
 data={}
 for p in S["files"]:
  if p["name"].endswith(".json"):
   data[p["name"]]=parse(read(str(root/p["name"]),p["bytes"],p["sha256"]))
 result=data["RESULT.json"];admission=data["ADMISSION.json"];runtime=data["RUNTIME.json"]
 assert result==S["original_result"] and result["counters"]==S["expected_counters"]
 assert result["schema"]=="actual-joint-ndu-bundle-f32-primal-f64-adjoint-functional.v2"
 assert result["menu_completed"] is True and result["functional_passed"] is manifest["functional_passed"]
 assert result["thetaF"] is None and result["new_checkpoint_count"]==0 and result["training_arms_executed"]==result["optimizer_calls"]==0
 assert result["checkpoint_sha256"]==S["checkpoint_sha256"]==scientific["checkpoint"]["sha256"]
 assert result["native_full_VJP_dtype"]=="F64 on all 16 shared parameter blocks"
 assert result["native_primary_comparison_is_independent_JVP_substitution"] is False
 assert result["primary_comparison_is_F32_export"] is False and result["original_F32_mismatch_reclassified"] is False
 assert result["native_gradient_bytes_preserved"] is False and result["exact_hard_codec_or_Q32_or_Hamilton_or_F32_derivative"] is False
 assert result["actual_kappa_state"]=="accepted_partial_79_of_96_unchanged"
 assert runtime["progress"]["completed_contexts"]==list(range(8)) and runtime["progress"]["counters"]==S["expected_counters"]
 assert runtime["primary"]==reason and runtime["normal"] is manifest["functional_passed"]
 assert admission["input_sha256"]==S["scientific_input_sha256"] and admission["checkpoint_sha256"]==S["checkpoint_sha256"]
 assert sorted((p["path"],p["bytes"],p["sha256"]) for p in admission["all_fixed_read_pins"])==sorted((p["path"],p["bytes"],p["sha256"]) for p in S["input_pins"])
 assert admission["carrier"]["limits"]["memory.max"]=="1073741824" and admission["carrier"]["limits"]["memory.swap.max"]=="0" and admission["carrier"]["limits"]["cpu.max"]=="100000 100000"
 assert admission["carrier"]["affinity"]==affinity and admission["carrier"]["nice"]==15
 structure=parse(inputs[S["structure_path"]]);assessment=parse(inputs[S["assessment_path"]])
 old_manifest=parse(inputs[S["old_manifest_path"]]);old_received=parse(inputs[S["old_receiver_path"]])
 assert old_manifest["menu_completed"] is True and old_manifest["publication_complete"] is True and old_manifest["functional_passed"] is False and len(old_manifest["files"])==36
 assert old_received["schema"]=="root-joint-functional-independent-reception-v1"
 assert old_received["accepted_as_complete_mismatch"] is True and old_received["all37_original_artifacts_complete"] is True
 assert old_received["original_exit_code"]==1 and old_received["original_functional_passed"] is False
 assert old_received["scientific_job"]=="1a297eca272-d253-307b" and len(old_received["failures"])==13
 assert old_received["full_forward_container_bytes"]==58365696
 old_containers={p["name"]:p for p in old_manifest["files"] if p["name"].endswith("/FORWARD.bin")}
 assert len(old_containers)==16 and sum(p["bytes"] for p in old_containers.values())==58365696
 old_failures=old_received["failures"]
 assert [(x["context"],x["path"]) for x in old_failures]==[(c,"independent_direction_checks."+str(j)) for c in range(8) for j in ([22,25] if c in (1,3,5,6,7) else [25])]
 failures=[];containers=[];context_rows=[];forward_identity=[];precision_rows=[]
 roles=["quality_"+str(i) for i in range(6)]+["mean","ndu","resource","ndu_terminal_only","ndu_raw_weight_only","same_text_alias_cancellation"]
 directions=["flow1_b_e0","policy_b_e0_minus_e1","head2_b_all_ones"]
 expected_labels=[["quality",i,d] for i in range(6) for d in directions]+[[arm,d] for arm in ("mean","ndu","resource") for d in directions]
 expected_actor_labels=[["raw_actor",arm,n,k] for arm in ("mean","ndu","resource") for n in (0,1,3,4,5,6,7,8) for k in range(5)]
 for c in range(8):
  check();prefix=f"context_{c:02d}";r=data[prefix+"/FUNCTIONAL.json"];ref=data[prefix+"/CAPTURED_REFERENCES.json"]
  assert r["context"]==c and r["video_id"]==S["context_ids"][c] and r["checkpoint_sha256"]==S["checkpoint_sha256"]
  rb={k:v for k,v in ref.items() if k!="content_sha256"}
  assert sha(canonical(rb))==ref["content_sha256"]==r["reference_sha256"]
  assert ref["context"]==c and ref["seed_sha256"]==S["checkpoint_sha256"]
  archive_pin=S["archives"][c]
  assert ref["archive_sha256"]==archive_pin["sha256"]
  with zipfile.ZipFile(io.BytesIO(inputs[archive_pin["path"]])) as z:
   assert len(z.infolist())==78 and sum(i.file_size for i in z.infolist())<=2*1024*1024
   tree=parse(z.read("TREE.json"))
  assert tree["checkpoint_sha256"]==S["checkpoint_sha256"] and len(tree["policy_nodes"])==9 and len(tree["payloads"])==76
  st=[x for x in structure["identity_trees"] if x["name"]==archive_pin["name"]]
  assert len(st)==1 and r["public_root_sha256"]==st[0]["root_public_sha256"]
  graph_hashes=[]
  for purpose in ("quality","objective"):
   g=r[purpose+"_forward"];filename=f"{purpose}/context_{c:02d}/FORWARD.bin"
   p=next(p for p in S["files"] if p["name"]==filename)
   raw=read(str(root/filename),p["bytes"],p["sha256"]);assert len(raw)==3647856
   old=old_containers[filename]
   forward_identity.append({"original":old,"actual":p,"passed":old==p})
   COUNT["original_forward_container_links"]+=1
   assert g["reference_sha256"]==ref["content_sha256"] and g["graph_groups"]==st[0]["public_groups_leaf_indices"]
   assert g["canonical_nodes"]=={"0":0,"1":1,"2":1,"3":3,"4":4,"5":5,"6":6,"7":7,"8":8}
   assert g["independent_law_value_comparisons"]==316 and frac(g["maximum_continuous_F64_error"])<=Q(1,1<<48)
   assert len(g["forward_blobs"])==212
   cursor=0;seen=set();pieces={}
   for x in g["forward_blobs"]:
    a=x["artifact"];assert a["container"]==filename and a["offset"]==cursor and a["bytes"]==x["bytes"] and a["sha256"]==x["sha256"]
    assert x["name"] not in seen and x["name"].startswith(f"{purpose}/context_{c:02d}/");seen.add(x["name"])
    dtype=x["dtype"];assert dtype in ("torch.float32","torch.float64")
    item=4 if dtype=="torch.float32" else 8
    assert x["bytes"]==item*math.prod(x["shape"])
    segment=raw[cursor:cursor+x["bytes"]];assert len(segment)==x["bytes"] and sha(segment)==x["sha256"]
    assert all(math.isfinite(v[0]) for v in struct.iter_unpack("<f" if item==4 else "<d",segment))
    COUNT["finite_forward_words"]+=len(segment)//item;COUNT["segments"]+=1;cursor+=len(segment)
    pieces[x["name"].split(f"/context_{c:02d}/",1)[1]]=segment
   assert cursor==len(raw)
   assert pieces["initial.f32le"]==bytes.fromhex(tree["policy_nodes"][0]["state_f32_hex"])
   for j,payload in enumerate(tree["payloads"]):
    assert sha(pieces[f"heads/{j:03d}.f32le"])==payload["head_f32_sha256"];COUNT["original_head_bindings"]+=1
   for n,node in enumerate(tree["policy_nodes"]):
    assert pieces[f"actor_{n}.f32le"]==bytes.fromhex(node["policy_f32_hex"])
    assert pieces[f"state_{n}.f32le"]==bytes.fromhex(node["state_f32_hex"]);COUNT["original_state_policy_bindings"]+=2
   precision=g["adjoint_precision"]
   assert precision["local_lift"]=="original F32 primal; declared first-order F64 adjoint"
   assert precision["parameter_chart"]=="all 16 blocks / 827123 original represented coordinates"
   assert precision["native_policy_tanh_f64_scalars"]==40
   assert all(precision[k] is False for k in ("F32_checkpoint_edited","exact_rounding_derivative","higher_order_supported","independent_JVP_called_by_reverse"))
   primals=precision["policy_primal_records"];assert len(primals)==9
   assert [x["node"] for x in primals]==list(range(9))
   canonical_ids=[0,1,1,3,4,5,6,7,8];slope_cache={}
   for node,rec in enumerate(primals):
    assert rec["canonical"]==canonical_ids[node]
    pre,_=finite_words(rec["pre_tanh_f32_hex"],4,5)
    tanh,tanh_values=finite_words(rec["tanh_f32_hex"],4,5)
    probability,probability_values=finite_words(rec["softmax_f32_hex"],4,5)
    slope,slope_values=finite_words(rec["slope_f64_hex"],8,5)
    assert pre==pieces[f"linear/actor_{node}_pre_tanh.f32le"] and probability==pieces[f"actor_{node}.f32le"]
    assert all(-1<=x<=1 for x in tanh_values) and all(x>0 for x in probability_values)
    assert all(0<=x<=1.5 for x in slope_values)
    words=(pre,tanh,probability,slope)
    assert slope_cache.setdefault(canonical_ids[node],words)==words
    COUNT["policy_primal_records"]+=1;COUNT["native_policy_slope_words"]+=5
   assert len(slope_cache)==8
   for obj in r["objectives"]:
    key="resource.f64le" if obj["arm"]=="resource" else "net_phi.f64le"
    assert sha(pieces[key])==obj["terminal_words_sha256"] and sha(pieces["raw_edges.f64le"])==obj["weight_words_sha256"]
   containers.append(p);graph_hashes.append(sha(raw))
  assert graph_hashes[0]==graph_hashes[1]
  assert r["quality_forward"]["adjoint_precision"]==r["objective_forward"]["adjoint_precision"]
  assert len(r["native_gradient_receipts"])==12 and [x["role"] for x in r["native_gradient_receipts"]]==roles
  for index,receipt in enumerate(r["native_gradient_receipts"]):
   assert receipt["all16_blocks"] is True and receipt["context"]==c
   assert receipt["global_averaging_applied"] is False and receipt["protected_projection_applied"] is False and receipt["protected_update_forbidden"] is True
   assert [(x["name"],x["shape"]) for x in receipt["blocks"]]==[(x["name"],x["shape"]) for x in S["parameter_blocks"]]
   assert all(len(x["sha256"])==64 and bytes.fromhex(x["sha256"]).hex()==x["sha256"] and x["source"] in ("returned_tensor","structurally_unused_zero") for x in receipt["blocks"])
   assert all(x["protected"]==(x["name"] in ("adapter_w","adapter_b","head0_w","head0_b")) for x in receipt["blocks"])
   precision_rows.append({"context":c,**native_precision(receipt,index)})
   COUNT["native_gradient_hash_records"]+=1
  alias_zero=r["native_gradient_receipts"][-1]["all_words_numeric_zero"];assert type(alias_zero) is bool
  channel=r["complete_ndu_channel_check"];assert type(channel["passed"]) is bool and channel["parameter_words"]==827123
  assert channel["tolerance_is_functional_not_a_roundoff_proof"] is True
  assert all(math.isfinite(float.fromhex(channel[k])) and float.fromhex(channel[k])>=0 for k in ("worst_absolute_error","limit_at_worst"))
  assert len(r["independent_direction_checks"])==27 and len(r["independent_raw_actor_checks"])==120 and len(r["value_checks"])==3
  assert [x["label"] for x in r["independent_direction_checks"]]==expected_labels
  assert [x["label"] for x in r["independent_raw_actor_checks"]]==expected_actor_labels
  assert [x["arm"] for x in r["value_checks"]]==["mean","ndu","resource"]
  assert [x["arm"] for x in r["objectives"]]==["mean","ndu","resource"]
  for index,receipt in enumerate(r["native_gradient_receipts"][:9]):
   assert [row["native"] for row in r["independent_direction_checks"][3*index:3*index+3]]==receipt["direction_projections"]
  local_fail=[]
  if not alias_zero:local_fail.append({"context":c,"path":"alias_numeric_zero","data":{"passed":False}})
  if not channel["passed"]:local_fail.append({"context":c,"path":"complete_ndu_channel_check","data":channel})
  for key,count in (("independent_direction_checks","direction_records"),("independent_raw_actor_checks","actor_records")):
   for j,row in enumerate(r[key]):
    ok=compare(row);COUNT[count]+=1
    if not ok:local_fail.append({"context":c,"path":key+"."+str(j),"data":row})
  for v in r["value_checks"]:
   value,lower,upper,tol=map(frac,(v["binary64_value"],v["original_lower"],v["original_upper"],v["tolerance"]))
   assert v["context"]==c and v["new_exact_inverse_searches"]==0 and v["new_policy"] is False
   obj=next(x for x in r["objectives"] if x["arm"]==v["arm"])
   assert math.isfinite(obj["value"]) and value==Q.from_float(obj["value"])
   assert obj["context"]==c and obj["seed_sha256"]==S["checkpoint_sha256"] and obj["references_sha256"]==ref["content_sha256"]
   assert obj["value_semantics"]=="unaveraged_context_root" and obj["global_averaging_applied"] is False and obj["profile_fixed"] is True
   assert tol==Q(1,1<<40)*(1+max(abs(value),abs(lower),abs(upper)))
   assert v["passed"]==(abs(value-lower)<=tol and abs(value-upper)<=tol)
   if v["arm"]!="resource":
    profile="mean" if v["arm"]=="mean" else "implicit_cubic_q8over9"
    old=assessment["laws"]["legacy_hamilton16"]["profiles"][profile]["root_public_classes"][c]
    assert old["contexts"]==[c] and [frac(x) for x in old["value_interval"]]==[lower,upper]
   else:
    mass=[frac(x) for x in assessment["laws"]["legacy_hamilton16"]["leaf_probabilities"][c]]
    assert lower==upper==sum((p*(Q(19,64)-Q((10,15,19)[leaf["depth"]],64)) for p,leaf in zip(mass,tree["leaves"])),Q(0))
   if not v["passed"]:local_fail.append({"context":c,"path":"value_checks."+v["arm"],"data":v})
   COUNT["value_records"]+=1
  assert r["functional_passed"]==(not local_fail)
  failures.extend(local_fail);context_rows.append({"context":c,"failed_records":len(local_fail),"functional_passed":not local_fail,"forward_pair_sha256":graph_hashes[0],"channel_and_alias_are_saved_complete_summary_not_gradient_replay":True})
 assert result["functional_passed"]==((not failures) and all(x["passed"] for x in forward_identity))
 expected_identity={"files":16,"bytes_read":58365696,"passed":all(x["passed"] for x in forward_identity),
  "records":sorted(forward_identity,key=lambda x:x["original"]["name"]),
  "original_receiver_full_binary_read":True,"tolerance_used":False}
 assert result["original_16_forward_container_identity"]==expected_identity
 assert result["all_forward_words_preserved"]==expected_identity["passed"]
 assert COUNT["segments"]==3392 and COUNT["original_head_bindings"]==1216 and COUNT["original_state_policy_bindings"]==288
 assert [COUNT[k] for k in ("direction_records","actor_records","value_records","native_gradient_hash_records")]==[216,960,24,96]
 assert COUNT["finite_forward_words"]==14580704
 assert [COUNT[k] for k in ("F64_policy_words","exact_F32_RNE_words","native_policy_contrast_links","policy_primal_records","native_policy_slope_words","original_forward_container_links")]==[480,480,72,144,720,16]
 for p in S["input_pins"]:read(p["path"],p["bytes"],p["sha256"])
 RESULT.update(accepted_complete=True,accepted_as_complete_mismatch=not result["functional_passed"],
  scientific_functional_passed=result["functional_passed"],scientific_exit_code=terminal["exit_code"],
  all37_new_artifacts_complete=True,full_forward_container_bytes=58365696,
  context_records=context_rows,failures=failures,forward_identity=expected_identity,
  policy_precision_receipts=precision_rows,
  original_v1={"scientific_job":old_received["scientific_job"],"exit_code":1,"functional_passed":False,
   "failures_preserved":old_failures,"manifest_pin":scientific["receipts"]["original_joint_manifest"],
   "independent_receipt_pin":scientific["receipts"]["original_joint_receiver"],"reclassified":False},
  gradient_arrays_independently_recomputed=False,
  native_policy_b_words_received_and_exact_F32_export_checked=True,
  other_gradient_block_hashes_are_metadata_only=True,
  stored_channel_and_alias_summaries_replayed=False,
  policy_backward_formula_or_tanh_replayed=False,
  declared_lift_numeric_validation_is_not_quality_or_training_success=True,
  fixed_tolerance_changed=False,thetaF=None)
except Exception as e:
 import traceback
 RESULT.update(receiver_error=type(e).__name__+":"+str(e),traceback=traceback.format_exc())
finally:
 PUBLISH=True
 usage=resource.getrusage(resource.RUSAGE_SELF)
 RESULT.update(counts=COUNT,cpu_seconds=usage.ru_utime+usage.ru_stime,wall_seconds=time.monotonic()-START,rss_bytes=usage.ru_maxrss*1024)
 p=publish("RESULT.json",RESULT)
 m=publish("MANIFEST.json",{"schema":"joint-f64-adjoint-data-reception-artifacts.v2","publication_complete":True,"files":[p],"payload_bytes":p["bytes"],"accepted_complete":RESULT["accepted_complete"]})
 check();signal.setitimer(signal.ITIMER_REAL,0)
 print(json.dumps({"result":p,"manifest":m,"accepted_complete":RESULT["accepted_complete"],"scientific_functional_passed":RESULT.get("scientific_functional_passed"),"receiver_error":RESULT.get("receiver_error")},sort_keys=True))
sys.exit(0 if RESULT["accepted_complete"] else 1)
