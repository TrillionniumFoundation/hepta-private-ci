#!/usr/bin/env python3
"""Read-only spectrum and penalized-training-objective decomposition; no lambda selection."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
RESULT_SHA="2db56dca277e6a34aaa85c0d107d25c69fbb5136d261ee04f6b33c640026a22a"
AUDIT_SHA="91ce5d08ba4a45e60c1e1e472e0777bfb514b266054214569eda6297fa2a0a82"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main(args):
    root=Path(args.result_directory)
    if sha(root/"result.json")!=RESULT_SHA or sha(args.audit)!=AUDIT_SHA: raise AssertionError("bound evidence")
    result=json.loads((root/"result.json").read_text()); rows=[]
    for run in result["runs"]:
        f=root/run["repair_evidence"]["file"]
        if sha(f)!=run["repair_evidence"]["sha256"]: raise AssertionError("fit archive")
        with np.load(f,allow_pickle=False) as z:
            for m,s in enumerate(run["fits"]):
                p=f"head_{m}__"
                if s["lambda"]!=.001: raise AssertionError("fixed lambda")
                cov=z[p+"centered_xx"]; eigen=np.linalg.eigvalsh(cov)
                old_w=z[p+"old_weight"].astype("float64").T
                old_b=z[p+"old_bias"].astype("float64")
                intercept_gain=float(np.square(z[p+"mean_t"]-z[p+"mean_x"]@old_w-old_b).sum())
                weight_gain=float(np.sum(z[p+"delta_weight"]*z[p+"rhs"]))
                total=s["objectives"]["original"]["objective"]-s["objectives"]["solved_float64"]["objective"]
                error=abs(total-intercept_gain-weight_gain)
                if error>1e-8: raise AssertionError("exact quadratic improvement decomposition")
                row={k:run[k] for k in ("seed","mode","arm")}
                row.update(head=m,eigenvalues=eigen.tolist(),eigenvalues_over_lambda=(eigen/.001).tolist(),
                    covariance_trace=float(np.trace(cov)),lambda_value=.001,
                    effective_df_without_intercept=float(np.sum(eigen/(eigen+.001))),
                    eigenvalues_at_least_lambda=int((eigen>=.001).sum()),
                    regularized_condition_number=float((eigen[-1]+.001)/(eigen[0]+.001)),
                    optimal_intercept_gain=intercept_gain,conditional_weight_ridge_gain=weight_gain,
                    total_objective_gain=total,intercept_fraction=intercept_gain/total,
                    decomposition_error=error)
                rows.append(row)
    fields=("covariance_trace","effective_df_without_intercept","eigenvalues_at_least_lambda",
            "regularized_condition_number","optimal_intercept_gain","conditional_weight_ridge_gain",
            "total_objective_gain","intercept_fraction","decomposition_error")
    def summary(items):
        return {k:{"mean":float(np.mean([r[k] for r in items])),
                   "min":float(np.min([r[k] for r in items])),
                   "max":float(np.max([r[k] for r in items]))} for k in fields}
    answer={"source_sha256":sha(__file__),"result_sha256":RESULT_SHA,"audit_sha256":AUDIT_SHA,
        "all48":summary(rows),"by_head":{str(m):summary([r for r in rows if r["head"]==m]) for m in range(4)},
        "rows":rows,"scope":[
            "No training, lambda grid, new predictor, heldout selection, or modification of existing evidence.",
            "Centered ridge effective df=sum eigen/(eigen+lambda); the unpenalized intercept adds one.",
            "Prior W0 fixed: old-to-new penalized objective gain = squared mean residual at W0,b0 + inner_product(deltaW,rhs).",
            "The first term is optimal bias-only improvement at W0; it is not an evaluated heldout inference baseline.",
            "Training-objective gain shares do not attribute heldout NDU or semantic gains.",
            "Low df can reflect feature scale and regularization; it does not prove latent information is absent.",
            "All raw eigenvalues, including any small negative roundoff values, are retained; no clipping.",
            "86016 path-request rows are not independent statistical observations."]}
    out=Path(args.output)
    if out.exists(): raise ValueError("output already exists")
    out.write_text(json.dumps(answer,indent=2,allow_nan=False)+chr(10))
    print(json.dumps({"path":str(out),"bytes":out.stat().st_size,"sha256":sha(out),"all48":answer["all48"],"by_head":answer["by_head"]}))
if __name__=="__main__":
    a=argparse.ArgumentParser()
    for name in ("result-directory","audit","output"): a.add_argument("--"+name,required=True)
    main(a.parse_args())
