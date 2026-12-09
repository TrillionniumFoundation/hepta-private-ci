"""Exact single-policy Pareto accounting from pre-committed scorer outputs."""
from pathlib import Path
import json
import sys

path=Path(sys.argv[1])
s=json.loads((path/"summary.json").read_text())["test"]
observed={}
for group in [s["models"],s["deterministic"]]:
    for name,row in group.items():
        observed[name]=(row["correct"],row["extra_reads"],row["tokens_minimum"])
frontier={}
for name,(correct,reads,tokens) in observed.items():
    dominators=[]
    for other,(c,r,t) in observed.items():
        if c>=correct and r<=reads and t<=tokens and (c>correct or r<reads or t<tokens):
            dominators.append(other)
    frontier[name]=dominators
(path/"within_panel_pareto.json").write_text(json.dumps({"axes":["maximize correct","minimize extra SQL reads","minimize real input tokens under structural routing"],"observations":observed,"strict_dominators":frontier,"scope":"Retroactive finite-cohort cost summary without tuning, uncertainty, monetary rates or deployment claims."},indent=2,sort_keys=True)+"\n")
