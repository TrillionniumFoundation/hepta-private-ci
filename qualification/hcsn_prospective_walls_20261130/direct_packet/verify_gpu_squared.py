"""Compare a packed Torch run to the retained native BasicMotions endpoints."""
import argparse
import json
from pathlib import Path
import statistics


def verify(run, reference):
    refs={(v["method"],v["seed"]):v for v in reference if v["dataset"]=="BasicMotions"}
    observed={}
    maximum_metrics=0.
    maximum_movement=0.
    order={}
    for row in run["rows"]:
        key=(row["method"],row["seed"])
        baseline=refs[key]
        assert row["trial"] in (1,2) and (key,row["trial"]) not in observed
        observed[key,row["trial"]]=row
        maximum_movement=max(maximum_movement,abs(row["sender_move"]-baseline["sender_move"]))
        for group in ("train","held"):
            for metric in ("obj","mse","nll","accuracy"):
                maximum_metrics=max(maximum_metrics,abs(row[group][metric]-baseline[group][metric]))
        correct_gate=baseline["held"]["accuracy"]>=.75 and baseline["held"]["nll"]<=1.25
        assert correct_gate==row["quality_pass"]
        assert (row["sender_move"]==0)==(row["method"]=="frozen")
    assert len(refs)==12 and len(observed)==24
    assert maximum_metrics<1e-6 and maximum_movement<1e-5
    for seed in (17,41,73):
        sorted_native=sorted((k for k in refs if k[1]==seed),key=lambda k:refs[k]["held"]["accuracy"],reverse=True)
        for trial in (1,2):
            assert sorted_native==sorted(sorted_native,key=lambda k:observed[k,trial]["held"]["accuracy"],reverse=True)
        order[seed]=[k[0] for k in sorted_native]
    summary={}
    for arm in ("frozen","direct","reducedBP","BP"):
        good=[s for (m,s),v in refs.items() if m==arm and observed[(m,s),1]["quality_pass"]]
        clock=[r["fit_and_score_seconds"] for (key,trial),r in observed.items() if key[0]==arm]
        summary[arm]={"passed_seeds":sorted(good),"six_fit_score_seconds_median":statistics.median(clock)}
    both=[s for s in (17,41,73) if all(observed[(m,s),1]["quality_pass"] for m in ("direct","BP"))]
    paired=[{"seed":s,"trial":t,"BP_seconds":observed[("BP",s),t]["fit_and_score_seconds"],
             "direct_seconds":observed[("direct",s),t]["fit_and_score_seconds"]} for s in both for t in (1,2)]
    return {"device":run["device_name"],"largest_endpoint_error":maximum_metrics,
            "largest_sender_movement_error":maximum_movement,"held_accuracy_order":order,
            "arms":summary,"direct_and_joint_BP_same_gate":paired,
            "fixture":run["fixture"],"device_preparation_seconds":run["input_and_device_initialization_seconds"],
            "script_elapsed_seconds":run["script_elapsed_including_torch_import_seconds"]}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("torch_result",type=Path)
    parser.add_argument("native_results",type=Path)
    args=parser.parse_args()
    print(json.dumps(verify(json.loads(args.torch_result.read_text()),json.loads(args.native_results.read_text())),
                     indent=2,sort_keys=True))
