"""Recompute scores and non-inferiority endpoints from the compact per-row arrays."""
import json
from pathlib import Path
import numpy as np

root=Path(__file__).resolve().parent
source=json.loads((root/"RESULTS.json").read_text())
count=0
largest=0.
for group in ("opt","usps","sensitivity","native_resolution"):
    for family,info in source[group].items():
        if group in ("opt","usps"):
            metrics=info["metrics"]
        else:
            metrics={str(row["seed"])+"_"+str(row["n_fit"]):row["held"] for row in info}
        with np.load(root/group/(family+".npz"),allow_pickle=False) as f:
            y=f["label"]
            for tag,m in metrics.items():
                a=float(np.mean(f[tag+"_prediction"]==y))
                loss=float(np.mean(f[tag+"_calibrated_loss"],dtype=float))
                assert abs(a-m["accuracy"])<1e-14 and abs(loss-m["cal_nll"])<1e-7
                count+=1; largest=max(largest,abs(loss-m["cal_nll"]))
for row in source["stopping"]:
    with np.load(root/"stopping"/(str(row["gate"])+".npz")) as f:
        name=row["family"]+"_"+str(row["seed"])
        assert abs(np.mean(f[name+"_prediction"]==f["label"])-row["held"]["accuracy"])<1e-14
        error=abs(np.mean(f[name+"_calibrated_loss"],dtype=float)-row["held"]["cal_nll"])
        assert error<1.e-7
        largest=max(largest,error);count+=1
print(json.dumps({"records":count,"maximum_calibrated_nll_error":largest},indent=2))
