"""Separate fixed admission work units from prior-loop visits on recorded calls."""
import json
from pathlib import Path
from statistics import median
import sys,tarfile
from collections import Counter
with tarfile.open(sys.argv[1]) as t:
    def get(k):return json.loads(t.extractfile(k).read())
    priors=get("measurements/priors.json")
    out={}
    for name in ("uniform_midpoint","empirical_midpoint","empirical_map"):
        points=0 if name.startswith("uniform") else len(priors["all"]["points"])
        live=get("measurements/live-"+name+".json")
        ctrl=[r for r in live["receipts"] if r["output"].get("schema")=="hepta.cell.priced-numeric-choice.v1"]
        modes=Counter(r["output"]["support_mode"] for r in ctrl)
        assert len(ctrl)==live["calls"]["ctrl"] and sum(r["work_units"] for r in ctrl)==(2+points)*len(ctrl)
        elapsed=[r["elapsed_ns"] for r in ctrl]
        out[name]={"controlled_calls":len(ctrl),"frozen_prior_points":points,"output_modes":dict(modes),"recorded_budget_units":sum(r["work_units"] for r in ctrl),
                   "prior_loop_visits_implied_by_executed_branches":(len(ctrl)-modes["order_proven"])*points,
                   "prior_loop_visits_on_proven_order":0,"observed_producer_ns_total":sum(elapsed),"observed_producer_ns_median":median(elapsed)}
Path(sys.argv[2]).write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
