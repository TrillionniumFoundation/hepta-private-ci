"""Independently reconstruct collected arrays; never dispatch remote jobs."""
import hashlib
import json
from pathlib import Path
import platform
import numpy as np

ROOT=Path(__file__).resolve().parent
def read_json(name):
    return json.loads((ROOT/name).read_text())
def sha(data):
    return hashlib.sha256(data).hexdigest()
def array_sha(a):
    return sha(np.ascontiguousarray(a).tobytes(order="C"))
def relative(a,b):
    return float(np.linalg.norm(a-b)/max(np.linalg.norm(b),np.finfo(float).tiny))
def residual(x,s,alpha,b):
    return float(np.linalg.norm(x.T@(x@b-s)+alpha*b)/np.linalg.norm(x.T@s))
def objective(x,s,alpha,b):
    e=x@b-s
    return float((np.sum(e*e)+alpha*np.sum(b*b))/2)

def main():
    manifest=read_json("ARTIFACT_MANIFEST.json")
    for name,spec in manifest["files"].items():
        data=(ROOT/name).read_bytes()
        if len(data)!=spec["bytes"] or sha(data)!=spec["sha256"]:
            raise ValueError("Original artifact byte mismatch: "+name)
    c=read_json("canonical_problem.json")
    with np.load(ROOT/"fresh_training.npz",allow_pickle=False) as z:
        h=np.asarray(z["hidden"],dtype=np.float64)
        neg=np.asarray(z["negative_hidden"],dtype=np.float64)
        labels=z["labels"].copy()
        gaps=z["gaps"].copy()
    if c["rank"]!=0:
        raise ValueError("This independent verifier is scoped to rank zero")
    x=np.concatenate((h,neg),axis=0)
    classes=np.unique(labels)
    s=np.zeros((x.shape[0],classes.size),dtype=np.float64)
    s[np.arange(h.shape[0]),np.searchsorted(classes,labels)]=gaps
    for key,a in (("x",x),("s",s),("classes",classes)):
        if array_sha(a)!=c[key]["sha256"] or list(a.shape)!=c[key]["shape"]:
            raise ValueError("Independent problem differs: "+key)
    alpha=float.fromhex(c["alpha_hex"])
    if alpha.hex()!="0x1.86ceaccdf2c5cp+7" or alpha!=c["alpha"]:
        raise ValueError("Canonical alpha identity mismatch")
    names=("gram_left.npy","gram_right.npy","dual.npy","weights_left.npy",
           "weights_right.npy","weights_distributed.npy","weights_central.npy")
    a={name:np.load(ROOT/name,allow_pickle=False) for name in names}
    if not all(np.isfinite(v).all() for v in a.values()):
        raise ValueError("Nonfinite collected array")
    bl=a["weights_left.npy"];br=a["weights_right.npy"]
    b=a["weights_distributed.npy"];bc=a["weights_central.npy"];dual=a["dual.npy"]
    if not np.array_equal(np.vstack((bl,br)),b):
        raise ValueError("Published full matrix is not actual shard concatenation")
    gleft=x[:,:256]@x[:,:256].T
    gright=x[:,256:]@x[:,256:].T
    system=a["gram_left.npy"]+a["gram_right.npy"]+alpha*np.eye(x.shape[0])
    dual_res=float(np.linalg.norm(system@dual-s)/np.linalg.norm(s))
    # Independent primal 512x512 solve, versus remote dual 268x268 Cholesky.
    reference=np.linalg.solve(x.T@x+alpha*np.eye(x.shape[1]),x.T@s)
    dres=residual(x,s,alpha,b);cres=residual(x,s,alpha,bc);rres=residual(x,s,alpha,reference)
    dobj=objective(x,s,alpha,b);cobj=objective(x,s,alpha,bc);robj=objective(x,s,alpha,reference)
    parameter_error=relative(b,reference)
    d32=b.astype(np.float32);c32=bc.astype(np.float32)
    different=np.argwhere(d32.view(np.uint32)!=c32.view(np.uint32))
    fence=read_json("fence_result.json")["result"]
    if fence["historical_execution_outcome"]!="unknown" or fence["future_original_launch_fenced"] is not True:
        raise ValueError("Original unknown/fence semantics changed")
    result={
      "schema":1,
      "scope":"Local independent reconstruction of original remote arrays; no task dispatched or rerun",
      "runtime":{"python":platform.python_version(),"numpy":np.__version__,"machine":platform.machine()},
      "manifest_original_file_count_verified":len(manifest["files"]),
      "x_s_classes_reconstructed_byte_identically":True,
      "actual_shards_concatenate_byte_identically":True,
      "canonical_alpha_hex":alpha.hex(),
      "local_recomputed_alpha_hex":float(0.001*np.sum(x*x)/len(x)).hex(),
      "gram_left_relative_reconstruction_difference":relative(a["gram_left.npy"],gleft),
      "gram_right_relative_reconstruction_difference":relative(a["gram_right.npy"],gright),
      "dual_relative_residual":dual_res,
      "left_relative_reconstruction_difference":relative(bl,x[:,:256].T@dual),
      "right_relative_reconstruction_difference":relative(br,x[:,256:].T@dual),
      "distributed_primal_residual":dres,"central_primal_residual":cres,
      "independent_primal_reference_residual":rres,
      "distributed_objective":dobj,"central_objective":cobj,"independent_primal_objective":robj,
      "distributed_vs_independent_primal_relative_parameter_difference":parameter_error,
      "central_vs_independent_primal_relative_parameter_difference":relative(bc,reference),
      "fp32_different_words":int(len(different)),
      "fp32_different_word_details":[{"feature":int(i),"class_column":int(k),"token_id":int(classes[k]),
          "distributed":float(d32[i,k]),"central":float(c32[i,k]),
          "distributed_bits":int(d32.view(np.uint32)[i,k]),"central_bits":int(c32.view(np.uint32)[i,k])}
          for i,k in different],
      "qualification_thresholds_from_original_protocol":{"fp64_true_primal_residual":1e-8,
          "relative_objective_difference":1e-8,"relative_parameter_difference":1e-6},
      "qualification_reconstructed":bool(dres<=1e-8 and cres<=1e-8 and rres<=1e-8 and
          abs(dobj-robj)/max(abs(robj),np.finfo(float).tiny)<=1e-8 and parameter_error<=1e-6),
      "numerical_not_interval_certificate":True,"original_launch_history_closed":False,
    }
    (ROOT/"independent_verification.json").write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:result[k] for k in ("qualification_reconstructed","distributed_primal_residual",
       "independent_primal_reference_residual","distributed_vs_independent_primal_relative_parameter_difference",
       "fp32_different_words","original_launch_history_closed")},sort_keys=True))
    if not result["qualification_reconstructed"]:
        raise SystemExit(1)

if __name__=="__main__":
    main()

