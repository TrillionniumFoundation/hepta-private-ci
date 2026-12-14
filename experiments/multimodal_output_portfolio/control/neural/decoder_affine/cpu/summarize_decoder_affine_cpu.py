#!/usr/bin/env python3
"""Descriptive paired summary of all predeclared decoder-affine CPU endpoints."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

RESULT_SHA="2db56dca277e6a34aaa85c0d107d25c69fbb5136d261ee04f6b33c640026a22a"
CONTRASTS=("stop","same_old_fixed","independently_selected_fixed")


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def aggregate(rows):
    gaps=("mean_utility_difference","mean_net_difference","all4correct_difference","all4agree_difference")
    result={"model_rows":len(rows)}
    for metric in gaps:
        values=np.asarray([r[metric] for r in rows])
        result[metric]={"mean":float(values.mean()),"min":float(values.min()),"max":float(values.max()),
                        "positive_model_rows":int((values>0).sum()),"negative_model_rows":int((values<0).sum())}
    for endpoint in ("original","repaired"):
        result[endpoint]={}
        for metric in ("utility","net","dense_macs","all4correct","all4agree","losses","modality_factor_accuracy"):
            values=np.asarray([r[endpoint][metric] for r in rows])
            result[endpoint][metric]=values.mean(0).tolist()
        result[endpoint]["path_id_counts"]={str(k):sum(r[endpoint]["path_id"]==k for r in rows)
                                            for k in sorted({r[endpoint]["path_id"] for r in rows})}
    return result


def main(args):
    folder=Path(args.result_directory)
    if sha(folder/"result.json")!=RESULT_SHA: raise AssertionError("bound formal result")
    audit=json.loads(Path(args.audit).read_text())
    if not audit["complete"] or audit["result_sha256"]!=RESULT_SHA:
        raise AssertionError("successful independent audit required")
    result=json.loads((folder/"result.json").read_text())
    output={"schema":"decoder-affine-cpu-descriptive-summary-v1",
        "source_sha256":sha(__file__),"result_sha256":RESULT_SHA,"audit_sha256":sha(args.audit),
        "device":result["device"],"torch":result["torch"],"numpy":result["numpy"],
        "scientific_elapsed_seconds":result["elapsed_seconds"],
        "old_sealed_data_opened":result["old_sealed_data_opened"],
        "selection_frozen_before_heldout_generation":result["selection_frozen_before_heldout_generation"],
        "evaluation":{},"training_cost":{},"audit_totals":audit["totals"],
        "scope":[
            "All three predeclared contrasts and both heldout splits are retained, without test-based selection.",
            "Twelve model rows are three training seeds crossed with four mode/arm choices, not twelve independent seeds.",
            "All models share the same 1024 requests within each split. Aggregates are descriptive fixed-model averages, not population confidence intervals.",
            "STOP and same-old-fixed compare identical paths; independently-selected-fixed allows both heads to reselect on the new select data.",
            "All-path extrema diagnose the joint-semantic floor only; no path is selected by heldout semantic quality.",
            "This last-affine transformed-target ridge is not the complete NDU training objective and does not establish global neural optimality.",
            "Synthetic-factor joint correctness and agreement do not establish real-media semantics."
        ]}
    for split in ("test","ood"):
        block={"requests":1024,"contrasts":{},"all21_path_diagnostics":[]}
        for contrast in CONTRASTS:
            rows=[]
            for run in result["runs"]:
                row={"seed":run["seed"],"mode":run["mode"],"arm":run["arm"],
                     **run["evaluation"][split]["comparisons"][contrast]}
                rows.append(row)
            group={}
            for mode in ("hepta","ordinary"):
                for arm in ("latest","initial_only"):
                    chosen=[r for r in rows if r["mode"]==mode and r["arm"]==arm]
                    group[mode+"/"+arm]=aggregate(chosen)
            block["contrasts"][contrast]={"aggregate":aggregate(rows),"by_mode_arm":group,"rows":rows}
        for run in result["runs"]:
            record={"seed":run["seed"],"mode":run["mode"],"arm":run["arm"]}
            for endpoint in ("original","repaired"):
                means=run["evaluation"][split]["path_means"][endpoint]
                record[endpoint]={name:{"minimum":float(np.min(means[name])),
                                        "maximum":float(np.max(means[name])),
                                        "positive_paths":int(np.sum(np.asarray(means[name])>0))}
                                  for name in ("all4correct","all4agree")}
            block["all21_path_diagnostics"].append(record)
        output["evaluation"][split]=block
    for name in ("forward_dense_macs","training_dense_macs","linear_calls"):
        values=[r["meter_final"][name] for r in result["runs"]]
        output["training_cost"][name]={"sum_all12_runs":sum(values),"per_model":values,
            "scope":"Complete fit plus all original/repaired select/test/OOD evaluations; not inference-only."}
    out=Path(args.output)
    if out.exists(): raise ValueError("summary output must not already exist")
    out.write_text(json.dumps(output,indent=2,allow_nan=False)+chr(10))
    display={split:{name:block["aggregate"] for name,block in values["contrasts"].items()}
             for split,values in output["evaluation"].items()}
    print(json.dumps({"output":str(out),"bytes":out.stat().st_size,"sha256":sha(out),
                      "aggregate":display,"audit_totals":audit["totals"]}))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("result-directory","audit","output"): parser.add_argument("--"+name,required=True)
    main(parser.parse_args())
