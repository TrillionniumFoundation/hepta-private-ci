"""Read-only prefix evidence and recovery-contract check; zero producer calls."""
import os
for _key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
    os.environ[_key]="1"
import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import numpy as np
OLD=Path("/dev/shm/hcsn-b963-causal-population-v1")
NEW=Path("/dev/shm/hcsn-b963-causal-population-completion-v1")
OUT=Path("/dev/shm/hcsn-b963-causal-prefix-validation-v1")
checks=[]
def ck(name,ok,**details):checks.append(dict(check=name,passed=bool(ok),**details))
def read(path):return json.loads(path.read_text())
def identity(p):
 b=p.read_bytes()
 return dict(file=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def load_record(name):
 meta=read(OLD/"results_original_v1"/(name+".json"))
 with np.load(OLD/"results_original_v1"/(name+".npz"),allow_pickle=False) as z:
  arrays={key:z[key].copy() for key in z.files}
 used=[]
 def decode(v):
  if isinstance(v,dict) and set(v)=={"npz_key","shape","dtype"}:
   a=arrays[v["npz_key"]];used.append(v["npz_key"])
   ck(name+"/"+v["npz_key"],list(a.shape)==v["shape"] and a.dtype.str==v["dtype"] and a.dtype.kind!="O" and (a.dtype.kind not in "biufc" or np.isfinite(a).all()))
   return a
  if isinstance(v,dict):return {k:decode(x) for k,x in v.items()}
  if isinstance(v,list):return [decode(x) for x in v]
  return v
 answer=decode(meta);ck(name+"/coverage",len(used)==len(set(used)) and set(used)==set(arrays))
 return answer
def same(a,b):
 if isinstance(b,np.ndarray):
  return isinstance(a,np.ndarray) and a.shape==b.shape and a.dtype.str==b.dtype.str and np.ascontiguousarray(a).tobytes()==np.ascontiguousarray(b).tobytes()
 if isinstance(b,dict):return isinstance(a,dict) and set(a)==set(b) and all(same(a[k],b[k]) for k in b)
 if isinstance(b,list):return isinstance(a,list) and len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
 if isinstance(a,np.generic):a=a.item()
 return type(a)is type(b) and a==b
def main():
 OUT.mkdir(exist_ok=False);start=time.perf_counter()
 before=[identity(p) for p in sorted((OLD/"results_original_v1").iterdir()) if p.is_file()]
 summary=read(OLD/"results_original_v1/summary.json")
 failure=read(OLD/"results_original_v1/panel_failure.json")
 costs=read(OLD/"results_original_v1/call_costs.json")
 receipt=read(OLD/"execution_original_v1/receipt.json")
 ck("original_failed_run_retained",not summary["passed"] and summary["checks_total"]==26 and summary["checks_failed"]==6 and receipt["exit_code"]==1)
 ck("original_counts",summary["counts"]=={"network_forward":5,"network_reverse":2})
 ck("exact_failure",failure["exception_type"]=="ValueError" and failure["reason"]=="Artifact name must be lowercase identifiers" and "rec.save" in failure["traceback"])
 ck("no_W_FD_record",not any(p.name.lower().startswith("fd_w_") for p in (OLD/"results_original_v1").iterdir()))
 m=read(OLD/"results_original_v1/artifact_manifest_before_summary.json")
 ck("original_manifest_bound",identity(OLD/"results_original_v1/artifact_manifest_before_summary.json")["sha256"]==summary["artifact_manifest_sha256"])
 for row in m["files"]:
  v=identity(OLD/"results_original_v1"/row["file"])
  ck("original_member/"+row["file"],v["bytes"]==row["bytes"] and v["sha256"]==row["sha256"])
 spec=importlib.util.spec_from_file_location("independent_prefix_recovery",NEW/"prefix_recovery.py")
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 recovery=module.Recovery(NEW);prefix_before=recovery.verify()
 names=list(module.NAMES)
 ck("seven_original_costs",[r["name"] for r in costs["calls"]]==names and all(not r["raised"] for r in costs["calls"]))
 fixed=load_record("fixed_panel");base=load_record("base_output")
 residual=float(fixed["a"]@base["x"][-1]+fixed["s"]@base["b"][-1]-.15)
 fresh={"base":{"config":fixed["config"],"u":fixed["u"],"x0":fixed["x0"],"b0":fixed["b0"],"cell_order":None}}
 for name,feedback in (("full_adjoint",True),("omitted_feedback_adjoint",False)):
  fresh[name]={"trace_source":"base_output","xbar_T":residual*fixed["a"],"bbar_T":residual*fixed["s"],"ebar":fixed["event_weights"],"include_feedback":feedback}
 for j,h in enumerate([1e-5,5e-6]):
  for side,sign in (("plus",1),("minus",-1)):
   c=copy.deepcopy(fixed["config"])
   for i,cell in enumerate(c["cells"]):
    cell["weight_call"]+=sign*h*fixed["directions"]["channels"][i,0]
    cell["weight_risk"]+=sign*h*fixed["directions"]["channels"][i,1]
   fresh[f"fd_channels_{j}_{side}"]={"config":c,"u":fixed["u"],"x0":fixed["x0"],"b0":fixed["b0"],"cell_order":None}
 for name in names:
  oi=load_record(name+"_input");oo=load_record(name+"_output")
  ck(name+"/reconstructed_input",same(fresh[name],oi))
  value=recovery.recover(name,fresh[name])
  ck(name+"/recovered_output",same(value,oo))
 ck("each_recovered_once_in_original_order",recovery.used==names)
 controls=[]
 def reject(label,function):
  try:function()
  except module.RecoveryError as error:
   controls.append(dict(control=label,rejected=True,reason=str(error)));ck("reject/"+label,True)
  else:
   controls.append(dict(control=label,rejected=False));ck("reject/"+label,False)
 reject("duplicate",lambda:recovery.recover("base",fresh["base"]))
 reject("unknown_call",lambda:module.Recovery(NEW).recover("fd_w_0_plus",fresh["base"]))
 for control in ("array_bytes","array_dtype","scalar_type","dictionary_keys","sequence_length"):
  bad=copy.deepcopy(fresh["base"])
  if control=="array_bytes":bad["u"].view(np.uint64).flat[0]^=np.uint64(1<<63)
  elif control=="array_dtype":bad["config"]["W"]=bad["config"]["W"].astype(np.float32)
  elif control=="scalar_type":bad["config"]["cells"][0]["nodes"]=float(bad["config"]["cells"][0]["nodes"])
  elif control=="dictionary_keys":del bad["config"]["beta"]
  else:bad["config"]["cells"].append(copy.deepcopy(bad["config"]["cells"][0]))
  reject(control,lambda bad=bad:module.Recovery(NEW).recover("base",bad))
 prefix_after=recovery.verify();ck("prefix_all_files_unchanged",prefix_before==prefix_after)
 after=[identity(p) for p in sorted((OLD/"results_original_v1").iterdir()) if p.is_file()]
 ck("original_all_files_unchanged",before==after)
 source_old=ast.parse((OLD/"qualify_causal_population.py").read_text())
 source_new=ast.parse((NEW/"qualify_causal_population.py").read_text())
 funcs_old={n.name:n for n in source_old.body if isinstance(n,ast.FunctionDef)}
 funcs_new={n.name:n for n in source_new.body if isinstance(n,ast.FunctionDef)}
 for name in ("make_panel","loss","perturb","forward_call","reverse_call"):
  ck("unchanged_function/"+name,ast.dump(funcs_old[name])==ast.dump(funcs_new[name]))
 class UndoLower(ast.NodeTransformer):
  def visit_Call(self,node):
   node=self.generic_visit(node)
   if isinstance(node.func,ast.Attribute) and node.func.attr=="lower" and isinstance(node.func.value,ast.Name) and node.func.value.id=="block" and not node.args and not node.keywords:
    return node.func.value
   return node
 modified=UndoLower().visit(copy.deepcopy(funcs_new["run_panel"]))
 ck("run_panel_only_prefix_lower_fix",ast.dump(funcs_old["run_panel"])==ast.dump(modified))
 ck("no_producer_module_imports",not any(n in sys.modules for n in ["coupled_flow","population_flow","hcsn_causal_cell_core","hcsn_coupled_qualification"]))
 out=dict(schema="hcsn.causal-population.prefix-validation.v1",passed=all(r["passed"] for r in checks),checks_total=len(checks),checks_failed=sum(not r["passed"] for r in checks),checks=checks,original_run_remains_failed=True,original_summary_identity=identity(OLD/"results_original_v1/summary.json"),original_controller=receipt,original_call_costs=costs,prefix_before=prefix_before,prefix_after=prefix_after,original_before=before,original_after=after,recovery_used=recovery.used,negative_controls=controls,producer_calls=0,scientific_model_imports=0,elapsed_before_report=time.perf_counter()-start,scope="Original saved arrays and cache contract only; no producer or derivative replay. Original static review missed lowercase filename restriction and remains retained.")
 (OUT/"validation.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
 print(json.dumps({k:out[k] for k in ("passed","checks_total","checks_failed","producer_calls","original_run_remains_failed","recovery_used")}))
 return 0 if out["passed"] else 1
if __name__=="__main__":raise SystemExit(main())

