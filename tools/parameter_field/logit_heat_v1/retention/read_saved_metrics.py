"""Aggregate saved per-row diagnostics; no model evaluation or fitting."""
from pathlib import Path
import hashlib,json,math,sys
import numpy as np

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def mean(a):return math.fsum(map(float,a))/len(a)
def main():
    root=Path(sys.argv[1]);inputs=Path(sys.argv[2]);out=Path(sys.argv[3])
    if out.exists():raise FileExistsError(out)
    report=json.loads((root/"result.json").read_text());checks=[];panels={}
    for item in json.loads((root/"ARTIFACTS.json").read_text())["files"]:
        p=root/item["file"]
        checks.append(p.stat().st_size==item["bytes"] and sha(p)==item["sha256"])
    for mode,part in report["replays"].items():
        for panel,metadata in part.items():
            file=root/metadata["per_row_file"]
            checks.append(sha(file)==metadata["per_row_file_sha256"])
            with np.load(file,allow_pickle=False) as z:a={k:z[k] for k in z.files}
            checks.append(all(np.isfinite(v).all() for v in a.values()))
            item={"rows":metadata["rows"],"actual_endpoint_dtype":metadata["arithmetic_dtype"],"saved_dtype":metadata["saved_coefficient_dtype"],
                  "mean_kl":mean(a["kl_parent_candidate"]),"minimum_kl_including_roundoff":float(a["kl_parent_candidate"].min()),
                  "argmax_changes":int(np.sum(a["parent_argmax"]!=a["candidate_argmax"]))}
            if "labels" in a:
                change=a["candidate_nll"]-a["parent_nll"]
                derivative=a["parent_expected_logit_change"]-a["label_logit_change"]
                residual=change-a["kl_parent_candidate"]-derivative
                tolerance=128*np.finfo(float).eps*max(1,float(np.max(np.abs(a["parent_nll"]))),float(np.max(np.abs(a["candidate_nll"]))))
                old=a["parent_argmax"]==a["labels"];new=a["candidate_argmax"]==a["labels"]
                item.update(mean_nll_change=mean(change),mean_direction=mean(derivative),identity_max_abs_residual=float(np.max(np.abs(residual))),
                            tolerance=tolerance,identity_passed=bool(np.max(np.abs(residual))<=tolerance),
                            wrong_to_correct=int(np.sum(~old&new)),correct_to_wrong=int(np.sum(old&~new)),
                            loss_increased_rows=int(np.sum(change>0)),loss_decreased_rows=int(np.sum(change<0)),loss_equal_rows=int(np.sum(change==0)))
                checks.extend([item["identity_passed"],np.max(np.abs(change-a["nll_change"]))<=tolerance,np.max(np.abs(derivative-a["nll_directional_derivative_at_zero"]))<=tolerance,
                               abs(item["mean_nll_change"]-metadata["mean_nll_change"])<=tolerance,
                               int(old.sum())==metadata["parent_correct"],int(new.sum())==metadata["candidate_correct"]])
                if "article_index" in a:
                    original_file=inputs/("FIT_OBSERVATIONS.npz" if panel=="old_fit" else "OBSERVED_INPUTS.npz")
                    with np.load(original_file,allow_pickle=False) as original:
                        checks.extend([np.array_equal(a["labels"],original["labels"]),np.array_equal(a["article_index"],original["article_index"])])
                    unique=np.unique(a["article_index"]);article=[mean(change[a["article_index"]==v]) for v in unique]
                    cvar=mean(sorted(article)[-len(article)//4:])
                    item["article_quarter_cvar"]=cvar
                    checks.append(abs(cvar-metadata["worst_quarter_article_cvar_nll_change"])<=tolerance)
            panels[mode+"/"+panel]=item
    value={"schema":"hepta.saved-pythia-metric-readback.v1","status":"passed" if all(checks) else "failed_preserved",
           "scope":"Independent aggregation and Bregman identity check of retained row metrics; no second full-vocabulary probability replay",
           "result_sha256":sha(root/"result.json"),"source_sha256":sha(__file__),"checks":len(checks),"passed":int(sum(checks)),
           "fits":0,"head_executions":0,"panels":panels}
    with out.open("x") as f:json.dump(value,f,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps(value));return 0 if all(checks) else 2
if __name__=="__main__":sys.exit(main())
