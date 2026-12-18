from pathlib import Path
import hashlib,json,math
import numpy as np
root=Path("/hepta-audit-recovery/eligibility-study/cloud/originals/source")
plan=json.loads((root/"PLAN.json").read_text())
source=json.loads((root/"PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
artifact=json.loads((root/"results/ARTIFACT_MANIFEST.json").read_text())
for name,m in source["files"].items():
 b=(root/name).read_bytes(); assert len(b)==m["bytes"] and hashlib.sha256(b).hexdigest()==m["sha256"],name
for name,m in artifact.items():
 b=(root/"results"/name).read_bytes(); assert len(b)==m["bytes"] and hashlib.sha256(b).hexdigest()==m["sha256"],name
report=json.loads((root/"results/report.json").read_text())
tol=plan["tolerances"];cases=[];arrays=0;coords=0;max_exact=0.;max_fd=0.
for c in report["cases"]:
 base=root/"results"/c["id"]
 meta=json.loads((base/"parameters.json").read_text())
 with np.load(base/"parameters.npz",allow_pickle=False) as z:
  assert set(z.files)==set(meta)
  for name,m in meta.items():
   a=z[name];assert list(a.shape)==m["shape"] and str(a.dtype)==m["dtype"] and hashlib.sha256(a.tobytes(order="C")).hexdigest()==m["raw_sha256"];arrays+=1
 with np.load(base/"gradients.npz",allow_pickle=False) as z:
  b=z["bptt"];e=z["exact"];fd=z["finite_difference"]
  assert b.shape==e.shape==(c["parameter_count"],)
  assert fd.shape==(3,len(b))
  assert np.all(np.isfinite(b)) and np.all(np.isfinite(e)) and np.all(np.isfinite(fd))
  assert np.all(np.abs(b-e)<=tol["analytic_vs_bptt_atol"]+tol["analytic_vs_bptt_rtol"]*np.abs(b))
  assert np.all(np.abs(fd-b)<=tol["finite_difference_atol"]+tol["finite_difference_rtol"]*np.abs(b)[None,:])
  enc=np.array(c["encoder_columns"],dtype=int)
  err=float(np.linalg.norm(z["local"][enc]-b[enc])/np.linalg.norm(b[enc])) if np.linalg.norm(b[enc]) else 0.
  max_exact=max(max_exact,float(np.max(np.abs(b-e))))
  max_fd=max(max_fd,float(np.max(np.abs(fd-b))))
  row={"case":c["id"],"parameters":len(b),"local_encoder_relative_l2":err,"exact_pass":True,"all_three_fd_grids_pass":True}
  if "compressed" in z.files:
   assert np.all(np.abs(z["compressed"]-b)<=tol["analytic_vs_bptt_atol"]+tol["analytic_vs_bptt_rtol"]*np.abs(b))
   row["compressed_pass"]=True
  if c["id"]=="gru_cross_two_step":
   idx=c["coordinates"].index(["bn",[0]])
   assert float(b[idx])==-.25 and float(z["local"][idx])==0.
   row["bn0_true"]=-.25;row["bn0_local"]=0.
  coords+=len(b);cases.append(row)
with np.load(root/"results/scalar-geometry.npz",allow_pickle=False) as z:
 G=z["gradient_matrix"];gram=G.T@G
 assert np.array_equal(gram,np.eye(2)*9/16)
 sv=np.linalg.svd(G,compute_uv=False)
 assert np.array_equal(sv,np.array([.75,.75]))
 residual=float(sv[1]/np.linalg.norm(sv))
 assert abs(residual-1/math.sqrt(2))<1e-15
out={"schema":"hepta.eligibility.root-independent-static-review.v1","source_files_verified":len(source["files"]),"artifact_files_verified":len(artifact),"raw_parameter_arrays_verified":arrays,"coordinates":coords,"finite_difference_estimates":coords*3,"max_abs_exact_vs_original_bptt":max_exact,"max_abs_all_fd_vs_original_bptt":max_fd,"rank_one_relative_residual":residual,"cases":cases,"model_imports":0,"model_forward_calls":0,"optimizer_steps":0,"scope":"read archived bytes, hashes and arrays; independent numerical recomputation of declared metrics, not a new model campaign"}
dest=Path("/hepta-audit-recovery/eligibility-study/ROOT_REVIEW.json")
dest.write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({k:v for k,v in out.items() if k!="cases"}))

