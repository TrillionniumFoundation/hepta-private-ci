"""Cross-check the published physical, archive, workflow and timing evidence."""
import argparse
import json
from pathlib import Path

import numpy as np

from .archive import HERE,load
from .engine import PINS,digest,need
from .timing import summarize


def review(root):
    init = {v["size"]:v for v in map(json.loads,(HERE/"startup.jsonl").read_text().splitlines())}
    measured = summarize(HERE/"samples")
    records = {}
    for size in PINS:
        base,local = (load(root,size,active) for active in (False,True))
        def result(folder):
            return json.loads((HERE/folder/(size+".json")).read_bytes())
        primary = result("physical")
        boundary = result("boundary")
        datasets = result("panels")
        checks = [primary["base_stream"],primary["local_stream"],primary["probes"]["address_run"],
                  *primary["base_session"],*primary["local_session"]]
        need(primary["base"]==base.identity==datasets["baseline"]["profile"],"wrong baseline")
        need(primary["amended"]==local.identity==init[size]["profile"]==datasets["installed"]["profile"],
             "wrong edited version")
        need(all(not x["changed"] and not x["changed40"] for x in checks),"physical choices")
        for name in ("base_session","local_session"):
            need([p["edit_effect"] for p in primary[name]]==[0,6,0],"session effects")
        probes = primary["probes"]
        _,values,_ = local.probe(np.arange(765))
        need(digest(values)==probes["reads_sha256"]==init[size]["field_sha256"] and
             (values[:733]!=0).any(axis=1).all() and not values[733:].any(),"address reads")
        need(probes["mismatched_levels"]==0 and probes["wrong_before"]==733,"empty alternative")
        need(len(boundary["counterexamples"])==boundary["changes"]>0 and
             boundary["mask_deferrals"]==boundary["rows"]==52 and
             not boundary["changed_outside_margin"],"boundary guard")
        for mode,n,goals in (("baseline",1792,590),("installed",2176,1805)):
            rec = datasets[mode]
            need((rec["comparisons"],rec["valid_targets"])==(n,goals) and
                 not rec["all_decision_changes"] and not rec["threshold_changes"],"replay discrepancy")
        need(datasets["english"]["identical"] and datasets["english"]["requests"]==5500,"routing")
        need(local.fields_only_bytes()==measured[size]["numeric_array_bytes"] and
             all(t["different"]==0 for t in measured[size]["measurements"]),"timing profile")
        records[size] = dict(maximum_direct_readout=max(max(x["heads"].values()) for x in checks),
                             maximum_projected_readout=max(max(x["projected40"].values()) for x in checks),
                             boundary_flips=boundary["changes"],nonzero_coefficients=int(np.count_nonzero(values)))
    return records


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    print(json.dumps(review(p.parse_args().archive),allow_nan=False))
