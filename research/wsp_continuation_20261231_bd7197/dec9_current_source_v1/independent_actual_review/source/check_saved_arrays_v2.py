"""Saved-only extended audit: pinned labels, head NPY and prediction bytes. No model import/load, image decoding, forward, training or RNG."""
import argparse,collections,hashlib,io,json,os,pathlib,resource,signal,stat,sys,time,zipfile
START=time.monotonic()
def need(v,m):
 if not v:raise RuntimeError(m)
def stop(*a):raise TimeoutError("saved-only checker bound")
def sha(b):return hashlib.sha256(b).hexdigest()
def read_regular(p,n,h):
 s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_size==n,"outer regular fixed size")
 b=p.read_bytes();need(len(b)==n and sha(b)==h,"outer original byte identity");return b
def scan(z,maxn,maxbytes):
 info=z.infolist();need(0<len(info)<=maxn and len({x.filename for x in info})==len(info),"unique bounded archive")
 need(sum(x.file_size for x in info)<=maxbytes,"archive decompressed bound")
 out={}
 for x in info:
  need(not x.flag_bits&1 and x.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),"plain bounded compression")
  h=hashlib.sha256();n=0
  with z.open(x) as f:
   while True:
    b=f.read(65536)
    if not b:break
    n+=len(b);h.update(b)
  need(n==x.file_size,"full CRC-verified member")
  out[x.filename]={"bytes":n,"sha256":h.hexdigest(),"crc32":format(x.CRC,"08x")}
 return out
def text(z,name,maximum):
 x=z.getinfo(name);need(x.file_size<=maximum,"bounded saved text")
 b=z.read(name);return b.decode("utf8")
def js(z,name,maximum=8388608):return json.loads(text(z,name,maximum))
def clean_rel(path):
 marker="/execution_once/";need(marker in path,"fixed original execution path")
 return "actual/"+path.split(marker,1)[1]
def original_matches(index,descriptor,member):
 need(member in index and descriptor["bytes"]==index[member]["bytes"] and descriptor["sha256"]==index[member]["sha256"],"saved descriptor "+member)

def npy_f32(raw,shape):
 import ast,struct
 need(raw[:6]==b"\x93NUMPY" and raw[6:8] in (b"\x01\x00",b"\x02\x00"),"fixed NPY version")
 n=struct.unpack_from("<H" if raw[6]==1 else "<I",raw,8)[0];offset=10 if raw[6]==1 else 12
 need(n<=4096 and offset+n<=len(raw),"bounded NPY header")
 h=ast.literal_eval(raw[offset:offset+n].decode("latin1"));need(set(h)=={"descr","fortran_order","shape"} and h["descr"]=="<f4" and h["fortran_order"] is False and h["shape"]==shape,"fixed little-endian contiguous F32 shape")
 count=1
 for s in shape:count*=s
 data=raw[offset+n:];need(len(data)==4*count,"F32 payload length")
 words=struct.unpack("<"+"I"*count,data);need(all((w>>23)&255!=255 for w in words),"finite F32 words")
 return data,words
def head_arrays(z,member):
 with zipfile.ZipFile(io.BytesIO(z.read(member))) as h:
  need(set(h.namelist())=={"weight.npy","bias.npy"} and len(h.infolist())==2 and sum(x.file_size for x in h.infolist())<4096,"two bounded head NPY members")
  w=npy_f32(h.read("weight.npy"),(10,32));b=npy_f32(h.read("bias.npy"),(10,))
 return w,b
def compensated_sum(xs):
 hi=0.0;lo=0.0
 for x in xs:
  t=hi+x
  lo+=((hi-t)+x) if abs(hi)>=abs(x) else ((x-t)+hi)
  hi=t
 return hi+lo if lo else hi
def verify_metric(saved,truth,pred):
 import struct
 need(len(truth)==len(pred) and all(p<10 for p in pred),"prediction uint8 domain/extent")
 matrix=[[0]*10 for _ in range(10)]
 for y,p in zip(truth,pred):matrix[y][p]+=1
 need(matrix==saved["confusion_matrix"],"independent saved prediction/gold confusion")
 totals=[sum(row) for row in matrix];recall=[matrix[i][i]/totals[i] for i in range(10)]
 precision=[matrix[i][i]/sum(matrix[j][i] for j in range(10)) if sum(matrix[j][i] for j in range(10)) else 0.0 for i in range(10)]
 correct=sum(matrix[i][i] for i in range(10));n=len(truth)
 # Original torch long/long true division returns a default-F32 scalar.
 # For n<=10000 the exact ratio cannot lie within binary64 rounding of a
 # binary32 midpoint except an exact representable midpoint; this two-stage
 # conversion therefore gives the same nearest-even F32 ratio.
 acc32=struct.unpack("<f",struct.pack("<f",correct/n))[0]
 need(saved["accuracy"]==acc32,"original F32 scalar accuracy")
 need(saved["recall"]==recall and saved["precision"]==precision,"binary64 per-class metrics")
 ba=compensated_sum(recall)/10
 need(saved["balanced_accuracy"]==ba,"original compensated-sum balanced accuracy")
 return {"correct":correct,"rows":n,"accuracy":acc32,"balanced_accuracy":ba,"recall":recall,"precision":precision,"confusion_matrix":matrix}
def audit_saved_arrays(z,r):
 import struct
 def label(name,size,digest,count):
  member="fixed_public_inputs/"+digest+"/"+name;raw=z.read(member)
  need(len(raw)==size and sha(raw)==digest and struct.unpack_from(">II",raw)==(2049,count),"original label IDX identity")
  payload=raw[8:];need(len(payload)==count and all(y<10 for y in payload),"original label domain")
  return payload
 train=label("train-labels-idx1-ubyte",60008,"65a50cbbf4e906d70832878ad85ccda5333a97f0f4c3dd2ef09a8a9eef7101c5",60000)
 test=label("t10k-labels-idx1-ubyte",10008,"ff7bcfd416de33731a308c3f266cc351222c34898ecbeaf847f06e48f7ec33f2",10000)
 smember="fixed_public_inputs/8ff293fd25a220c2a86378d61dcd0622b7ed264bc99a6358efe319ab032785bd/manifest.json"
 mraw=z.read(smember);need(len(mraw)==650098 and sha(mraw)=="8ff293fd25a220c2a86378d61dcd0622b7ed264bc99a6358efe319ab032785bd","original ordered split manifest")
 m=json.loads(mraw);seen=set();truth={}
 pins={"train_indices":(53821,"1cd8a11bf88a88d97624920c8bdf19e6e407bc12ad02638fea919b7158645f55"),"validation_indices":(5979,"972e43ec1dc7a3de56d5647f7d30a3125b5c081af26d241ae03d4dcd4ff17700"),"repair_indices":(200,"6b2bb337520e6f5cd5211e9c633c896df716d56cf12ece04a3e7e750056ce28b")}
 for key,(count,h) in pins.items():
  ids=m[key];need(len(ids)==count and all(type(i) is int and 0<=i<60000 for i in ids) and len(set(ids))==count and not (set(ids)&seen),"ordered disjoint split")
  need(sha(json.dumps(ids).encode())==h,"exact ordered indices");seen.update(ids)
  if key!="train_indices":truth[key.split("_")[0]]=bytes(train[i] for i in ids)
 need(len(seen)==60000 and m["test_count"]==10000,"complete original split coverage");truth["test"]=test
 counts={"head_archives_decoded":0,"head_npy_arrays_decoded":0,"head_f32_words_checked":0,"prediction_vectors_decoded":0,"prediction_label_pairs_compared":0,"label_IDX_files_decoded":2,"label_bytes_decoded":70000,"image_arrays_decoded":0,"checkpoint_model_loads":0,"metrics_recomputed":0,"selections_recomputed":0}
 cases=[]
 def retained(a,b):return all(x-y<=.02 for x,y in zip(a["recall"],b["recall"]))
 for item in r["cases"]:
  record=item["record"];proposals=record["proposals"];by={p["tag"]:p for p in proposals}
  decoded={}
  for p in proposals:
   a=head_arrays(z,clean_rel(p["artifact"]["path"]));decoded[p["tag"]]=a
   counts["head_archives_decoded"]+=1;counts["head_npy_arrays_decoded"]+=2;counts["head_f32_words_checked"]+=330
  parent=decoded["source"];metrics={};support=[]
  for p in proposals:
   tag=p["tag"];a=decoded[tag];meta=p["metadata"]
   changed_w=[i for i,(x,y) in enumerate(zip(a[0][1],parent[0][1])) if x!=y]
   changed_b=[i for i,(x,y) in enumerate(zip(a[1][1],parent[1][1])) if x!=y]
   need(len(changed_w)==meta["weight_words_changed"] and len(changed_b)==meta["bias_words_changed"],"byte-exact reported changed word counts")
   group=meta["group"];row=meta["diagnosed_row"]
   if group=="source":need(not changed_w and not changed_b,"source identity head")
   elif group=="bias_outlier":need(not changed_w and len(changed_b)<=1,"bias-only scope")
   else:
    need(not changed_b,"weight-only head scope")
    if row is not None:need(type(row) is int and 0<=row<10 and all(row*32<=i<(row+1)*32 for i in changed_w),"localized row support")
    else:need(len(changed_w)<=320,"all-row support")
   need(meta["hidden_tensors_changed"]==0,"producer hidden tensor claim retained")
   support.append({"tag":tag,"group":group,"diagnosed_row":row,"weight_changed":len(changed_w),"bias_changed":len(changed_b)})
   metrics[tag]={}
   for split in ("repair","validation","test"):
    old=p["metrics"][split];raw=z.read(clean_rel(old["prediction_artifact"]["path"]))
    metrics[tag][split]=verify_metric(old,truth[split],raw)
    counts["prediction_vectors_decoded"]+=1;counts["prediction_label_pairs_compared"]+=len(raw);counts["metrics_recomputed"]+=1
  source=metrics["source"]["validation"];expected={}
  for group in ("analytic_all","analytic_localized","adam_all","adam_localized"):
   menu=[by["source"]]+[p for p in proposals if p["metadata"]["group"]==group]
   eligible=[(i,p) for i,p in enumerate(menu) if retained(source,metrics[p["tag"]]["validation"])]
   _,win=min(eligible,key=lambda v:(-metrics[v[1]["tag"]]["validation"]["balanced_accuracy"],v[1]["metadata"]["update_l2_F64"],v[0]))
   if metrics[win["tag"]]["validation"]["balanced_accuracy"]<=source["balanced_accuracy"]:win=by["source"]
   expected[group]=win["tag"];counts["selections_recomputed"]+=1
  best=source["balanced_accuracy"];winner="source"
  for tag in ("analytic_all/ridge_1.00","analytic_all/pinv_1.00"):
   q=metrics[tag]["validation"]
   if retained(source,q) and q["balanced_accuracy"]>best:best=q["balanced_accuracy"];winner=tag
  expected["source_ridge_pinv"]=winner;expected["bias_outlier_raw"]="bias_outlier";counts["selections_recomputed"]+=2
  for name,tag in expected.items():need(record["choices_fixed_before_test"][name]["selected_tag"]==tag,"independent saved validation selection")
  need(record["choices_fixed_before_test"]["bias_outlier_raw"]["validation_retention_pass"]==retained(source,metrics["bias_outlier"]["validation"]),"raw bias retention flag")
  summary={k:{"tag":v,"validation":metrics[v]["validation"],"test":metrics[v]["test"]} for k,v in expected.items()}
  cases.append({"case":item["case"],"source":metrics["source"],"selected":summary,"support":support})
 need(counts["head_archives_decoded"]==324 and counts["head_f32_words_checked"]==106920 and counts["prediction_vectors_decoded"]==972 and counts["prediction_label_pairs_compared"]==5241996 and counts["metrics_recomputed"]==972 and counts["selections_recomputed"]==54,"complete saved-array audit count")
 return {"schema":"hepta.dec9.saved-array-metric-audit.v1","pass":True,"counts":counts,"cases":cases,
   "constraints":["Head support is relative to each saved source-head artifact. No original model checkpoint is loaded, and hidden tensors are not re-extracted.","Selection uses independently recomputed validation metrics and the original reported F64 norm tie-breaker; this audit does not rerun a framework norm kernel.","The original validation set was already used to choose source checkpoint epochs; it is not a newly independent holdout.","Same-seed BASE/BIAS/US1 are paired conditions, not nine independent training seeds.","No model prediction, training, optimizer step or application RNG operation was performed."]}

def main():
 ap=argparse.ArgumentParser();ap.add_argument("--zip",required=True);ap.add_argument("--out",required=True);a=ap.parse_args()
 signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
 signal.setitimer(signal.ITIMER_REAL,55);resource.setrlimit(resource.RLIMIT_CPU,(40,41))
 resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 p=pathlib.Path(a.zip);raw=read_regular(p,17147815,"a554fcdd591bf27be0f884bca8f303e4731056f48a8a983197b6b1acc29b7a28")
 with zipfile.ZipFile(io.BytesIO(raw)) as outer:
  oi=scan(outer,64,33554432);need(len(oi)==26,"26 actual outer members")
  owner=js(outer,"execution_once/OWNER_TERMINAL.json")
  exp=js(outer,"CLOUD_EXPORT_MANIFEST.json")
  for d in exp["members"]:original_matches(oi,d,d["member"])
  need(len(exp["members"])==25 and exp["error"] is None and exp["status_before_export"]=="completed","successful scientific prefix at outer export")
  need(owner["status"]=="completed" and owner["exit_code"]==0 and owner["error"] is None,"saved scientific owner success")
  need(owner["cleanup"]["reaped"] is True and owner["cleanup"]["returncode"]==0 and owner["cleanup"]["WNOWAIT_before_reap"] is True,"actual child reaped")
  izname="execution_once/DIAGNOSIS_CURRENT_SOURCE_EVIDENCE.private.zip"
  original_matches(oi,owner["result"]["archive"]["zip"],izname)
  innerraw=outer.read(izname);need(len(innerraw)==16763032 and sha(innerraw)=="c206d17a6d09291d60a88abb80419d069731976f18a13d872cecaac0f1d22155","exact inner archive")
 with zipfile.ZipFile(io.BytesIO(innerraw)) as z:
  ii=scan(z,2048,134217728);need(len(ii)==1700 and sum(d["bytes"] for d in ii.values())==78774027,"inner member extent")
  manifest=js(z,"actual/ARTIFACT_MANIFEST.json")
  need(len(manifest["members"])==1699 and len({d["member"] for d in manifest["members"]})==1699,"manifest unique complete members")
  for d in manifest["members"]:original_matches(ii,d,d["member"])
  need(set(ii)=={d["member"] for d in manifest["members"]}|{"actual/ARTIFACT_MANIFEST.json"},"exact manifest closure")
  original_matches(ii,owner["result"]["archive"]["manifest"],"actual/ARTIFACT_MANIFEST.json")
  wt=js(z,"actual/WORKER_TERMINAL.json");r=js(z,"actual/outputs/RESULT.json")
  original_matches(ii,owner["result"]["worker_terminal"],"actual/WORKER_TERMINAL.json")
  original_matches(ii,owner["result"]["result"],"actual/outputs/RESULT.json")
  original_matches(ii,wt["result"],"actual/outputs/RESULT.json")
  need(wt["status"]=="completed" and wt["exit_code"]==0 and wt["error"] is None,"saved worker completed")
  need(r["status"]=="completed_current_source_adapter" and r["all_fixed_arms_completed"] is True and r["case_count"]==9 and r["fixed_state_slots"]==324,"full producer result")
  need(r["counts"]==wt["counts"],"worker and result counters exact")
  for k,v in r["expected_completed_counts"].items():need(type(r["counts"][k]) is int and r["counts"][k]==v,"producer complete count "+k)
  need(r["test_selected_winner"] is None and r["test_used_for_training"] is False and r["production_adoption_count"]==0,"saved result scope")
  seal=js(z,"actual/outputs/GLOBAL_SELECTION_SEAL.json")
  original_matches(ii,r["global_selection_seal"],"actual/outputs/GLOBAL_SELECTION_SEAL.json")
  need(seal["case_count"]==9 and seal["proposal_slots"]==324 and seal["all_case_choices_finalized"] is True and seal["test_evaluation_started"] is False and seal["selection_uses_test"] is False,"global pretest selection seal")
  need(len(seal["candidate_heads"])==324 and len(seal["case_validation_records"])==9,"seal closure")
  for d in seal["candidate_heads"]+seal["case_validation_records"]:original_matches(ii,d,clean_rel(d["path"]))
  events=[json.loads(line) for line in text(z,"actual/EVENTS.jsonl",16777216).splitlines() if line]
  ec=collections.Counter(e["event"] for e in events)
  for key,value in {"case_intent":9,"adam_trajectory_intent":18,"adam_epoch_return":18000,
      "fixed_snapshot_durable":162,"adam_trajectory_return":18,"metric_intent":972,"metric_return":972,
      "case_validation_sealed":9,"global_selection_sealed":1,"test_semantic_decode_intent":1,
      "test_semantic_decode_return":1,"case_final_return":9,"all_fixed_arms_completed":1}.items():
   need(ec[key]==value,"saved journal completed "+key)
  elapsed=[e["elapsed_worker_prefix_s"] for e in events];need(all(a<=b for a,b in zip(elapsed,elapsed[1:])),"journal monotonic prefix")
  position={key:[i for i,e in enumerate(events) if e["event"]==key] for key in ec}
  need(max(position["case_validation_sealed"])<position["global_selection_sealed"][0]<position["test_semantic_decode_intent"][0]<position["test_semantic_decode_return"][0],"global seal before test")
  epoch_groups=collections.defaultdict(list)
  for e in events:
   if e["event"]=="adam_epoch_return":epoch_groups[(e["case"],e["mode"])].append(e["epoch"])
  need(len(epoch_groups)==18 and all(es==list(range(1,1001)) for es in epoch_groups.values()),"18 complete ordered original generators")
  all_head_members=set();all_prediction_members=set();case_rows=[]
  need(len(r["cases"])==9 and len({x["case"] for x in r["cases"]})==9,"nine unique cases")
  for item in r["cases"]:
   cid=item["case"];record=item["record"];original_matches(ii,item["result"],clean_rel(item["result"]["path"]))
   need(record==js(z,clean_rel(item["result"]["path"])),"case FINAL equals result copy")
   vd=record["validation_record"];original_matches(ii,vd,clean_rel(vd["path"]));validation=js(z,clean_rel(vd["path"]))
   need(record["choices_fixed_before_test"]==validation["choices"] and validation["test_metrics_read"] is False,"choices retained without test")
   proposals=record["proposals"];need(len(proposals)==36 and len({q["tag"] for q in proposals})==36,"36 complete slots")
   valby={q["tag"]:q for q in validation["proposals"]};need(set(valby)=={q["tag"] for q in proposals},"same validation menu")
   for q in proposals:
    v=valby[q["tag"]];need(q["artifact"]==v["artifact"] and q["metadata"]==v["metadata"],"proposal identity after test")
    hm=clean_rel(q["artifact"]["path"]);original_matches(ii,q["artifact"],hm);all_head_members.add(hm)
    need(q["metrics"]["repair"]==v["metrics"]["repair"] and q["metrics"]["validation"]==v["metrics"]["validation"],"pretest metrics preserved")
    for split,rows in (("repair",200),("validation",5979),("test",10000)):
     metric=q["metrics"][split];pd=metric["prediction_artifact"];member=clean_rel(pd["path"])
     original_matches(ii,pd,member);need(pd["bytes"]==rows and metric["prediction_shape"]==[rows] and metric["prediction_dtype"]=="|u1","prediction bytes only")
     all_prediction_members.add(member)
   case_rows.append({"case":cid,"slots":len(proposals),"choices":record["choices_fixed_before_test"],"final_record_sha256":item["result"]["sha256"]})
  need(len(all_head_members)==324 and len(all_prediction_members)==972,"persisted output counts")
  need(sum(ii[n]["bytes"] for n in all_prediction_members)==5241996,"saved prediction byte total")
  need(r["input_precheck"]==r["input_postcheck"]==owner["result"]["input_precheck"]==owner["result"]["input_postcheck"],"producer reported pre/post closure equal")
  binary_review=audit_saved_arrays(z,r)
  needed={"torch","numpy","scipy","torchvision"};need(not (needed&set(sys.modules)),"no numerical imports")
  result={"schema":"hepta.dec9.saved-only-inner-evidence-audit.v1","review_pass":True,
   "outer_archive_sha256":sha(raw),"inner_archive_sha256":sha(innerraw),"outer_members":len(oi),"inner_members":len(ii),
   "all_member_crc_sha_and_manifest_verified":True,"outer_source_freeze_sha256":oi["SOURCE_FREEZE.json"]["sha256"],
   "science_result":ii["actual/outputs/RESULT.json"],"worker_terminal":ii["actual/WORKER_TERMINAL.json"],
   "owner_status":owner["status"],"owner_exit_code":owner["exit_code"],"worker_status":wt["status"],"worker_exit_code":wt["exit_code"],
   "provider_failed_status_not_overwritten":True,"whole_workflow_success_claimed":False,
   "actual_producer_counts":r["counts"],"expected_counts_separately":r["expected_completed_counts"],
   "journal_records":len(events),"journal_events":dict(ec),"complete_epoch_groups":len(epoch_groups),
   "head_count":len(all_head_members),"prediction_count":len(all_prediction_members),"prediction_bytes":5241996,
   "case_records":case_rows,"reported_input_pre_post":r["input_precheck"],
   "worker_timing":r["timing"],"worker_terminal_wall_prefix":wt["elapsed_before_terminal_fsync_s"],
   "owner_wall_prefix":owner["elapsed_before_terminal_fsync_s"],"owner_process_cpu_prefix":owner["process_cpu_s"],
   "saved_array_review":binary_review,"limits":{"model_checkpoint_loads":0,"image_semantic_decodes":0,"runtime_files_not_rehashed_on_released_provider":True},
   "audit_counts":{"model_imports":0,"array_decodes":binary_review["counts"],"forward":0,"fit":0,"RNG_application_calls":0,"science_dispatches":0,"H_calls":0},
   "audit_elapsed_prefix_s":time.monotonic()-START}
  target=pathlib.Path(a.out);target.parent.mkdir(parents=True,exist_ok=True)
  encoded=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
  with target.open("xb") as f:f.write(encoded);f.flush();os.fsync(f.fileno())
  fd=os.open(target.parent,os.O_RDONLY);os.fsync(fd);os.close(fd)
  print(json.dumps({"status":"completed_saved_only_audit","output":str(target),"bytes":len(encoded),"sha256":sha(encoded),"elapsed_after_fsync_s":time.monotonic()-START,"head_arrays":648,"prediction_vectors":972,"model_calls":0}))
 signal.setitimer(signal.ITIMER_REAL,0)
if __name__=="__main__":main()
