"""Parameter and timing contrasts with the six-step, equal-architecture BP control."""
import json
from pathlib import Path
import sys
import numpy as np

root=Path(__file__).resolve().parent;data=json.loads(Path(sys.argv[1]).read_bytes())
ref=json.loads((root.parent/"deep-native-direct"/"results.json").read_bytes())
comparisons={}
for n in (32,2048):
    vals={}
    for method in data["methods"]:
        err=[];rat=[];qgap=[]
        for seed in (5503,5701,5869,6113):
            r=data["rows"][f"{seed}_{n}"]["methods"];m=r[method];b=r["bp6"]
            truth=ref["rows"][f"{seed}/{n}"]["unknown_truth_for_evaluation_only"]
            err.append(abs(np.asarray(m["theta"])-truth));rat.append(b["fit_seconds"]/m["fit_seconds"]);qgap.append(m["held_ce"]-b["held_ce"])
        vals[method]=dict(parameter_mean_absolute_error_in_a_t_b_we_wl=np.mean(err,axis=0).tolist(),median_paired_bp6_seconds_over_method=float(np.median(rat)),individual_bp6_seconds_over_method=rat,held_signed_gap_vs_bp6=qgap,at_most_1e_minus4_vs_bp6=int(sum(t<=1e-4 for t in qgap)),absolute_within_1e_minus4_vs_bp6=int(sum(abs(t)<=1e-4 for t in qgap)))
    comparisons[str(n)]=vals
Path(sys.argv[2]).write_text(json.dumps(comparisons,indent=2)+"\n")
