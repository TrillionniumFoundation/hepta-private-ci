"""Describe first-position choice and semantic stability under paired reversal."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent
out = Path(sys.argv[1])
tasks={t["id"]:t for t in json.loads((ROOT/"tasks.json").read_text())}
rows=[r for r in json.loads((out/"per_case.json").read_text()) if r["split"]=="test"]
n=len(rows)
first_truth=sum(r["truth"]==tasks[r["id"]]["display_order"][0] for r in rows)
result={"n":n,"always_canonical_first_correct":first_truth,"always_canonical_second_correct":n-first_truth,"phases":{}}
for method in ("raw","calibrated"):
    for stage in ("initial","value","difference"):
        numbers={"both_picks_display_first":0,"both_picks_display_second":0,
                 "same_country_picked_across_orders":0,"canonical_first_chosen":0,"reverse_first_chosen":0}
        for r in rows:
            first, second=tasks[r["id"]]["display_order"]
            c=r["decisions"]["canonical"][method][stage]["choice"]
            rev=r["decisions"]["reverse"][method][stage]["choice"]
            numbers["canonical_first_chosen"]+=int(c==first)
            numbers["reverse_first_chosen"]+=int(rev==second)
            numbers["both_picks_display_first"]+=int(c==first and rev==second)
            numbers["both_picks_display_second"]+=int(c==second and rev==first)
            numbers["same_country_picked_across_orders"]+=int(c==rev)
        assert sum(numbers[x] for x in ("both_picks_display_first","both_picks_display_second","same_country_picked_across_orders"))==n
        result["phases"][method+"/"+stage]=numbers
(out/"position_diagnostics.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
