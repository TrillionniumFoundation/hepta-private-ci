import os,sys,json,pathlib,stat,hashlib,math,struct,io,zipfile,time,resource
from fractions import Fraction as Q
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(25,26))
os.umask(0o077)
S=json.loads(sys.stdin.read(262145))
assert S["schema"]=="root-joint-functional-receiver-input-v1"
OUT=pathlib.Path(S["output_root"]);OUT.mkdir(exist_ok=False)
COUNT={"read_bytes":0,"pin_reads":0,"segments":0,"finite_forward_words":0,"original_head_bindings":0,"original_state_policy_bindings":0,"direction_records":0,"actor_records":0,"value_records":0,"native_gradient_hash_records":0}
def check():
 assert time.monotonic()-START<45 and resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime<24
 assert COUNT["read_bytes"] <= 128*1024*1024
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
 b=canonical(v)
 assert len(b)<=262144
 with (OUT/name).open("xb") as f:f.write(b)
 return {"name":name,"bytes":len(b),"sha256":sha(b)}
RESULT={"schema":"root-joint-functional-independent-reception-v1","scientific_job":S["scientific_job"],"science_replayed":False,"model_imports":0,"VJP_or_optimizer_calls":0,"accepted_as_complete_mismatch":False}
try:
 manifest_raw=read(S["manifest"]["path"],S["manifest"]["bytes"],S["manifest"]["sha256"])
 manifest=parse(manifest_raw);root=pathlib.Path(S["actual_root"])
 assert manifest["menu_completed"] is True and manifest["publication_complete"] is True and manifest["functional_passed"] is False
 assert manifest["reason"]=="COMPLETE_MENU_FUNCTIONAL_MISMATCH" and manifest["files"]==S["files"] and len(S["files"])==36
 names=[r["name"] for r in S["files"]];assert len(set(names))==36
 actual=[]
 for parent,dirs,files in os.walk(root,followlinks=False):
  assert all(not (pathlib.Path(parent)/d).is_symlink() for d in dirs)
  actual.extend((pathlib.Path(parent)/n).relative_to(root).as_posix() for n in files)
 assert sorted(actual)==sorted(names+["ARTIFACT_MANIFEST.json"])
 assert sum(r["bytes"] for r in S["files"])==manifest["payload_bytes"]==60441541
 inputs={};assert len(S["input_pins"])==len({p["path"] for p in S["input_pins"]})==102
 keep={p["path"] for p in S["archives"]}|{S["structure_path"],S["assessment_path"]}
 for p in S["input_pins"]:
  b=read(p["path"],p["bytes"],p["sha256"])
  if p["path"] in keep:inputs[p["path"]]=b
 data={}
 for p in S["files"]:
  if p["name"].endswith(".json"):
   data[p["name"]]=parse(read(str(root/p["name"]),p["bytes"],p["sha256"]))
 result=data["RESULT.json"];admission=data["ADMISSION.json"];runtime=data["RUNTIME.json"]
 assert result==S["original_result"] and result["counters"]==S["expected_counters"]
 assert result["menu_completed"] is True and result["functional_passed"] is False and result["thetaF"] is None and result["new_checkpoint_count"]==0
 assert runtime["progress"]["completed_contexts"]==list(range(8)) and runtime["progress"]["counters"]==S["expected_counters"]
 assert runtime["primary"]=="COMPLETE_MENU_FUNCTIONAL_MISMATCH" and runtime["normal"] is False
 assert admission["input_sha256"]==S["scientific_input_sha256"] and admission["checkpoint_sha256"]==S["checkpoint_sha256"]
 assert sorted((p["path"],p["bytes"],p["sha256"]) for p in admission["all_fixed_read_pins"])==sorted((p["path"],p["bytes"],p["sha256"]) for p in S["input_pins"])
 assert admission["carrier"]["limits"]["memory.max"]=="1073741824" and admission["carrier"]["limits"]["memory.swap.max"]=="0" and admission["carrier"]["limits"]["cpu.max"]=="100000 100000"
 assert admission["carrier"]["affinity"]==[0] and admission["carrier"]["nice"]==15
 structure=parse(inputs[S["structure_path"]]);assessment=parse(inputs[S["assessment_path"]])
 failures=[];containers=[];context_rows=[]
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
   for obj in r["objectives"]:
    key="resource.f64le" if obj["arm"]=="resource" else "net_phi.f64le"
    assert sha(pieces[key])==obj["terminal_words_sha256"] and sha(pieces["raw_edges.f64le"])==obj["weight_words_sha256"]
   containers.append(p);graph_hashes.append(sha(raw))
  assert graph_hashes[0]==graph_hashes[1]
  assert len(r["native_gradient_receipts"])==12
  for receipt in r["native_gradient_receipts"]:
   assert receipt["all16_blocks"] is True and receipt["context"]==c and receipt["raw_native_dtype"]=="f32"
   assert [(x["name"],x["shape"]) for x in receipt["blocks"]]==[(x["name"],x["shape"]) for x in S["parameter_blocks"]]
   assert all(len(x["sha256"])==64 and x["source"] in ("returned_tensor","structurally_unused_zero") for x in receipt["blocks"])
   COUNT["native_gradient_hash_records"]+=1
  assert r["native_gradient_receipts"][-1]["role"]=="same_text_alias_cancellation" and r["native_gradient_receipts"][-1]["all_words_numeric_zero"] is True
  assert r["complete_ndu_channel_check"]["passed"] is True and r["complete_ndu_channel_check"]["parameter_words"]==827123
  assert len(r["independent_direction_checks"])==27 and len(r["independent_raw_actor_checks"])==120 and len(r["value_checks"])==3
  local_fail=[]
  for key,count in (("independent_direction_checks","direction_records"),("independent_raw_actor_checks","actor_records")):
   for j,row in enumerate(r[key]):
    ok=compare(row);COUNT[count]+=1
    if not ok:local_fail.append({"context":c,"path":key+"."+str(j),"data":row})
  for v in r["value_checks"]:
   value,lower,upper,tol=map(frac,(v["binary64_value"],v["original_lower"],v["original_upper"],v["tolerance"]))
   assert tol==Q(1,1<<40)*(1+max(abs(value),abs(lower),abs(upper)))
   assert v["passed"]==(abs(value-lower)<=tol and abs(value-upper)<=tol)
   if v["arm"]!="resource":
    profile="mean" if v["arm"]=="mean" else "implicit_cubic_q8over9"
    old=assessment["laws"]["legacy_hamilton16"]["profiles"][profile]["root_public_classes"][c]
    assert old["contexts"]==[c] and [frac(x) for x in old["value_interval"]]==[lower,upper]
   else:
    mass=[frac(x) for x in assessment["laws"]["legacy_hamilton16"]["leaf_probabilities"][c]]
    assert lower==upper==sum((p*(Q(19,64)-Q((10,15,19)[leaf["depth"]],64)) for p,leaf in zip(mass,tree["leaves"])),Q(0))
   assert v["passed"] is True;COUNT["value_records"]+=1
  assert r["functional_passed"]==(not local_fail)
  failures.extend(local_fail);context_rows.append({"context":c,"failed_directions":len(local_fail),"forward_pair_sha256":graph_hashes[0]})
 assert failures==S["failures"] and len(failures)==13
 assert COUNT["segments"]==3392 and COUNT["original_head_bindings"]==1216 and COUNT["original_state_policy_bindings"]==288
 assert [COUNT[k] for k in ("direction_records","actor_records","value_records","native_gradient_hash_records")]==[216,960,24,96]
 for p in S["input_pins"]:read(p["path"],p["bytes"],p["sha256"])
 RESULT.update(accepted_as_complete_mismatch=True,original_functional_passed=False,original_exit_code=1,all37_original_artifacts_complete=True,full_forward_container_bytes=58365696,context_records=context_rows,failures=failures,gradient_arrays_independently_recomputed=False,native_gradient_hashes_are_metadata_only=True,fixed_tolerance_changed=False,thetaF=None)
except Exception as e:
 import traceback
 RESULT.update(receiver_error=type(e).__name__+":"+str(e),traceback=traceback.format_exc())
finally:
 usage=resource.getrusage(resource.RUSAGE_SELF)
 RESULT.update(counts=COUNT,cpu_seconds=usage.ru_utime+usage.ru_stime,wall_seconds=time.monotonic()-START,rss_bytes=usage.ru_maxrss*1024)
 p=publish("RESULT.json",RESULT)
 print(json.dumps({"result":p,"accepted_as_complete_mismatch":RESULT["accepted_as_complete_mismatch"],"receiver_error":RESULT.get("receiver_error")},sort_keys=True))
sys.exit(0 if RESULT["accepted_as_complete_mismatch"] else 1)
