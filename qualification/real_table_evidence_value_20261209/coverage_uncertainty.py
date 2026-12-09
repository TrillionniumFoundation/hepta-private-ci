"""Conditional paired task-bootstrap intervals for prespecified coverage strata."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SCORES = Path(sys.argv[1])
truths = {row["id"]:row for row in json.loads((SCORES/"per_case.json").read_text())}
tasks = [row for row in json.loads((ROOT/"tasks.json").read_text()) if row["split"] == "test"]
rng = np.random.default_rng(72411)
panels = {}
for visible in (4, 3, 2):
    cohort = [truths[q["id"]] for q in tasks if len(q["visible"]) == visible]
    gains = np.array([q["realized_gain"] for q in cohort],dtype=float)
    n = len(gains)
    sample = rng.integers(0,n,size=(10000,n))
    phases = {}
    for name,v in {"net_delta":gains,"corrected":gains==1,"harmed":gains==(-1)}.items():
        v=np.asarray(v,dtype=float)
        phases[name]={"observed_fraction":float(v.mean()),"ci95_conditional_paired_percentile":np.percentile(v[sample].mean(axis=1),[2.5,97.5]).tolist()}
    panels[str(visible)]={"n":n,"ids":[q["id"] for q in cohort],**phases}
(SCORES/"coverage_uncertainty.json").write_text(json.dumps({"seed":72411,"resamples":10000,"cohorts":panels,"scope":"Descriptive conditional on the frozen cohort and method. Tiny all-identical panels can yield degenerate empirical intervals. Missing-row study does not disentangle re-answering from novel numerical evidence."},indent=2,sort_keys=True)+"\n")
print(json.dumps(panels))
