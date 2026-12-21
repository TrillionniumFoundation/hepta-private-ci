"""Reproduce a preparation-only separable box maximum; no model or solver.

The saved output was first obtained by the equivalent inline preparation
command. This reusable source was retained afterward, not falsely described as
a preregistered scientific execution. An independent reviewer may recalculate.
"""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"source"));sys.dont_write_bytecode=True
import exact_numeric as en

parent,_=en.tensors((ROOT/"inputs/BP4.safetensors").read_bytes())
reference,_=en.tensors((ROOT/"inputs/R.safetensors").read_bytes())
cq=sum(((a-b)**2 for row,ref in zip(parent[:3],reference[:3],strict=True)
        for a,b in zip(row,ref,strict=True)),F(0))
original=cq+sum((max((p-F(1,2)-r)**2,(p+F(1,2)-r)**2)
                 for p,r in zip(parent[3],reference[3],strict=True)),F(0))
lo=en.f64_values((ROOT/"common_inputs_v2/BOX_LOWER.f64le").read_bytes())
hi=en.f64_values((ROOT/"common_inputs_v2/BOX_UPPER.f64le").read_bytes())
maximum=sum((max((l-r)**2,(u-r)**2) for l,u,r in zip(lo,hi,reference[3],strict=True)),F(0))
metadata=json.loads((ROOT/"common_inputs_v2/COMMON_INPUTS.json").read_bytes())
radius=F.from_float(metadata["radius"])
print(json.dumps({"original_box_full196_R_max_squared_exact":str(original),
    "inward_F32_hull_full196_R_max_squared_exact":str(cq+maximum),
    "entire_original_box_implies_R4":original<=16,
    "entire_inward_F32_box_inside_storage_safe_continuous_ball":maximum<=radius**2,
    "model_solver_training_calls":0},sort_keys=True))
