"""Declared scheduling estimates from the unique new two-row qualification."""
import json
import math
from pathlib import Path

def admission(mode,qualification=None):
    if mode in ("qualification_continuation","assemble"):
        return {"mode":mode,"source_bounded_role":True,
                "scope":"actual process deadline applies; no worst-case runtime claim"}
    if qualification is None:raise ValueError("The first new qualification is required")
    result=json.loads((Path(qualification)/"QUALIFICATION.json").read_bytes())
    f,g=result["f_max"],result["g_max"]
    if result["status"]!="passed" or not all(math.isfinite(x) and x>0 for x in (f,g)):
        raise ValueError("Actual complete new qualification timings are required")
    if mode=="segment":
        estimate=1.5*8*(49*f+4*g)+90
        formula="1.5*8*(49*f_max+4*g_max)+90"
    elif mode in ("selection","evaluation"):
        ratio=16 if mode=="selection" else 32
        estimate=1.5*ratio*12*f+90
        formula=f"1.5*{ratio}*12*f_max+90"
    else:raise ValueError("Unknown admitted workload")
    return {"mode":mode,"formula":formula,"f_max":f,"g_max":g,"estimated_seconds":estimate,
            "child_limit_seconds":570,"admitted":estimate<=570,
            "scope":"conservative scheduling estimate, not a proved worst-case bound"}

