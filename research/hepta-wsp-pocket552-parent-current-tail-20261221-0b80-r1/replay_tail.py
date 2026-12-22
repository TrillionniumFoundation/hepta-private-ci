"""One frozen parent/current tail pass on 552 cached rows; no encoder or fit.
All executed Laya class/ACT definitions come from SHA-pinned original AST nodes.
The pre-existing parameter bytes are loaded without random constructors.
"""
from pathlib import Path
from collections import Counter, defaultdict
from fractions import Fraction
import argparse, ast, copy, gzip, hashlib, importlib.metadata, json, math, os
import contextlib, io, platform, resource, signal, struct, sys, time, traceback, types, typing
from prepare_inputs import need, sha, jb, unique, safe_read, read_ref, put, adapter

def extract(raw,names,namespace):
 tree=ast.parse(raw);nodes=[]
 for n in tree.body:
  name=getattr(n,"name",None)
  if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):name=n.targets[0].id
  if name in names:nodes.append(copy.deepcopy(n))
 need(len(nodes)==len(names),"EXACT_AST_DOMAIN")
 module=ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[]))
 exec(compile(module,"<pinned_original_definitions>","exec"),namespace)
 return sha(ast.dump(module,include_attributes=False).encode())

def image_inventory(prior=None):
 paths={str(Path(sys.executable).resolve())}
 for line in Path("/proc/self/maps").read_text().splitlines():
  a=line.split(maxsplit=5)
  if len(a)==6 and a[5].startswith("/") and ".so" in Path(a[5]).name:
   need(not a[5].endswith(" (deleted)"),"DELETED_NUMERIC_IMAGE");paths.add(str(Path(a[5]).resolve()))
 old={} if prior is None else {x["path"]:x for x in prior}
 result=[];total=0
 for s in sorted(paths):
  p=Path(s);st=p.stat();total+=st.st_size;need(st.st_size<=4*1024**3 and total<=8*1024**3,"IMAGE_HASH_READ_BUDGET")
  identity=[st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns]
  if s in old:
   need(identity==old[s]["stat_identity"],"NUMERIC_IMAGE_CHANGED");result.append(old[s]);continue
  h=hashlib.sha256()
  with p.open("rb") as f:
   for b in iter(lambda:f.read(1048576),b""):h.update(b)
  t=p.stat();need(identity==[t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns],"IMAGE_CHANGED_WHILE_HASHING")
  result.append({"path":s,"bytes":st.st_size,"sha256":h.hexdigest(),"stat_identity":identity})
 return result

def gpu_boundary(torch):
 fds=[]
 for p in Path("/proc/self/fd").iterdir():
  try:s=os.readlink(p)
  except FileNotFoundError:continue
  if s=="/dev/kfd" or s.startswith("/dev/dri/"):fds.append({"fd":p.name,"target":s})
 need(not torch.cuda.is_initialized() and not fds,"CPU_ONLY_BOUNDARY")
 return {"cuda_initialized":False,"gpu_descriptors":[],"gpu_device_enumeration":False}

class Evidence:
 def __init__(self,out,cap):
  self.out=out;self.cap=cap;self.total=0;self.records=[];self.partial=None
  self.accounting={"tail_forwards_started":0,"tail_forwards_completed":0,"original_v2_calls":0,"encoder_forwards":0,"optimizer_steps":0,
   "candidate_parameter_edits":0,"constructor_random_draws":0,"new_rows":0,"explicit_effective_weight_readouts":0,
   "original_norm_report_calls_started":0,"original_norm_report_calls_completed":0}
 def write(self,name,b,raw_bytes=None):
  self.total+=len(b);need(self.total<=self.cap,"OUTPUT_BYTE_CAP");p=self.out/name;put(p,b)
  need(p.read_bytes()==b,"OUTPUT_READBACK")
  e={"name":name,"bytes":len(b),"sha256":sha(b)}
  if raw_bytes is not None:e.update(raw_bytes=len(raw_bytes),raw_sha256=sha(raw_bytes))
  self.records.append(e);return e
 def json(self,n,x):return self.write(n,jb(x))
 def tensor(self,n,b):return self.write(n,gzip.compress(b,mtime=0),raw_bytes=b)

def execute(a,p,inputs,e):
 # Import allowed only after input/protocol/source freeze, masks and CPU controls.
 need(sys.version_info[:3]==tuple(p["runtime"]["python_version"]),"PYTHON_VERSION")
 for k,v in p["runtime"]["environment"].items():need(os.environ.get(k)==v,"RUNTIME_ENV:"+k)
 dist=importlib.metadata.distribution("torch");md=dist.read_text("METADATA").encode()
 need(sha(md)==p["runtime"]["torch_metadata_sha256"],"TORCH_DISTRIBUTION_PIN")
 affinity=sorted(os.sched_getaffinity(0));need(affinity,"CPU_AFFINITY")
 os.sched_setaffinity(0,{affinity[0]})
 import numpy as np
 import torch
 need(torch.__version__==p["runtime"]["torch_version"] and np.__version__==p["runtime"]["numpy_version"],"FRAMEWORK_VERSION")
 torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.set_default_dtype(torch.float32);torch.set_default_device("cpu")
 torch.use_deterministic_algorithms(True);torch.set_float32_matmul_precision("highest")
 need(not torch.is_autocast_enabled("cpu"),"AUTOCAST_DISABLED")
 boundary=gpu_boundary(torch);rng_before=bytes(torch.get_rng_state().tolist())
 sources={n:read_ref(a.root,rr) for n,rr in inputs["sources"].items()}
 ns={"torch":torch,"nn":torch.nn,"F":torch.nn.functional,"json":json,"hashlib":hashlib,"Any":typing.Any,"math":math}
 ast_pins={}
 ast_pins["integrity"]=extract(sources["integrity.py"],{"ContractError","canonical","digest"},ns)
 ast_pins["RowLoRA"]=extract(sources["model.py"],{"RowLoRALinear","PROFILE"},ns)
 model_tree=ast.parse(sources["model.py"]);cell=next(x for x in model_tree.body if isinstance(x,ast.ClassDef) and x.name=="TradingDecisionCell")
 norm=next(x for x in cell.body if isinstance(x,ast.FunctionDef) and x.name=="norm_report")
 exec(compile(ast.fix_missing_locations(ast.Module(body=[copy.deepcopy(norm)],type_ignores=[])),"<pinned_original_norm_report>","exec"),ns)
 ast_pins["norm_report"]=sha(ast.dump(norm,include_attributes=False).encode())
 ast_pins["MaskedAction"]=extract(sources["resident_model.py"],{"MaskedActionLinear"},ns)
 action_names={"SCHEMA","MIN_TRAIN_ROWS","MIN_EACH_LABEL","MAX_TRAIN_ROWS","ACTION_WEIGHT_CAP","MAX_ACTION_LOSS_FRACTION","MAX_TRAIN_TEMPERATURE","PAIRED_BATCH_BALANCE",
  "_check_profile","action_support_diagnostic","research_action_recommendation","v2_action_inference"}
 ast_pins["v2_action"]=extract(sources["resident_action_v2_research.py"],action_names,ns)
 storage={};exec(compile(sources["storage_and_replay.py"],"<pinned_storage_and_replay>","exec"),storage)
 guards={};exec(compile(sources["protection_guards.py"],"<pinned_protection_guards>","exec"),guards)
 def tensor(b,shape):
  t=torch.frombuffer(bytearray(b),dtype=torch.float32).clone().reshape(shape)
  need(t.device.type=="cpu" and torch.isfinite(t).all().item(),"FINITE_CPU_F32");return t
 def words(t):return storage["raw_f32"](t)
 def linear(w,b):
  obj=torch.nn.Linear.__new__(torch.nn.Linear);torch.nn.Module.__init__(obj)
  obj.in_features=w.shape[1];obj.out_features=w.shape[0]
  obj.register_buffer("weight",w.clone());obj.register_buffer("bias",b.clone());return obj.eval()
 head={}
 for n,t in inputs["head_tensors"].items():
  b=b"".join(read_ref(a.root,q) for q in t["parts"]);need(len(b)==t["bytes"] and sha(b)==t["sha256"],"HEAD_RAW_PIN");head[n]=tensor(b,t["shape"])
 base1=head["parent_scorer_1"].clone();base1[[0,1,2,3]]=head["base_scorer_1_rows"]
 base3=head["base_scorer_3_rows"].clone();baseact=head["base_act_head_2"].clone()
 parent_refs={"scorer.1":head["parent_scorer_1"],"scorer.3":head["parent_scorer_3"],"act_head.2":head["parent_act_head_2"]}
 child=unique(read_ref(a.root,inputs["child_manifest"]));profile=child["action_training_profile"];ns["_check_profile"](profile)
 tail,tail_ast=storage["compile_original_act_tail"](sources["common.py"],inputs["sources"]["common.py"]["sha256"])
 ast_pins["common_ACT_tail"]=tail_ast
 def row_wrapper(base,rows,rank,factors,prefix):
  cls=ns["RowLoRALinear"];w=cls.__new__(cls);torch.nn.Module.__init__(w)
  w.base=base;w.rows=tuple(rows);w.rank=rank;w.register_buffer("row_index",torch.tensor(rows,dtype=torch.int64),persistent=False)
  w.A=torch.nn.Parameter(factors[prefix+".A"].clone(),requires_grad=False);w.B=torch.nn.Parameter(factors[prefix+".B"].clone(),requires_grad=False)
  need(list(w.A.shape)==[rank,base.in_features] and list(w.B.shape)==[len(rows),rank],"ROW_WRAPPER_PROFILE")
  return w.eval()
 def masked(base,factors):
  cls=ns["MaskedActionLinear"];w=cls.__new__(cls);torch.nn.Module.__init__(w)
  w.base=base;w.rows=(0,1);w.register_buffer("row_index",torch.tensor([0,1]),persistent=False);w.register_buffer("col_index",torch.arange(64),persistent=False)
  w.A=torch.nn.Parameter(factors["model.act_head.2.A"].clone(),requires_grad=False)
  w.B=torch.nn.Parameter(factors["model.act_head.2.B"].clone(),requires_grad=False);return w.eval()
 act0w=read_ref(a.root,inputs["act0_tensors"]["act_head.0.weight"]);act0b=read_ref(a.root,inputs["act0_tensors"]["act_head.0.bias"])
 contexts={};weight_evidence={}
 for arm in ("parent","child"):
  raw=read_ref(a.root,inputs[arm+"_adapter"]);facts=adapter(raw);fac={n:tensor(raw[t["offset"]:t["offset"]+t["bytes"]],t["shape"]) for n,t in facts.items()}
  w1=row_wrapper(linear(base1,head["bias_scorer_1"]),[0,1,2,3],2,fac,"model.scorer.1")
  w3=row_wrapper(linear(base3,head["bias_scorer_3"]),[0],1,fac,"model.scorer.3")
  plain=linear(baseact,head["bias_act_head_2"]);act=plain if arm=="parent" else masked(plain,fac)
  context={"tensor":tensor,"adapters":{"scorer.1":w1,"scorer.3":w3,"act_head.2":act}}
  receiver=storage["bind_act_receiver"](context,act0w,act0b)
  # A norm-only accessor supplies the actual unadapted parent ACT matrix.
  nd={"scorer.1":w1,"scorer.3":w3,"act_head.2":types.SimpleNamespace(full_effective_weight=lambda b=plain:b.weight) if arm=="parent" else act}
  e.accounting["original_norm_report_calls_started"]+=1
  norm_report=ns["norm_report"](types.SimpleNamespace(adapters=nd,parent_effective=parent_refs))
  e.accounting["original_norm_report_calls_completed"]+=1
  eff={}
  for name,layer in nd.items():
   wt=layer.full_effective_weight();e.accounting["explicit_effective_weight_readouts"]+=1
   raw_eff=words(wt);eff[name]=e.tensor(arm+"/effective_"+name.replace(".","_")+".f32le.gz",raw_eff)
   eff[name]["compared_to_parent_snapshot"]=guards["logit_drift"](words(parent_refs[name]),raw_eff,wt.numel(),scale=32.0)
  contexts[arm]={"w1":w1,"w3":w3,"gelu":torch.nn.GELU(approximate="none").eval(),"receiver":receiver,"captured":{}}
  ctx=contexts[arm]
  receiver.act_head[0].register_forward_pre_hook(lambda module,args,c=ctx:c["captured"].__setitem__("act_input",words(args[0])))
  receiver.act_head[2].register_forward_pre_hook(lambda module,args,c=ctx:c["captured"].__setitem__("act2_input",words(args[0])))
  weight_evidence[arm]={"norm_report":norm_report,"effective":eff,"ACT_is_plain_frozen_base":arm=="parent"}
 need(bytes(torch.get_rng_state().tolist())==rng_before,"CONSTRUCTOR_RNG_CHANGED")
 images=image_inventory()
 numpy_config=io.StringIO()
 with contextlib.redirect_stdout(numpy_config):np.show_config()
 numeric={"schema":"wsp0b80.pocket552.numeric-profile.v1","python_executable":str(Path(sys.executable).resolve()),"python_version":sys.version,
  "torch_version":torch.__version__,"numpy_version":np.__version__,"torch_hip_build":torch.version.hip,
  "torch_config":torch.__config__.show(),"numpy_config":numpy_config.getvalue(),"affinity":sorted(os.sched_getaffinity(0)),
  "environment":p["runtime"]["environment"],"threads":torch.get_num_threads(),"interop_threads":torch.get_num_interop_threads(),
  "deterministic_algorithms":torch.are_deterministic_algorithms_enabled(),"mkldnn_enabled":torch.backends.mkldnn.enabled,
  "matmul_precision":torch.get_float32_matmul_precision(),"boundary":boundary,"numeric_images":images}
 e.json("NUMERIC_PROFILE_BEFORE_ROWS.json",numeric);e.json("CONSTRUCTION.json",{"original_AST":ast_pins,"weights":weight_evidence,
  "original_class_constructors_called":False,"constructor_RNG_state_unchanged":True,"base_Linear_forward_is_installed_original":True,
  "parent_historical_full_graph_replay_claimed":False,"parent_ACT_interpretation":"plain frozen base ACT scored only with the child's common research v2 gate"})
 outs={arm:{n:bytearray() for n in ("scorer3_input","price_logits","raw_price_probs","act_input","act2_input","action_logits")} for arm in contexts}
 rows=[];counts=e.accounting
 e.partial={"streams":outs,"rows":rows}
 def metric(pr,prob,dec,y):
  z=struct.unpack("<7f",pr);ps=struct.unpack("<7f",prob);pred=max(range(7),key=lambda k:z[k]);mx=max(z)
  ce=math.log(sum(math.exp(v-mx) for v in z))+mx-z[y];brier=sum((v-(j==y))**2 for j,v in enumerate(ps))
  signal=dec["recommendations"][0];accept=signal=="RESEARCH_ONLY_ACT_CANDIDATE";correct=pred==y
  return {"price_prediction":pred,"price_correct":correct,"price_cross_entropy_F64_from_F32_logits":ce,"price_brier_F64_from_F32_probs":brier,
   "research_signal":signal,"v2_probability":None if dec["action_correct_probs"] is None else dec["action_correct_probs"][0],
   "own_answer_cost":(0.0 if correct else 3.0) if accept else 0.5,"own_answer_correctness_used":True}
 for row in inputs["rows"]:
  rec={"ordinal":row["ordinal"],"group":row["group"],"row_id":row["row_id"],"target_class":row["target_class"],"arms":{}}
  old={n:read_ref(a.root,t) for n,t in row["tensors"].items()}
  X=tensor(old["scorer1_input"],(1,7,768));pooled=tensor(old["act_input"],(1,772))[:,:768].reshape(1,1,768)
  mask=torch.ones((1,7),dtype=torch.bool)
  for arm,ctx in contexts.items():
   counts["tail_forwards_started"]+=1;ctx["captured"].clear()
   with torch.no_grad():
    h=ctx["gelu"](ctx["w1"](X));logits=ctx["w3"](h).squeeze(-1).float().masked_fill(~mask,-1e4)
    _,acts=tail(ctx["receiver"],logits,mask,pooled);probs=torch.softmax(logits.detach(),-1)
    decision=ns["v2_action_inference"](acts,profile);counts["original_v2_calls"]+=1
   counts["tail_forwards_completed"]+=1
   now={"scorer3_input":words(h),"price_logits":words(logits),"raw_price_probs":words(probs),"action_logits":words(acts),**ctx["captured"]}
   need(set(now)==set(outs[arm]),"COMPLETE_TAIL_TRACE")
   for name,b in now.items():need(len(b)==len(old[name]),"OUTPUT_SHAPE");outs[arm][name]+=b
   rec["arms"][arm]=metric(now["price_logits"],now["raw_price_probs"],decision,row["target_class"])
   if arm=="child":
    compat={name:guards["logit_drift"](old[name],b,len(b)//4,scale=p["noop_compatibility"]["ulp_scale"]) for name,b in now.items()}
    price_gate=guards["price_argmax_stability"](old["price_logits"],now["price_logits"])
    old_dec=ns["v2_action_inference"](tensor(old["action_logits"],(1,2)),profile);counts["original_v2_calls"]+=1
    same=old_dec["recommendations"]==decision["recommendations"]
    rec["child_NOOP"]={"tensors":compat,"price":price_gate,"same_v2_recommendation":same,
     "passed":all(v["within_declared_residual"] for v in compat.values()) and price_gate["argmax_equal"] and same}
   if arm=="parent" and row["historical_parent_probs"] is not None:
    oldp=row["historical_parent_probs"];newp=struct.unpack("<7f",now["raw_price_probs"])
    rec["historical_parent_metadata_diagnostic"]={"old_label":row["historical_parent_correct"],
     "same_top1":max(range(7),key=lambda k:oldp[k])==rec["arms"][arm]["price_prediction"],
     "max_probability_abs_diff":max(abs(x-y) for x,y in zip(oldp,newp)),
     "same_correctness":row["historical_parent_correct"]==rec["arms"][arm]["price_correct"],
     "not_a_historical_GPU_bitwise_gate":True}
  rows.append(rec)
 need(counts["tail_forwards_completed"]==counts["tail_forwards_started"]==1104,"EXACT_TAIL_BUDGET")
 need(bytes(torch.get_rng_state().tolist())==rng_before,"TAIL_RNG_CHANGED")
 gpu_boundary(torch)
 for arm,streams in outs.items():
  for name,b in streams.items():e.tensor(arm+"/"+name+".f32le.gz",bytes(b))
 e.tensor("ROW_RESULTS.jsonl.gz",b"".join(jb(row) for row in rows));e.partial=None
 groups={}
 for group in ("price_train32","act_protection40","exposed_price480"):
  rr=[x for x in rows if x["group"]==group];g={"rows":len(rr),"arms":{},"child_NOOP_failed_rows":[x["ordinal"] for x in rr if not x["child_NOOP"]["passed"]]}
  for arm in contexts:
   vals=[x["arms"][arm] for x in rr];g["arms"][arm]={"price_correct":sum(v["price_correct"] for v in vals),"price_accuracy":sum(v["price_correct"] for v in vals)/len(vals),
    "mean_CE":sum(v["price_cross_entropy_F64_from_F32_logits"] for v in vals)/len(vals),"mean_Brier":sum(v["price_brier_F64_from_F32_probs"] for v in vals)/len(vals),
    "research_recommendations":dict(Counter(v["research_signal"] for v in vals)),"mean_own_answer_cost_under_common_v2_gate":sum(v["own_answer_cost"] for v in vals)/len(vals)}
  g["paired_child_correctness_wins"]=sum(x["arms"]["child"]["price_correct"] and not x["arms"]["parent"]["price_correct"] for x in rr)
  g["paired_child_correctness_losses"]=sum(x["arms"]["parent"]["price_correct"] and not x["arms"]["child"]["price_correct"] for x in rr)
  g["price_action_changes"]=sum(x["arms"]["parent"]["price_prediction"]!=x["arms"]["child"]["price_prediction"] for x in rr)
  groups[group]=g
 after={**numeric,"numeric_images":image_inventory(images),"boundary":gpu_boundary(torch),"RNG_unchanged":True}
 e.json("NUMERIC_PROFILE_AFTER_ROWS.json",after)
 for key in ("parent_manifest","child_manifest","parent_adapter","child_adapter"):read_ref(a.root,inputs[key])
 for rr in inputs["sources"].values():read_ref(a.root,rr)
 return {"status":"COMPLETE","accounting":counts,"groups":groups,"child_NOOP_all552_passed":all(x["child_NOOP"]["passed"] for x in rows),
  "historical_parent72_same_top1":sum(x.get("historical_parent_metadata_diagnostic",{}).get("same_top1",False) for x in rows[:72]),
  "scope":"same new CPU numerical epoch on fixed saved upstream inputs; all rows already exposed; no fresh/generalization/trading-promotion claim",
  "profile_id_common_research_v2":profile["profile_id"],"parent_and_child_capacity_matched":False}

def main():
 ap=argparse.ArgumentParser()
 for name in ("root","inputs","inputs-sha","protocol","protocol-sha","source-sha","out"):ap.add_argument("--"+name,required=True)
 a=ap.parse_args();a.root=Path(a.root)
 pr=safe_read(a.protocol);need(sha(pr)==a.protocol_sha,"PROTOCOL_PIN");p=unique(pr)
 need(p["status"]=="FROZEN_APPROVED_ONCE","NO_EXECUTION_RELEASE")
 need(sha(safe_read(__file__))==a.source_sha==p["source_sha256"],"REPLAY_SOURCE_PIN")
 need(sha(safe_read(Path(__file__).with_name("prepare_inputs.py")))==p["prepare_source_sha256"],"PREPARE_SOURCE_PIN")
 ib=safe_read(a.inputs);need(sha(ib)==a.inputs_sha==p["input_manifest_sha256"],"INPUT_MANIFEST_PIN");inputs=unique(ib)
 need(len(inputs["rows"])==552 and inputs["preparation_accounting"]["new_tail"]==0,"PREPARED_INPUTS")
 out=Path(a.out);out.mkdir(exist_ok=False,mode=0o700);e=Evidence(out,p["budget"]["output_bytes"])
 e.json("LAUNCH_FREEZE.json",{"protocol_sha256":sha(pr),"source_sha256":a.source_sha,"input_manifest_sha256":sha(ib),"argv":sys.argv,"utc_unix_seconds":time.time()})
 resource.setrlimit(resource.RLIMIT_CPU,(600,601))
 def alarm(s,f):raise TimeoutError("WALL_600")
 signal.signal(signal.SIGALRM,alarm);signal.alarm(600);wall=time.monotonic();cpu=time.process_time();result={"status":"FAILED"}
 try:result.update(execute(a,p,inputs,e))
 except BaseException as ex:result["error"]={"type":type(ex).__name__,"message":str(ex),"traceback":traceback.format_exc()}
 finally:
  signal.alarm(0);result["accounting"]=e.accounting
  if result["status"]!="COMPLETE" and e.partial is not None:
   for arm,streams in e.partial["streams"].items():
    for name,b in streams.items():e.tensor("FAILED_PARTIAL/"+arm+"/"+name+".f32le.gz",bytes(b))
   e.tensor("FAILED_PARTIAL/ROW_RESULTS.jsonl.gz",b"".join(jb(row) for row in e.partial["rows"]))
  result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
  e.json("RESULT.json",result);e.json("OUTPUT_MANIFEST.json",list(e.records));print(json.dumps(result,sort_keys=True))
 return 0 if result["status"]=="COMPLETE" else 1
if __name__=="__main__":raise SystemExit(main())

