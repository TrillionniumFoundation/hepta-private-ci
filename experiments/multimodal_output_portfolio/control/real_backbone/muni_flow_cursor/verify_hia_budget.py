#!/usr/bin/env python3
"""Actual native HIA admission followed by the pinned upstream flow step."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import time
import traceback
import numpy as np
import torch
from flow_cursor import BudgetExhausted, CursorInvalid
from hia_flow_budget import HiaFlowBudgetGate, IMAGE_SHA, MAX_U64
from verify_cursor import upstream, build, raises

ANALYSIS_SHA="ac41feeace99674daaba99af1021d0ee25f7daecb4032b39bce62587d3a4eaec"
ARRAY_SHA="4c66b861a271b5d58048bca0efedb2f9222c51eef19655a0ab598732a5ec28ce"
CURSOR_SHA="caa4e36fa97b647b2ecdf382a9bdf8a2d3fb473d170eed50b048bcd971154248"
FIXTURE_SHA="802fc432fc3ddb6cb07d28d0d33cf18a8658d8ec8c316d84ddfb6a3efaa720ab"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x): Path(p).write_text(json.dumps(x,indent=2,allow_nan=False)+"\n")
def main(a):
 started=time.perf_counter(); root=Path(__file__).parent; out=Path(a.output)
 if out.exists() and any(out.iterdir()): raise ValueError("Output must be new")
 out.mkdir(parents=True,exist_ok=True)
 report=dict(schema="hia-muni-nfe-live-admission-v1",complete=False,rows=[],
   image_sha256=IMAGE_SHA,source_sha256=sha(__file__),wrapper_sha256=sha(root/"hia_flow_budget.py"),
   protocol_sha256=sha(a.protocol),cursor_sha256=sha(root/"flow_cursor.py"),
   fixture_sha256=sha(root/"verify_cursor.py"),training_steps=0,checkpoint_loaded=False,
   original_analysis_sha256=sha(Path(a.prior_results)/"analysis.json"),
   original_arrays_sha256=sha(Path(a.prior_results)/"trajectories.npz"),
   new_hia_compilation=False,existing_hia_native_execution=True)
 try:
  if report["original_analysis_sha256"]!=ANALYSIS_SHA or report["original_arrays_sha256"]!=ARRAY_SHA or report["cursor_sha256"]!=CURSOR_SHA or report["fixture_sha256"]!=FIXTURE_SHA:
   raise AssertionError("source/input identity")
  torch.set_num_threads(1); torch.set_grad_enabled(False); torch.use_deterministic_algorithms(True)
  space,_=upstream(Path(a.upstream))
  original=json.loads((Path(a.prior_results)/"analysis.json").read_text())
  if not original["complete"] or len(original["cases"])!=384: raise AssertionError("prior completeness")
  with np.load(Path(a.prior_results)/"trajectories.npz",allow_pickle=False) as f:
   target=f["upstream_final"]
  gate=HiaFlowBudgetGate(a.image); native_total=accepted=rejected=denoiser_total=0
  final_arrays=[]; original_ids=[]; decision_arrays=[]
  for dtype_name,method,cfg,steps in itertools.product(("float32","float64"),("euler","heun"),(1.,4.),(1,7)):
   dtype=getattr(torch,dtype_name)
   hits=[r for r in original["cases"] if (r["dtype"],r["pred"],r["method"],r["cfg"],r["noise_scale"],r["cfg_rescale_phi"],r["steps"],r["schedule"])==(dtype_name,"v",method,cfg,1.,0.,steps,"linear")]
   if len(hits)!=1: raise AssertionError("exact prior case binding")
   old=hits[0]; expected=old["reference_nfe"]
   model,decoder,cursor,ia,ra,kw=build(space,dtype,steps=steps,method=method,cfg=cfg)
   start_decision=len(gate.decisions)
   while not cursor.done:
    cost=cursor.next_nfe(); before=cursor.value(); calls=model.calls; index=cursor.index; spent=cursor.nfe
    raises(BudgetExhausted,lambda:gate.advance(cursor,spent+cost-1))
    if gate.decisions[-1]["admitted"]!=0 or model.calls!=calls or cursor.index!=index or cursor.nfe!=spent or not torch.equal(cursor.value(),before):
     raise AssertionError("native rejection executed or changed accepted state")
    rejected+=1
    gate.advance(cursor,expected)
    if gate.decisions[-1]["admitted"]!=1 or model.calls-calls!=cost or cursor.index!=index+1:
     raise AssertionError("native acceptance not bound to exact live step")
    accepted+=1
   final=cursor.value().double().numpy()
   if not np.array_equal(final,target[old["id"]]) or cursor.nfe!=expected or model.calls!=expected:
    raise AssertionError("prior upstream final or exact NFE")
   n0=gate.native_calls
   raises(CursorInvalid,lambda:gate.advance(cursor,expected))
   if gate.native_calls!=n0: raise AssertionError("terminal native dispatch")
   report["rows"].append(dict(original_case_id=old["id"],dtype=dtype_name,method=method,
     cfg=cfg,steps=steps,nfe=cursor.nfe,exact_upstream_final=True,
     decisions=gate.decisions[start_decision:]))
   final_arrays.append(final); original_ids.append(old["id"]); denoiser_total+=cursor.nfe
   if time.perf_counter()-started>60: raise TimeoutError("declared source bound")
  model,decoder,cursor,ia,ra,kw=build(space,torch.float64)
  n0=gate.native_calls
  for invalid in (True,False,-1,MAX_U64+1,1.5):
   raises(ValueError,lambda value=invalid:gate.advance(cursor,value))
  if gate.native_calls!=n0 or model.calls: raise AssertionError("invalid integer native dispatch")
  if (len(report["rows"]),accepted,rejected,gate.native_calls,denoiser_total)!=(16,64,64,128,132):
   raise AssertionError("complete declared matrix and native call counts")
  np.savez_compressed(out/"final_arrays.npz",final=np.stack(final_arrays),original_case_id=np.asarray(original_ids))
  report.update(complete=True,cases=16,accepted=accepted,rejected=rejected,native_calls=gate.native_calls,
    denoiser_nfe=denoiser_total,sample_nfe=2*denoiser_total,invalid_integer_cases=5,
    maximum_final_error=0.,seconds=time.perf_counter()-started,torch=torch.__version__,numpy=np.__version__,
    scope="Existing native HIA NFE guard connected to deterministic fixture flow, no pretrained media or speedup claim")
  save(out/"analysis.json",report)
  summary={k:v for k,v in report.items() if k!="rows"}
  summary["analysis_sha256"]=sha(out/"analysis.json"); save(out/"summary.json",summary)
  save(out/"artifact-manifest.json",dict(schema="hia-muni-admission-artifacts-v1",
    files=[dict(path=n,bytes=(out/n).stat().st_size,sha256=sha(out/n))
      for n in ("analysis.json","summary.json","final_arrays.npz")]))
  print(json.dumps({k:summary[k] for k in ("complete","cases","native_calls","denoiser_nfe","maximum_final_error","seconds")}))
 except Exception:
  report["failure"]=traceback.format_exc(); report["seconds"]=time.perf_counter()-started
  save(out/"analysis.json",report); raise
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for name in ("image","upstream","prior-results","protocol","output"): p.add_argument("--"+name,required=True)
 main(p.parse_args())
