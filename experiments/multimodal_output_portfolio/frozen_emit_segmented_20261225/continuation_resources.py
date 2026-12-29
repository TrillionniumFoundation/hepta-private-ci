"""Reuse original timing spans; no new timing probe."""
import json
from pathlib import Path

def admission(mode,parent_root):
    rows=[json.loads(line) for line in (Path(parent_root)/"journal.jsonl").read_text().splitlines()]
    spans=[rows[i+1]["elapsed_seconds"]-r["elapsed_seconds"]
           for i,r in enumerate(rows[:-1]) if r["phase"]=="before_direction"]
    start=next(r for r in rows if r["phase"]=="before_qualification_full_gradient")
    end=next(r for r in rows if r["phase"]=="before_direction")
    f=max(spans);g=end["elapsed_seconds"]-start["elapsed_seconds"]
    if mode=="segment":
        estimate=1.5*8*(49*f+4*g)+90
        formula="1.5*8*(49*f_max+4*g_max)+90"
    elif mode in ("selection","evaluation"):
        ratio=16 if mode=="selection" else 32
        estimate=1.5*ratio*6*f+90
        formula=f"1.5*{ratio}*6*f_max+90"
    else:
        return {"mode":mode,"source_bounded_role":True,
                "scope":"qualification or byte/metadata assembly; actual process limits still enforced"}
    if estimate>570:
        raise ValueError("The unchanged workload exceeds its scheduling gate")
    return {"mode":mode,"formula":formula,"f_max":f,"g_max":g,
            "estimated_seconds":estimate,"child_limit_seconds":570,"admitted":True,
            "bound_kind":"scheduling estimate, not proved worst-case runtime"}
