#!/usr/bin/env python3
"""Released weights through pinned components, original sampler and HIA cursor."""
import argparse,ast,hashlib,json,os,platform,resource,sys,time,traceback
from pathlib import Path
import numpy as np
import torch
from pretrained_components import load_components,feature_models,BLOBS
WEIGHT_SHA="067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
WEIGHT_BYTES=1315848919
DEPENDENCIES={"flow_cursor.py":"caa4e36fa97b647b2ecdf382a9bdf8a2d3fb473d170eed50b048bcd971154248","verify_cursor.py":"802fc432fc3ddb6cb07d28d0d33cf18a8658d8ec8c316d84ddfb6a3efaa720ab","hia_flow_budget.py":"82e7b68d5e4c67d7ad775bb310d311cd97218ebb759cef3e3bb79e63f43a3119"}
NAMES=("text_encoder_net","image_encoder_net","audio_encoder_net","prior_net","image_decoder_net","audio_decoder_net")
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  while b:=f.read(1048576): h.update(b)
 return h.hexdigest()
def tensor_sha(v):
 x=v.detach().reshape(-1); h=hashlib.sha256()
 for i in range(0,x.numel(),1048576):
  h.update(x[i:i+1048576].contiguous().view(torch.uint8).numpy().tobytes())
 return h.hexdigest()
def save(p,x): Path(p).write_text(json.dumps(x,indent=2,allow_nan=False)+"\n")
class Counter:
 def __init__(self,model):
  self.calls=0;self.linear_calls=0;self.macs=0
  self.handles=[model.register_forward_pre_hook(self.root)]
  self.handles += [m.register_forward_hook(self.linear) for m in model.modules() if isinstance(m,torch.nn.Linear)]
 def root(self,m,args): self.calls+=1
 def linear(self,m,args,out):
  self.linear_calls+=1;self.macs+=out.numel()//m.out_features*m.in_features*m.out_features
 def state(self): return dict(batch_calls=self.calls,linear_calls=self.linear_calls,linear_macs=self.macs)
def bind_models(models,cp,mapping,inventory):
 inv={r["key"]:r for r in inventory["tensors"]}; bindings=[]
 if tuple(mapping["models"])!=NAMES: raise AssertionError("Declared component map order")
 for name in NAMES:
  spec=mapping["models"][name]; d=cp
  for part in spec["container"]: d=d[part]
  prefix=spec["prefix"]; state={k[len(prefix):]:v for k,v in d.items() if isinstance(k,str) and k.startswith(prefix)}
  expected=models[name].state_dict()
  if set(state)!=set(expected): raise AssertionError("Exact checkpoint state keys: "+name)
  tensor_rows=[]
  for k,v in state.items():
   full=".".join(spec["container"]+[prefix+k])
   row=inv[full]
   if v.dtype!=torch.float32 or list(v.shape)!=list(expected[k].shape) or list(v.shape)!=row["shape"]:
    raise AssertionError("Shape/dtype binding: "+full)
   if not row["all_finite"] or tensor_sha(v)!=row["logical_bytes_sha256"]:
    raise AssertionError("Logical tensor binding: "+full)
   tensor_rows.append(dict(parameter=k,inventory_key=full,sha256=row["logical_bytes_sha256"],shape=row["shape"]))
  models[name].load_state_dict(state,strict=True,assign=True)
  models[name].eval().requires_grad_(False)
  if any(p.device.type!="cpu" or p.dtype!=torch.float32 for p in models[name].parameters()):
   raise AssertionError("Actual CPU float32 parameters required")
  bindings.append(dict(model=name,parameters=sum(p.numel() for p in models[name].parameters()),
    state_tensors=len(state),tensor_bindings=tensor_rows))
 return bindings
def check_finite(x,shape):
 if tuple(x.shape)!=tuple(shape) or not torch.isfinite(x).all(): raise AssertionError("Finite geometry")
def main(a):
 start=time.perf_counter(); out=Path(a.output); here=Path(__file__).parent
 if out.exists() and any(out.iterdir()): raise ValueError("Output must be new")
 out.mkdir(parents=True,exist_ok=True)
 report=dict(schema="muni-pretrained-feature-cursor-v1",complete=False,failures=[],
  source_sha256=sha(__file__),protocol_sha256=sha(a.protocol),key_map_sha256=sha(a.key_map),
  loader_sha256=sha(here/"pretrained_components.py"),python=platform.python_version(),
  torch=torch.__version__,numpy=np.__version__,device="cpu",dtype="float32",
  training_steps=0,synthetic_feature_inputs=True,natural_media_evaluated=False,
  checkpoint_sha256=WEIGHT_SHA,cases=[],phases={})
 arrays={}
 def guard():
  if time.perf_counter()-start>600: raise TimeoutError("600-second source bound")
 try:
  torch.set_num_threads(1);torch.set_grad_enabled(False);torch.use_deterministic_algorithms(True)
  weight=Path(a.checkpoint); invdir=Path(a.inventory); cursor_dir=Path(a.cursor_root)
  if weight.stat().st_size!=WEIGHT_BYTES or sha(weight)!=WEIGHT_SHA: raise AssertionError("Checkpoint identity")
  mapping=json.loads(Path(a.key_map).read_text())
  invsummary=json.loads((invdir/"summary.json").read_text())
  if not invsummary["complete"] or not invsummary["checkpoint_loaded"]: raise AssertionError("Complete inventory prerequisite")
  if sha(invdir/"artifact-manifest.json")!=mapping["inventory_manifest_sha256"]: raise AssertionError("Frozen inventory")
  manifest=json.loads((invdir/"artifact-manifest.json").read_text())
  for member in manifest["files"]:
   p=invdir/member["path"]
   if p.stat().st_size!=member["bytes"] or sha(p)!=member["sha256"]: raise AssertionError("Inventory member")
  inventory=json.loads((invdir/"tensor_inventory.json").read_text())
  if sha(here/"pretrained_components.py")!="d9e499a65a2c84d026efce79b1d562a6b93f446aa16a787434ca85fc93106f94": raise AssertionError("Loader identity")
  if sha(here/"upstream/base.yaml")!="6974f947c4f6f09705f8ac1edc2a62ecaf81981c06bdcabd1bb715d053c9f639": raise AssertionError("Architecture config identity")
  for name,digest in DEPENDENCIES.items():
   if sha(cursor_dir/name)!=digest: raise AssertionError("Cursor dependency identity: "+name)
  report["dependency_sha256"]=DEPENDENCIES
  space,definitions=load_components(here/"upstream");report["definition_ast_sha256"]=definitions
  tick=time.perf_counter(); cp=torch.load(weight,weights_only=True,map_location="cpu",mmap=True)
  models=feature_models(space);bindings=bind_models(models,cp,mapping,inventory)
  report["weight_bindings"]=bindings;report["phases"]["weight_binding_seconds"]=time.perf_counter()-tick
  counters={k:Counter(v) for k,v in models.items()}
  sys.path.insert(0,str(cursor_dir));sys.path.insert(0,str(cursor_dir/"vendor"))
  from verify_cursor import upstream
  from flow_cursor import FlowCursor,BudgetExhausted,tensor_digest
  from hia_flow_budget import HiaFlowBudgetGate
  original,definition2=upstream(cursor_dir/"upstream");report["sampler_ast_sha256"]=definition2
  core=ast.parse((cursor_dir/"upstream/core.py").read_text())
  selected=[n for n in core.body if isinstance(n,ast.FunctionDef) and n.name=="split_posterior_features"]
  if len(selected)!=1: raise AssertionError("Posterior splitter")
  exec(compile(ast.Module(body=selected,type_ignores=[]),str(cursor_dir/"upstream/core.py"),"exec"),original)
  g=torch.Generator().manual_seed(982001); contexts={}
  for m in ("text","image","audio"):
   raw=torch.randn(2,768,generator=g,dtype=torch.float32); encoded=models[m+"_encoder_net"](raw)
   check_finite(encoded,(2,1,1536));mean,logvar=original["split_posterior_features"](encoded,-2.)
   check_finite(mean,(2,1,768));check_finite(logvar,(2,1,768))
   arrays[m+"__input"]=raw.numpy();arrays[m+"__mean"]=mean.numpy();arrays[m+"__logvar"]=logvar.numpy()
   contexts[m]=mean
  pos=original["make_sequence_grid_pos"](1,torch.device("cpu")); y=torch.zeros(2,dtype=torch.long); null=torch.ones_like(y)
  prior_raw=torch.randn(2,1,768,generator=torch.Generator().manual_seed(982002))
  prior_time=torch.tensor([.25,.75]); prior=models["prior_net"](prior_raw,pos,prior_time,y,None)
  check_finite(prior,(2,1,768));arrays["prior_input"]=prior_raw.numpy();arrays["prior_time"]=prior_time.numpy();arrays["prior_velocity"]=prior.numpy()
  audio=models["audio_decoder_net"](contexts["image"]);check_finite(audio,(2,768));arrays["audio_from_image_mean"]=audio.numpy()
  initial=torch.randn(2,1,768,generator=torch.Generator().manual_seed(982003));arrays["initial_noise"]=initial.numpy()
  gate=HiaFlowBudgetGate(a.hia_image);model=models["image_decoder_net"];meter=counters["image_decoder_net"]
  guard();tick=time.perf_counter()
  total_reference=total_cursor=restores=0
  for case_id,(kind,method,steps) in enumerate((("text","euler",25),("image","euler",25),("audio","euler",25),("image","heun",7))):
   context=contexts[kind]
   decoder=original["FlowDecoderAdapter"](model,0,noise_scale=1.,sampler_steps=steps,
       sampler_method=method,sampler_schedule="linear",sampler_cfg_scale=4.,pred_type="v",layout="feature")
   sampler=original["FlowSampler"](decoder.scheduler,steps=steps,cfg_scale=4.,
       cfg_rescale_phi=0.,denom_eps=.05,method=method,schedule="linear")
   expected=2*(steps if method=="euler" else 2*steps-1)
   before_ref=meter.calls
   reference=decoder.sample(context,init_noise=initial).unsqueeze(1)
   ref_nfe=meter.calls-before_ref
   check_finite(reference,(2,1,768))
   identity=dict(model_id=WEIGHT_SHA+":image_decoder_net",context_id="synthetic_"+kind+"_posterior_mean_seed982001")
   cursor=FlowCursor(sampler,model,initial,pos,y,null,context,**identity)
   snapshots=[]; trajectory=[initial.numpy().copy()];before_cursor=meter.calls
   for step in range(steps):
    old=cursor.value();old_index=cursor.index;old_spent=cursor.nfe;old_calls=meter.calls
    try: gate.advance(cursor,cursor.nfe+cursor.next_nfe()-1)
    except BudgetExhausted: pass
    else: raise AssertionError("Underfunded HIA step was admitted")
    if meter.calls!=old_calls or cursor.index!=old_index or cursor.nfe!=old_spent or not torch.equal(old,cursor.value()):
     raise AssertionError("Rejected budget changed neural execution/state")
    gate.advance(cursor,expected);trajectory.append(cursor.value().numpy().copy())
    if cursor.index in (1,12 if steps==25 else 3):
     state=cursor.snapshot()
     snapshots.append({k:v for k,v in state.items() if k not in ("initial_latent","latent","grid")})
     arrays[f"case{case_id}__snapshot{cursor.index}__latent"]=state["latent"].numpy()
     arrays[f"case{case_id}__snapshot{cursor.index}__grid"]=state["grid"].numpy()
     cursor=FlowCursor.restore(state,sampler,model,pos,y,null,context,**identity);restores+=1
    guard()
   cursor_nfe=meter.calls-before_cursor
   if ref_nfe!=expected or cursor_nfe!=expected or cursor.nfe!=expected: raise AssertionError("Executed NFE")
   equal=torch.equal(reference,cursor.value())
   error=float((reference-cursor.value()).abs().max())
   report["cases"].append(dict(id=case_id,context=kind,method=method,steps=steps,expected_nfe=expected,
     reference_nfe=ref_nfe,cursor_nfe=cursor_nfe,exact_equal=equal,max_abs_error=error,
     final_sha256=tensor_digest(reference),snapshots=snapshots,ledger=cursor.ledger))
   arrays[f"case{case_id}__reference"]=reference.numpy()
   arrays[f"case{case_id}__cursor"]=cursor.value().numpy()
   arrays[f"case{case_id}__trajectory"]=np.stack(trajectory)
   if not equal: raise AssertionError("Released-weight upstream/cursor equality")
   total_reference+=ref_nfe;total_cursor+=cursor_nfe
  report["phases"]["image_flow_comparisons_seconds"]=time.perf_counter()-tick
  if (total_reference,total_cursor,restores,gate.native_calls)!=(176,176,8,164):
   raise AssertionError("Complete declared execution coverage")
  report["hia_decisions"]=gate.decisions
  if sum(r["admitted"] for r in gate.decisions)!=82: raise AssertionError("Exact native admission count")
  for row in bindings:
   model=models[row["model"]];state=model.state_dict()
   for bound in row["tensor_bindings"]:
    if tensor_sha(state[bound["parameter"]])!=bound["sha256"]: raise AssertionError("Weight changed during forward")
  report.update(weights_unchanged=True,reference_nfe=total_reference,cursor_nfe=total_cursor,
      combined_batch_nfe=total_reference+total_cursor,combined_sample_nfe=2*(total_reference+total_cursor),
      snapshot_restores=restores,native_calls=gate.native_calls,
      selected_parameters=sum(r["parameters"] for r in bindings),
      selected_state_tensors=sum(r["state_tensors"] for r in bindings),
      executed_component_ledger={k:v.state() for k,v in counters.items()})
  guard();report["complete"]=True
 except Exception:
  report["failures"].append(traceback.format_exc())
 np.savez_compressed(out/"arrays.npz",**arrays)
 report["seconds"]=time.perf_counter()-start
 usage=resource.getrusage(resource.RUSAGE_SELF)
 report.update(process_cpu_seconds=usage.ru_utime+usage.ru_stime,peak_rss_bytes=usage.ru_maxrss*1024)
 save(out/"analysis.json",report)
 summary={k:v for k,v in report.items() if k not in ("weight_bindings","hia_decisions","cases")}
 summary["cases"]=[{k:v for k,v in row.items() if k not in ("snapshots","ledger")} for row in report["cases"]]
 save(out/"summary.json",summary)
 files=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(out.iterdir()) if p.is_file()]
 save(out/"artifact-manifest.json",dict(schema="muni-pretrained-feature-cursor-manifest-v1",complete=report["complete"],weights_bundled=False,files=files))
 print(json.dumps(summary),flush=True)
 return 0 if report["complete"] else 4
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for name in ("checkpoint","inventory","key-map","cursor-root","hia-image","protocol","output"):
  p.add_argument("--"+name,required=True)
 raise SystemExit(main(p.parse_args()))
