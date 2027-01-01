"""Freeze references for cached 552-row parent/current tail replay.
Standard library only: zero Torch import, model, optimizer, RNG or encoder.
"""
from pathlib import Path
import argparse, ast, hashlib, json, math, os, stat, struct
PARENT_ID="76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6"
CHILD_ID="8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a"
PARENT_ADAPTER="52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73"
CHILD_ADAPTER="94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
PARENT_MANIFEST="e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904"
CHILD_MANIFEST="4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9"
BASE_ID="24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7"
SOURCE_PINS={
 "model.py":"64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d",
 "resident_model.py":"5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb",
 "resident_action_v2_research.py":"57107c7d5ba3eb72dd20ca7985a454f7c70b9c57dcfe417454fa49396edd5674",
 "integrity.py":"85b038abf31b281a6972d48ac2ed96c2124353f47c17316dcdb10b331de01694",
 "common.py":"09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f",
 "storage_and_replay.py":"bb2f5af5488188d0fd9b95917e3f0fb7100343044a0a6b721d3cb1dfb08ff584",
 "protection_guards.py":"cee2c0eab51f710436f4da4b63e66316f8b1a32be4ad1314f29150e8df295f54"}
SHAPES={"scorer1_input":([1,7,768],21504),"scorer3_input":([1,7,768],21504),
 "act_input":([1,772],3088),"act2_input":([1,256],1024),"price_logits":([1,7],28),
 "raw_price_probs":([1,7],28),"action_logits":([1,2],8)}
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def jb(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def unique(b):
 def pairs(xs):
  d={}
  for k,v in xs:need(k not in d,"DUPLICATE_JSON_KEY");d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs)
def safe_read(p,cap=4194304):
 p=Path(p);fd=os.open(p,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,"REGULAR_BOUNDED_INPUT")
  with os.fdopen(fd,"rb",closefd=False) as f:b=f.read(cap+1)
  z=os.fstat(fd);ks=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_nlink","st_mode")
  need(len(b)==a.st_size and all(getattr(a,k)==getattr(z,k) for k in ks),"INPUT_CHANGED");return b
 finally:os.close(fd)
def read_ref(root,rr):
 p=root/rr["path"];need(p.resolve().is_relative_to(root.resolve()),"ROOT_ESCAPE")
 b=safe_read(p);need(len(b)==rr["bytes"] and sha(b)==rr["sha256"],"INPUT_PIN:"+rr["path"]);return b
def ref(root,p,expected=None):
 b=safe_read(p)
 if expected:need(sha(b)==expected,"EXPECTED_SHA")
 return {"path":str(p.relative_to(root)),"bytes":len(b),"sha256":sha(b)}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def adapter(raw):
 n=struct.unpack("<Q",raw[:8])[0];need(2<=n<=65536 and 8+n<len(raw),"SAFETENSORS_HEADER")
 d=unique(raw[8:8+n]);out={};ranges=[]
 for k,v in d.items():
  if k=="__metadata__":continue
  a,b=v["data_offsets"];shape=v["shape"];need(v["dtype"]=="F32" and all(type(x)is int and x>0 for x in shape),"FACTOR_PROFILE")
  need(0<=a<b<=len(raw)-8-n and b-a==4*math.prod(shape),"FACTOR_EXTENT")
  val=raw[8+n+a:8+n+b];need(all(math.isfinite(x[0]) for x in struct.iter_unpack("<f",val)),"FINITE_FACTORS")
  out[k]={"shape":shape,"bytes":len(val),"sha256":sha(val),"offset":8+n+a};ranges.append((a,b))
 ranges.sort();need(ranges[0][0]==0 and ranges[-1][1]==len(raw)-8-n and all(x[1]==y[0] for x,y in zip(ranges,ranges[1:])),"FACTOR_COVERAGE")
 return out
def join_hits(x,needles):
 out={k:[] for k in needles}
 def walk(v,p):
  if isinstance(v,dict):
   for k,z in v.items():walk(z,p+"/"+k)
  elif isinstance(v,list):
   for k,z in enumerate(v):walk(z,p+"/"+str(k))
  elif isinstance(v,str):
   for k,n in needles.items():
    if v==n:out[k].append(p)
 walk(x,"");return out
def prepare(root,out):
 root=Path(root);out=Path(out);out.mkdir(exist_ok=False,mode=0o700);inv={}
 for g in ("phasea","price480"):
  for e in unique(safe_read(root/(g+"_RECOVERED_MANIFEST.json"))):inv.setdefault(e["sha256"],[]).append(root/"inputs"/g/e["path"])
 def locate(h):
  need(h in inv,"MISSING_FIXED_CONTENT:"+h);p=sorted(inv[h],key=lambda p:(len(str(p)),str(p)))[0];return ref(root,p,h)
 inputs={"schema":"wsp0b80.pocket552.cached-tail.inputs.v1","rows":[],"sources":{},"capture_manifests":{},
  "parent_manifest":ref(root,root/"actual_parent_candidate.json",PARENT_MANIFEST),"child_manifest":locate(CHILD_MANIFEST),
  "parent_adapter":locate(PARENT_ADAPTER),"child_adapter":locate(CHILD_ADAPTER)}
 parent=unique(read_ref(root,inputs["parent_manifest"]));child=unique(read_ref(root,inputs["child_manifest"]))
 for d,cid,ad in ((parent,PARENT_ID,PARENT_ADAPTER),(child,CHILD_ID,CHILD_ADAPTER)):
  need(d["candidate_id"]==cid and d["adapter_sha256"]==ad,"CHECKPOINT_ID")
  need(sha(json.dumps({k:v for k,v in d.items() if k!="candidate_id"},sort_keys=True,separators=(",",":"),allow_nan=False).encode())==cid,"CANDIDATE_DIGEST")
 need(parent["action_head_trained"] is False and parent["profile"]["action_head_trainable"] is False,"PARENT_PLAIN_ACT")
 need(child["price_input_profile"]==child["parent_price_input_profile"]==child["action_input_profile"]=="LEGACY_RAW_CAUSAL_QUOTES_V1","COMMON_INPUT_PROFILE")
 hits=join_hits(child,{"candidate":PARENT_ID,"adapter":PARENT_ADAPTER,"manifest":PARENT_MANIFEST});need(all(hits.values()),"ACTUAL_PARENT_JOIN")
 inputs["lineage_evidence"]={"parent_join_paths":hits,"input_profile":"LEGACY_RAW_CAUSAL_QUOTES_V1",
  "parent_explicit_price_input_profile_field_present":"price_input_profile" in parent,
  "historical_parent_model_source_sha256":parent["source_sha256"]["model.py"],
  "historical_parent_torch_version":parent["torch_version"],"common_frozen_graph_not_historical_full_GPU_execution":True}
 for name,h in SOURCE_PINS.items():
  rr=locate(h);ast.parse(read_ref(root,rr));inputs["sources"][name]=rr
 pf=adapter(read_ref(root,inputs["parent_adapter"]));cf=adapter(read_ref(root,inputs["child_adapter"]))
 expected={"model.scorer.1.A":[2,768],"model.scorer.1.B":[4,2],"model.scorer.3.A":[1,768],"model.scorer.3.B":[1,1]}
 need({k:v["shape"] for k,v in pf.items()}==expected,"PARENT_FOUR_FACTORS")
 need({k:v["shape"] for k,v in cf.items()}=={**expected,"model.act_head.2.A":[1,64],"model.act_head.2.B":[2,1]},"CHILD_SIX_FACTORS")
 inputs["factor_metadata"]={"parent":pf,"child":cf}
 orig=root/"inputs/phasea/frozen_prelaunch/prior_R7_complete/original_inputs/inputs"
 captures=[("old72",72,orig/"original72_capture/MANIFEST.json","275be5f17c125871fbc7cc319722336d00d0a53db55f8f86a9a0f92796284180",937),
  ("historical480",480,root/"inputs/price480/output/worker/capture/MANIFEST.json","137ffc6f3bc65253f8e7bcec0f9206c2f1f94f555fc771336d4989cceee23cb5",6241)]
 counts={}
 for group,n,mp,h,total in captures:
  mr=ref(root,mp,h);m=unique(read_ref(root,mr));base=mp.parent;records={e["name"]:e for e in m["records"]}
  need(len(records)==len(m["records"])==total and m["complete_row_receipts"]==n and m["status"]=="CAPTURE_COMPLETE_NOT_REPAIR","CAPTURE_MANIFEST")
  for name,e in records.items():
   need(Path(name).name==name,"CAPTURE_MEMBER_NAME");b=safe_read(base/name);need(len(b)==e["bytes"] and sha(b)==e["sha256"],"CAPTURE_COMPLETE_PIN")
  binding=unique(safe_read(base/"STARTED.json"))["binding"]
  need(binding["adapter_sha256"]==CHILD_ADAPTER and binding["candidate_id"]==CHILD_ID and binding["base_id"]==BASE_ID,"CAPTURE_CHILD_BINDING")
  need(binding["factor_words"]=={k:{a:v[a] for a in ("bytes","sha256","shape")}|{"dtype":"float32"} for k,v in cf.items()},"CAPTURE_FACTOR_BINDING")
  inputs["capture_manifests"][group]=mr
  for i in range(n):
   name=f"{i:03d}_receipt.json";row=unique(safe_read(base/name))
   need(row["index"]==i and row["batch_rows"]==1 and row["forward_mode"]=="EVAL_NO_GRAD","ROW_NUMERIC_PROFILE")
   kind="PRICE" if group=="historical480" or i<32 else "ACT"
   need(row["kind"]==kind and type(row["target_class"])is int and 0<=row["target_class"]<7,"ROW_LABEL")
   for k in ("kind","row_id","input_id"):need(row[k]==binding["ordered_rows"][i][k],"ROW_ID_BINDING")
   if group=="historical480":need(row["parent_correct"] is None and row["frozen_parent_probs"] is None and row["current_forward_candidate_id"]==CHILD_ID,"PREVIOUS_PARENT480_UNAVAILABLE")
   rr={"ordinal":len(inputs["rows"]),"capture_index":i,"group":("price_train32" if i<32 else "act_protection40") if group=="old72" else "exposed_price480",
    "receipt":ref(root,base/name,records[name]["sha256"]),"row_id":row["row_id"],"input_id":row["input_id"],
    "target_class":row["target_class"],"historical_parent_correct":row.get("parent_correct"),"historical_parent_probs":row.get("frozen_parent_probs"),"tensors":{}}
   for tensor,(shape,nb) in SHAPES.items():
    q=row["tensors"][tensor];need(q["shape"]==shape and q["dtype"]=="torch.float32" and q["byte_order"]=="little" and q["bytes"]==nb,"TENSOR_PROFILE")
    tr=ref(root,base/q["name"],q["sha256"]);need(tr["bytes"]==nb,"TENSOR_SIZE")
    need(all(math.isfinite(x[0]) for x in struct.iter_unpack("<f",read_ref(root,tr))),"FINITE_CAPTURE")
    rr["tensors"][tensor]={**tr,"shape":shape,"dtype":"float32"}
   mask=row["tensors"]["input_marker_mask"];mrk=ref(root,base/mask["name"],mask["sha256"]);need(read_ref(root,mrk)==b"\x01"*7,"ALL_SEVEN_MARKERS")
   qt=row["tensors"]["input_qtype"];need(safe_read(base/qt["name"])==struct.pack("<q",0),"CHOICE_QTYPE")
   rr["marker_mask"]=mrk;inputs["rows"].append(rr)
  counts[group]={"verified_manifest_records":total,"rows":n}
 need(len(inputs["rows"])==552,"ROWS_552")
 need(not({x["row_id"] for x in inputs["rows"][:32]}&{x["row_id"] for x in inputs["rows"][72:]}),"OLD32_EXCLUSION")
 hr=ref(root,orig/"original_full_three_layer_snapshot/MANIFEST.json","1616fd793dd7328364d0c854152231712320af3f6299ee05389c7f5a0913d8ac")
 hm=unique(read_ref(root,hr));hp=(root/hr["path"]).parent
 need(hm["base_id"]==BASE_ID and hm["parent_adapter_sha256"]==PARENT_ADAPTER and hm["latest_adapter_sha256"]==CHILD_ADAPTER,"HEAD_BINDING")
 inputs["head_manifest"]=hr;inputs["head_tensors"]={}
 for q in hm["tensors"]:
  parts=[];body=b""
  for pt in q["parts"]:
   need(pt["offset"]==len(body),"SNAPSHOT_PART_OFFSET");rr=ref(root,hp/pt["name"],pt["sha256"]);need(rr["bytes"]==pt["bytes"],"SNAPSHOT_PART_SIZE");parts.append(rr);body+=read_ref(root,rr)
  need(len(body)==q["bytes"] and sha(body)==q["sha256"] and q["dtype"]=="float32","SNAPSHOT_TENSOR")
  inputs["head_tensors"][q["name"]]={"shape":q["shape"],"parts":parts,"bytes":len(body),"sha256":sha(body)}
 need(inputs["head_tensors"]["parent_act_head_2"]["sha256"]==inputs["head_tensors"]["base_act_head_2"]["sha256"],"PARENT_ACT_IS_BASE")
 ar=locate("79c20110ec9e5acd2544b1b7675839be6b34c56c91fea07e64902958f0801fd2");am=unique(read_ref(root,ar));ab=(root/ar["path"]).parent
 inputs["act0_manifest"]=ar;inputs["act0_tensors"]={}
 for t in am["tensors"]:
  rr=ref(root,ab/t["f32_file"],t["f32_sha256"]);need(rr["bytes"]==t["f32_bytes"],"ACT0_SIZE");inputs["act0_tensors"][t["tensor"]]={**rr,"shape":t["shape"]}
 inputs["preparation_accounting"]={"new_Actor":0,"new_encoder":0,"new_tail":0,"new_fit":0,"Torch_import":0,"new_parameters":0,"verified_captures":counts}
 inputs["preparation_source_sha256"]=sha(safe_read(__file__))
 b=jb(inputs);put(out/"INPUT_MANIFEST.json",b)
 receipt={"status":"PREPARED_NO_MODEL_EXECUTION","input_manifest_bytes":len(b),"input_manifest_sha256":sha(b),"rows":552,
  "group_counts":{"price_train32":32,"act_protection40":40,"exposed_price480":480},"counts":inputs["preparation_accounting"]}
 put(out/"PREPARATION_RECEIPT.json",jb(receipt));print(json.dumps(receipt))
if __name__=="__main__":
 ap=argparse.ArgumentParser();ap.add_argument("--root",required=True);ap.add_argument("--out",required=True);a=ap.parse_args();prepare(Path(a.root),Path(a.out))

