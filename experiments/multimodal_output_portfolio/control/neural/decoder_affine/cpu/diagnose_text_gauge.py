#!/usr/bin/env python3
"""Read-only softmax-gauge decomposition of the completed text affine fits."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
RESULT_SHA="2db56dca277e6a34aaa85c0d107d25c69fbb5136d261ee04f6b33c640026a22a"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def gauge(a):
    shape=a.shape
    tokens=a.reshape(*shape[:-1],4,8)
    return np.broadcast_to(tokens.mean(-1,keepdims=True),tokens.shape).reshape(shape)
def main(args):
    folder=Path(args.result_directory)
    if sha(folder/"result.json")!=RESULT_SHA: raise AssertionError("bound completed result")
    report=json.loads((folder/"result.json").read_text()); rows=[]
    for run in report["runs"]:
        info=run["repair_evidence"]; path=folder/info["file"]
        if sha(path)!=info["sha256"]: raise AssertionError("bound fit evidence")
        with np.load(path,allow_pickle=False) as z:
            p="head_0__"
            residual=z[p+"mean_t"]-z[p+"mean_x"]@z[p+"old_weight"].astype("float64").T-z[p+"old_bias"]
            delta,rhs=z[p+"delta_weight"],z[p+"rhs"]
            r0,d0,h0=gauge(residual),gauge(delta),gauge(rhs)
            gauge_bias=float(np.square(r0).sum()); gauge_weight=float(np.sum(d0*h0))
            contrast_bias=float(np.square(residual-r0).sum())
            contrast_weight=float(np.sum((delta-d0)*(rhs-h0)))
            original=run["fits"][0]["objectives"]["original"]["objective"]
            solved=run["fits"][0]["objectives"]["solved_float64"]["objective"]
            total=original-solved
            error=abs(total-gauge_bias-gauge_weight-contrast_bias-contrast_weight)
            if error>1e-8: raise AssertionError("orthogonal objective decomposition")
            row={k:run[k] for k in ("seed","mode","arm")}
            row.update(total_objective_gain=total,gauge_bias_gain=gauge_bias,gauge_weight_gain=gauge_weight,
                contrast_bias_gain=contrast_bias,contrast_weight_gain=contrast_weight,
                gauge_fraction=(gauge_bias+gauge_weight)/total,decomposition_error=error,
                gauge_mean_residual_per_token=r0.reshape(4,8)[:,0].tolist())
            rows.append(row)
    fields=("total_objective_gain","gauge_bias_gain","gauge_weight_gain","contrast_bias_gain",
            "contrast_weight_gain","gauge_fraction","decomposition_error")
    summary={k:{"mean":float(np.mean([r[k] for r in rows])),"min":float(np.min([r[k] for r in rows])),
                "max":float(np.max([r[k] for r in rows]))} for k in fields}
    out={"source_sha256":sha(__file__),"result_sha256":RESULT_SHA,"rows":rows,"summary":summary,
        "meaning":[
            "The gauge projector averages each token's eight logits. Its output is a common shift, which leaves real-arithmetic softmax, CE and template CE ranking unchanged.",
            "With a shared feature Gram and isotropic output-separable residual ridge, gauge and contrast subspaces solve independently.",
            "Removing or centering only the gauge cannot improve real-arithmetic softmax predictions; it only changes irrelevant logit coordinates and objective accounting.",
            "The measured shares concern the transformed-target penalized training objective, not attribution of actual heldout NDU changes.",
            "This is a read-only analysis: no lambda, data, weights, protocol, predictor or deployment decision changed. It is not an all-floating-point invariance certificate."]}
    path=Path(args.output)
    if path.exists(): raise ValueError("output exists")
    path.write_text(json.dumps(out,indent=2,allow_nan=False)+chr(10))
    print(json.dumps({"path":str(path),"bytes":path.stat().st_size,"sha256":sha(path),"summary":summary}))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("result-directory","output"): p.add_argument("--"+name,required=True)
    main(p.parse_args())
